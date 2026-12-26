"""Automatic identifiers, rollback and real entry forms on the dedicated QA schema."""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from urllib.error import HTTPError
from urllib.request import Request
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from acceptance import Suite, read_state, literal, sql

ROOT = 'http://localhost:3000'


def login(page, suite):
    assert suite.state['basic_port'] == 18021
    problems = []
    page.on('pageerror', lambda e: problems.append(e.name))

    def isolate(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            route.abort()
        elif path.startswith(('/api/basic_information/', '/api/account/', '/api/goods/',
                              '/api/c1-systemparameters/personnel/', '/api/c1-systemparameters/sys/')):
            c1 = path.startswith('/api/c1-systemparameters/')
            assert suite.state['c1_port'] == 18091
            prefix, port = ('/api/c1-systemparameters', 18091) if c1 else ('/api', 18021)
            request = Request(f'http://127.0.0.1:{port}' + req.url[len(ROOT + prefix):],
                              method=req.method, data=req.post_data_buffer, headers={
                                  'Content-Type': req.headers.get('content-type', 'application/json'),
                                  'Authorization': 'Bearer ' + suite.token})
            try:
                with suite.opener.open(request, timeout=25) as response:
                    route.fulfill(json=json.load(response))
            except HTTPError as exc:
                print('HTTP', exc.code, req.method, path)
                route.fulfill(status=exc.code, body=exc.read())
        elif req.method not in ('GET', 'HEAD') and path != '/api/login/auth-login':
            route.abort()
        else:
            route.continue_()

    page.route('**/*', isolate)
    page.set_default_timeout(18000)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.get_by_placeholder('请输入账号').fill(os.environ['PSI_USERNAME'])
    page.get_by_placeholder('请输入密码').fill(os.environ['PSI_PASSWORD'])
    page.locator('.login-button').click()
    page.locator('.dashboard-section-heading').first.wait_for()
    return problems


def pattern(prefix):
    return prefix + (r'\d{14}' if prefix == 'SP' else r'\d{8}') + r'-\d{6}'


def check_product_lookup(page, suite, name, code, where, identifier, payload):
    receipt = page.locator('.created-product')
    expect(receipt).to_contain_text(code)
    page.context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=ROOT)
    receipt.get_by_text('复制编号').click()
    expect(page.get_by_text('已复制商品编号')).to_be_visible()
    assert page.evaluate('navigator.clipboard.readText()') == code
    with page.expect_response('**/goods/query-list*number=' + code + '*'):
        receipt.get_by_text('按编号查看').click()
    query = page.get_by_role('search').get_by_placeholder('请输入商品编号')
    expect(query).to_have_value(code)
    rows = page.locator('.sys-area .el-table__row')
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text(name)
    expect(rows.first).to_contain_text(code)
    rows.first.get_by_text('详情', exact=True).click()
    dialog = page.locator('.el-dialog:visible')
    expect(dialog.locator('code')).to_have_text(code)
    expect(dialog.get_by_placeholder('可选，填写包装上的条码')).to_have_value('00' + name)
    expect(rows.first).to_contain_text('实物商品')
    kind = dialog.locator('.form-item').filter(has_text='商品类型').locator('.el-select').first
    kind.click()
    page.locator('.el-select-dropdown__item:visible').get_by_text('服务项目', exact=True).click()
    expect(dialog.locator('.kind-help')).to_contain_text('不占库存')
    dialog.get_by_placeholder('请输入商品名称').fill(name + 'B')
    with page.expect_response('**/goods/update') as saved:
        dialog.get_by_role('button', name='保存', exact=True).click()
    result = saved.value.json()
    assert result['code'] == 10000, result.get('message')
    assert sql(suite.state, 'SELECT number FROM goods' + where.replace(literal(name), literal(name+'B'))) == code
    expect(rows.first).to_contain_text(name+'B')
    expect(rows.first).to_contain_text('服务项目')
    assert saved.value.request.post_data_json['type'] == 1
    assert sql(suite.state, 'SELECT type FROM goods WHERE id=' + literal(identifier)) == '1'
    detail = suite.request('GET', '/goods/query-detail?id=' + identifier, service='basic')['data']
    assert detail['type'] == 1 and detail['code'] == '00' + name
    filtered = suite.request('GET', '/goods/query-list?pageIndex=1&pageSize=10&type=0&number=' + code, service='basic')
    assert filtered['code'] == 10000 and int(filtered['data']['total']) == 0
    assert not filtered['data'].get('rows')
    services = suite.request('GET', '/goods/query-list?pageIndex=1&pageSize=10&type=1&number=' + code, service='basic')
    assert services['code'] == 10000 and int(services['data']['total']) == 1
    assert [row['id'] for row in services['data']['rows']] == [identifier]
    print('PASS stock to service edit, API type filter and retained barcode')
    for term in [code[2:10], code[-6:]]:
        query.fill(term)
        with page.expect_response('**/goods/query-list*number=' + term + '*') as listing:
            query.press('Enter')
        assert any(row['number'] == code for row in listing.value.json()['data']['rows'])
    print('PASS product copied, looked up by code/date/serial, edited preserving number and barcode')
    query.fill(code)
    with page.expect_response('**/goods/query-list*number=' + code + '*'):
        query.press('Enter')
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text(name + 'B')
    owned = ' WHERE id=' + literal(identifier) + ' AND number=' + literal(code) + ' AND name=' + literal(name+'B')
    assert sql(suite.state, 'SELECT COUNT(*) FROM goods' + owned) == '1'
    rows.first.get_by_text('删除', exact=True).click()
    with page.expect_response('**/goods/remove') as deletion:
        page.locator('.el-message-box').get_by_role('button', name='确定').click()
    assert deletion.value.request.post_data_json == [identifier]
    assert deletion.value.json()['code'] == 10000
    expect(rows).to_have_count(0)
    assert sql(suite.state, 'SELECT COUNT(*) FROM goods' + owned) == '0'
    replacement = suite.request('POST', '/goods/add', dict(payload, name=name+'C', code=''), 'basic')
    assert replacement['code'] == 10000
    next_code = sql(suite.state, 'SELECT number FROM goods WHERE id=' + literal(replacement['data']))
    assert next_code > code and next_code[-6:] != code[-6:]
    print('PASS deletion of this test record refreshes the page and never recycles its number')


