"""Supplier profile, workbook and purchase picker checks against the isolated basic service."""
import json
import re
import os
from io import BytesIO
from urllib.parse import urlsplit
from urllib.request import Request
from uuid import uuid4

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright
from acceptance import Suite, read_state, literal, sql

ROOT = 'http://localhost:3000'
BASE = '/basic_information/supplier/'


def exercise(page, suite):
    assert suite.state['basic_port'] == 18021
    from purchase_posting_acceptance import PurchasePostingSuite
    cash = PurchasePostingSuite(suite.state)
    problems = []
    page.on('pageerror', lambda e: problems.append(e.name))

    def isolate(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            route.abort()
        elif path == '/api/finance/other-expense/cash-options' and req.method == 'GET':
            route.fulfill(json=cash.request('GET',path[4:],service='finance'))
        elif path.startswith('/api' + BASE) or path == '/api/basic_information/customer/ownership-options':
            request = Request('http://127.0.0.1:18021' + req.url[len(ROOT + '/api'):],
                              method=req.method, data=req.post_data_buffer, headers={
                                  'Content-Type': req.headers.get('content-type', 'application/json'),
                                  'Authorization': 'Bearer ' + suite.token})
            with suite.opener.open(request, timeout=25) as response:
                route.fulfill(json=json.load(response))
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
    with page.expect_response('**/customer/ownership-options*') as directory:
        page.goto(ROOT + '/supplier-manage', wait_until='domcontentloaded')
    options = directory.value.json()['data']
    actor = next(u for u in options['users'] if u['id'] == options['currentUserId'])
    grid = page.locator('.supplier-page')
    rows = grid.locator('.el-table__row')
    rows.first.wait_for()
    for width in (1440, 1024):
        page.set_viewport_size({'width': width, 'height': 900})
        buttons = rows.first.locator('.actions button')
        expect(buttons).to_have_count(4)
        assert [b.strip() for b in buttons.all_inner_texts()] == ['供应商品', '详情', '编辑', '删除']
        assert buttons.evaluate_all("""buttons => new Set(buttons.map(b => b.closest('td'))).size === 1 &&
          new Set(buttons.map(b => b.getBoundingClientRect().top)).size === 1 &&
          buttons.every(b => b.getBoundingClientRect().right <= innerWidth)""")
    page.set_viewport_size({'width': 1440, 'height': 900})
    if grid.locator('.btn-next:enabled').count():
        with page.expect_response('**/supplier/querySupplierList*') as listing:
            grid.locator('button.btn-next').click()
        assert 'pageIndex=2' in listing.value.url
        rows.first.wait_for()
    print('PASS single action column at two widths and paginated list')

    key = uuid4().hex[:10]
    company = '晨岸包装' + key
    dialog = page.locator('.el-dialog:visible')
    grid.get_by_role('button', name='新增', exact=True).click()
    dialog.get_by_placeholder('请输入供应商全称').fill(company)
    expect(dialog.get_by_text('保存后自动生成')).to_be_visible()
    dialog.get_by_text('由我跟进').click()
    dialog.locator('.el-form-item').filter(has_text='开户银行').locator('input').fill('QA bank')
    dialog.locator('.el-form-item').filter(has_text='银行账号').locator('input').fill('00021')
    dialog.locator('.el-form-item').filter(has_text='纳税号码').locator('input').fill('QA-003')
    dialog.locator('.el-input-number input').fill('13')
    dialog.get_by_role('tab', name='联系资料').click()
    dialog.get_by_text('新增联系人').click()
    dialog.get_by_placeholder('联系人姓名').fill('QA contact')
    dialog.get_by_placeholder('联系电话').fill('001122')
    with page.expect_response('**/supplier/add') as create:
        dialog.get_by_role('button', name='保存', exact=True).click()
    created = create.value.json()
    assert created['code'] == 10000, ('create', created['code'])
    identifier = created['data']
    assert not create.value.request.post_data_json.get('number')
    code = sql(suite.state, 'SELECT number FROM supplier WHERE id=' + literal(identifier))
    assert re.fullmatch(r'GYS\d{8}-\d{6}', code) and code in created['message']
    condition = ' WHERE id=' + literal(identifier) + ' AND number=' + literal(code)
    def count(extra=''):
        return sql(suite.state, 'SELECT COUNT(*) FROM supplier' + condition + extra)
    assert count(" AND rate=0.13 AND account='00021' AND tax='QA-003' AND bank='QA bank' AND name=" +
                 literal(company) + " AND frame=" + literal(actor['frame']) + " AND `user`=" + literal(actor['id'])) == '1'
    dialog.wait_for(state='hidden')
    payload = create.value.request.post_data_json
    for values in (dict(name=company+'乙', number=code), dict(number=code+'A'), dict(number=code+'B', name=code+'B'),
                   dict(name=company+'甲', number=' ' + code.lower() + ' '), dict(name=company+'丙',number=code+'C',user='invalid')):
        result = suite.request('POST', BASE+'add', dict(payload, **values), 'basic')
        assert result['code'] != 10000
    print('PASS persisted IDs, bank, account, tax, rate, duplicate checks and owner rejection')

    sql(suite.state, "UPDATE supplier SET balance=198.4321,more='{\"qa\":1}'" + condition)
    find = grid.get_by_placeholder('供应商编号', exact=True)
    find.fill(code)
    with page.expect_response('**/supplier/querySupplierList*'):
        find.press('Enter')
    expect(rows).to_have_count(1)
    row = rows.filter(has_text=code)
    expect(row).to_contain_text(company)
    expect(row).to_contain_text(actor['login'])
    row.get_by_text('详情', exact=True).click()
    expect(dialog.get_by_placeholder('请输入供应商全称')).to_be_disabled()
    expect(dialog.locator('.el-form-item').filter(has_text='应付余额').locator('input')).to_have_value('198.4321')
    expect(dialog.locator('.el-form-item').filter(has_text='银行账号').locator('input')).to_have_value('00021')
    dialog.get_by_role('tab', name='联系资料').click()
    expect(dialog.get_by_placeholder('联系电话')).to_have_value('001122')
    dialog.get_by_role('button', name='关闭', exact=True).click()
    dialog.wait_for(state='hidden')
    row.get_by_text('编辑', exact=True).click()
    expect(dialog).to_contain_text('编辑供应商')
    renamed = company + '分部'
    dialog.get_by_placeholder('请输入供应商全称').fill(renamed)
    with page.expect_response('**/supplier/update') as updated:
        dialog.get_by_role('button', name='保存', exact=True).click()
    assert updated.value.json()['code'] == 10000
    expect(row).to_contain_text(renamed)
    assert count(" AND balance=198.4321 AND rate=0.13 AND account='00021' AND JSON_EXTRACT(more,'$.qa')=1 AND name=" +
                 literal(renamed) + ' AND contacts=' + literal(payload['contacts'])) == '1'
    row.get_by_text('删除', exact=True).click()
    page.locator('.el-message-box').get_by_text('取消', exact=True).click()
    assert count() == '1'
    print('PASS read-only detail, actual edit with contact and balance preservation, cancel delete')

    grid.get_by_text('导入 / 导出', exact=True).click()
    dialog.get_by_text('由我跟进').click()
    with page.expect_download() as downloaded:
        dialog.get_by_text('下载模板', exact=True).click()
    template = downloaded.value.path().read_bytes()
    item = 'QAX-' + key

    def upload(entries):
        book = load_workbook(BytesIO(template))
        for entry in entries:
            book.active.append(entry)
        stream = BytesIO()
        book.save(stream)
        with page.expect_file_chooser() as chooser:
            dialog.get_by_text('上传模板', exact=True).click()
        with page.expect_response('**/supplier/import') as response:
            chooser.value.set_files({'name': 'qa.xlsx', 'mimeType': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                                     'buffer': stream.getvalue()})
        return response.value.json()['code']

    imported = [item, '清川电器'+key, '家电', '0.13', 'QA contact', '00023']
    clause = ' WHERE number=' + literal(item)
    assert upload([imported, [item+'B', renamed]]) != 10000
    assert sql(suite.state, 'SELECT COUNT(*) FROM supplier' + clause) == '0'
    assert upload([imported]) == 10000
    dialog.wait_for(state='hidden')
    assert sql(suite.state, 'SELECT COUNT(*) FROM supplier' + clause + ' AND `user`=' + literal(actor['id'])) == '1'
    find.fill(item)
    find.press('Enter')
    actual = rows.filter(has_text=item)
    actual.locator('.el-checkbox').click()
    grid.get_by_text('导入 / 导出', exact=True).click()
    with page.expect_download() as exported:
        dialog.get_by_text('导出所选供应商', exact=True).click()
    header, values = list(load_workbook(BytesIO(exported.value.path().read_bytes())).active.values)
    record = dict(zip(header, values))
    assert record['供应商编号'] == item and record['联系电话'] == '00023' and actor['login'] in record['跟进人']
    page.keyboard.press('Escape')
    dialog.wait_for(state='hidden')
    actual.get_by_text('删除', exact=True).click()
    with page.expect_response('**/supplier/delete') as removed:
        page.locator('.el-message-box').get_by_text('确认删除', exact=True).click()
    assert removed.value.json()['code'] == 10000
    assert sql(suite.state, 'SELECT COUNT(*) FROM supplier' + clause) == '0' and count() == '1'
    print('PASS Excel rollback, import, export, confirmed deletion of only the imported test row')

    page.goto(ROOT + '/other-expense', wait_until='domcontentloaded')
    supplier = page.get_by_placeholder('请选择供应商').first
    supplier.click()
    picker = dialog.locator('.supplier-search-container')
    for term in (renamed, code):
        field = picker.get_by_placeholder('输入名称或编号筛选')
        field.fill(term)
        with page.expect_response('**/supplier/querySupplierList*keyword=*') as query:
            field.press('Enter')
        data = query.value.json()['data']
        assert data['total'] == 1 and data['rows'][0]['id'] == identifier
    picker.locator('.el-table__row').filter(has_text=code).click()
    expect(supplier).to_have_value(renamed)
    assert not problems, problems
    print('PASS supplier selected from expenses by independent name and code searches without posting')


if __name__ == '__main__':
    suite = Suite(read_state())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(viewport={'width': 1440, 'height': 900}), suite)
        finally:
            browser.close()
