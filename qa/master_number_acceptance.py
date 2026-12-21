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


def check_forms(page, suite):
    problems = login(page, suite)
    for table, prefix, title, path in [('warehouse', 'CK', '仓库', 'warehouse-manage'),
                                       ('account', 'ZH', '账户', 'fund-account'),
                                       ('goods', 'SP', '商品', 'product-manage')]:
        page.goto(ROOT + '/' + path, wait_until='domcontentloaded')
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
            dialog.get_by_placeholder('请输入商品条码').fill('00' + name)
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
        assert re.fullmatch(prefix + r'\d{8}-\d{6}', code) and code in result['message'], table
        dialog.wait_for(state='hidden')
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
            return re.search(prefix + r'\d{8}-(\d{6})', result['message']).group(0)
        with ThreadPoolExecutor(max_workers=4) as pool:
            codes = sorted(pool.map(add, range(4)))
        assert len(set(codes)) == 4 and int(codes[-1][-6:]) - int(codes[0][-6:]) == 3
        assert sql(state, 'SELECT COUNT(*) FROM ' + table + ' WHERE number IN (' +
                   ','.join(map(literal, codes)) + ')') == '4'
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