def check_forms(page, suite):
    problems = login(page, suite)
    for table, prefix, title, path in [('warehouse', 'CK', '仓库', 'warehouse-manage'),
                                       ('account', 'ZH', '账户', 'fund-account'),
                                       ('goods', 'SP', '商品', 'product-manage')]:
        page.goto(ROOT + '/' + path, wait_until='domcontentloaded')
        if table == 'goods':
            with page.expect_response('**/goods/query-list*name=QA-missing*'):
                page.get_by_role('search').get_by_placeholder('请输入商品名称').fill('QA-missing')
                page.get_by_role('search').get_by_placeholder('请输入商品名称').press('Enter')
        page.get_by_role('button', name='新增', exact=True).first.click()
        dialog = page.locator('.el-dialog:visible')
        expect(dialog.get_by_text('保存后自动生成')).to_be_visible()
        name = 'QA' + uuid4().hex[:12]
        dialog.get_by_placeholder('请输入' + title + '名称').fill(name)
        def choose(text):
            dialog.locator('.form-item').filter(has_text=text).locator('.el-select').first.click()
            active = dialog.locator('.el-select [aria-expanded="true"]')
            target = active.get_attribute('aria-controls')
            page.locator('#' + target + ' .el-select-dropdown__item').first.click()
        if table == 'goods':
            choose('商品类别')
            choose('商品单位')
            dialog.get_by_placeholder('可选，填写包装上的条码').fill('00' + name)
        else:
            choose('所属组织')
            if table == 'account':
                initial, balance = dialog.locator('.el-input-number input').all()
                initial.fill('123.45')
                initial.press('Tab')
                expect(balance).to_have_value('123.45')
                expect(balance).to_be_disabled()
            else:
                dialog.get_by_placeholder('请输入联系人员').fill('QA')
        with page.expect_response('**/' + table + '/add') as created:
            dialog.get_by_role('button', name='保存', exact=True).click()
        result = created.value.json()
        payload = created.value.request.post_data_json
        assert 'number' not in payload and result['code'] == 10000, (table, result.get('message'))
        where = ' WHERE name=' + literal(name)
        if table == 'goods':
            where += ' AND category=' + literal(payload['category']) + ' AND code=' + literal('00' + name)
        else:
            where += ' AND frame=' + literal(payload['frame'])
            where += ' AND initial=123.45 AND balance=123.45' if table == 'account' else " AND contacts='QA'"
        code = sql(suite.state, 'SELECT number FROM ' + table + where)
        assert re.fullmatch(pattern(prefix), code) and code in result['message'], table
        dialog.wait_for(state='hidden')
        if table == 'goods':
            check_product_lookup(page, suite, name, code, where, result['data'], payload)
        print('PASS entry form, generated number and related fields', table)
    assert not problems, problems


def verify(suite):
    state = suite.state
    options = suite.request('GET', '/basic_information/customer/ownership-options', service='basic')['data']
    actor = next(u for u in options['users'] if u['id'] == options['currentUserId'])
    frame = actor['frame']
    key = uuid4().hex[:8]
    if not suite.request('GET', '/goods/category-tree', service='basic')['data']:
        sql(state, "INSERT INTO category(id,pid,name,sort,data) VALUES ('" + key + "','','QA category',0,'')")
    category = suite.request('GET', '/goods/category-tree', service='basic')['data'][0]['id']
    for table, prefix, body in [
        ('supplier', 'GYS', dict(frame=frame, user=actor['id'], rate=0)),
        ('goods', 'SP', dict(category=category, unit='件', buy=1, sell=2)),
        ('warehouse', 'CK', dict(frame=frame)),
        ('account', 'ZH', dict(frame=frame, time='2026-01-01', initial=1))]:
        path = ('/basic_information/' if table in ('warehouse', 'supplier') else '/') + table + '/add'
        def add(i):
            result = suite.request('POST', path, dict(body, name='QA' + key + str(i)), 'basic')
            assert result['code'] == 10000, (table, result.get('message'))
            return re.search(pattern(prefix), result['message']).group(0)
        with ThreadPoolExecutor(max_workers=4) as pool:
            codes = sorted(pool.map(add, range(4)))
        assert len(set(codes)) == 4 and int(codes[-1][-6:]) - int(codes[0][-6:]) == 3
        assert sql(state, 'SELECT COUNT(*) FROM ' + table + ' WHERE number IN (' +
                   ','.join(map(literal, codes)) + ')') == '4'
        if table == 'goods':
            for endpoint in ('query-list', 'select-list'):
                items = suite.request('GET', '/goods/' + endpoint + '?pageIndex=1&pageSize=10&name=QA' + key,
                                      service='basic')['data']['rows']
                assert [item['number'] for item in items] == codes[::-1], endpoint
        print('PASS four concurrent writes', table)
    counter = "SELECT last_issued FROM psi_customer_number_sequence WHERE sequence_key='warehouse'"
    before = sql(state, counter)
    def batch(rows):
        return suite.request('POST', '/basic_information/warehouse/import', rows, 'basic')['code']
    assert batch([{'name': key}, {'name': key+'x', 'number': ' '}, {'name': ''}]) != 10000
    assert before == sql(state, counter) and sql(state, "SELECT COUNT(*) FROM warehouse WHERE name="+literal(key)) == '0'
    assert batch([{'name': key}, {'name': key+'x', 'number': key}]) == 10000
    assert int(sql(state, counter)) == int(before) + 1
    assert sql(state, "SELECT number FROM warehouse WHERE name="+literal(key+'x')) == key
    print('PASS rejection without consuming numbers and mixed legacy/automatic import')


if __name__ == '__main__':
    suite = Suite(read_state())
    verify(suite)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            check_forms(browser.new_page(viewport={'width': 1440, 'height': 900}), suite)
        finally:
            browser.close()
