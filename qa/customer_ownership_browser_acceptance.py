"""Real customer form on local Vite. Route ALL customer requests to the isolated service."""
import os
import re
from io import BytesIO
from openpyxl import load_workbook
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect
from acceptance import Suite, literal, read_state, sql

ROOT = 'http://localhost:3000'
PREFIX = '/api/basic_information/customer/'


def exercise(page, suite):
    errors = []
    directory_faults = []
    directory_path = PREFIX + 'ownership-options'
    page.on('pageerror', lambda exc: errors.append(exc.name))

    def isolated(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            route.abort()
        elif path == '/api/sale/order/choices':
            route.fulfill(json=suite.request('GET', req.url[len(ROOT+'/api'):], service='sale'))
        elif path == directory_path and directory_faults:
            assert req.method == 'GET'
            status = directory_faults.pop(0)
            route.fulfill(status=status, json={'code': status, 'message': 'QA directory unavailable'})
        elif path.startswith(PREFIX):
            assert suite.state['basic_port'] == 18021
            # Never forward local browser cookies or its real identity to a test write.
            response = suite.request(req.method, req.url[len(ROOT + '/api'):],
                                     req.post_data_json if req.post_data else None, 'basic')
            route.fulfill(json=response)
        elif req.method not in ('GET', 'HEAD') and path != '/api/login/auth-login':
            route.abort()
        else:
            route.continue_()

    page.set_default_timeout(15000)
    page.route('**/*', isolated)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.get_by_placeholder('请输入账号').fill(os.environ['PSI_USERNAME'])
    page.get_by_placeholder('请输入密码').fill(os.environ['PSI_PASSWORD'])
    page.locator('.login-button').click()
    page.locator('.dashboard-section-heading').first.wait_for()
    with page.expect_response('**/customer/ownership-options*') as request:
        page.goto(ROOT + '/customer-manage', wait_until='domcontentloaded')
    options = request.value.json()['data']
    organizations = {item['id']: item['name'] for item in options['organizations']}
    me = next(u for u in options['users'] if u['id'] == options['currentUserId'])
    other = next(u for u in options['users'] if u['frame'] in organizations and u['frame'] != me['frame']
                 and u['login'] and len(u['login']) > 5)
    grid = page.locator('.routerPage .sys-area')
    grid.locator('.el-table__row').first.wait_for()
    dialog = page.locator('.el-dialog:visible')
    # A single transient error must recover without resubmitting a write.
    reload_button = grid.locator('button.action-btn').filter(has_text='刷新')
    directory_faults.append(503)
    with page.expect_response(lambda r: urlsplit(r.url).path == directory_path and r.status == 200) as recovered:
        reload_button.click()
    assert recovered.value.json()['code'] == 10000 and not directory_faults
    expect(grid.get_by_text('暂不可用', exact=True)).to_have_count(0)
    directory_faults.append(403)
    reload_button.click()
    expect(grid.get_by_text('当前账号无权查看组织和用户', exact=False)).to_be_visible()
    grid.get_by_role('button', name='新增', exact=True).click()
    expect(dialog.get_by_role('button', name='保存', exact=True)).to_be_disabled()
    with page.expect_response('**/customer/ownership-options*'):
        dialog.get_by_role('button', name='重新加载').click()
    expect(dialog.get_by_text('由我跟进')).to_be_visible()
    dialog.get_by_role('button', name='取消', exact=True).click()
    dialog.wait_for(state='hidden')
    print('PASS simulated 503 auto-retry and 403 save guard followed by real authenticated recovery')
    panel = dialog.locator('.customer-export')
    download_button = panel.get_by_role('button', name=re.compile('下载 Excel'))
    grid.get_by_text('导入 / 导出', exact=True).click()
    dialog.get_by_role('tab', name='导出数据').click()
    expect(panel.get_by_text('还没有勾选客户')).to_be_visible()
    expect(download_button).to_be_disabled()
    panel.get_by_text('当前页', exact=False).first.click()
    page_rows = grid.locator('.el-table__row')
    expect(panel.locator('tbody tr')).to_have_count(page_rows.count())
    page.set_viewport_size({'width': 390, 'height': 844})
    assert panel.evaluate('(e) => e.scrollWidth <= e.clientWidth')
    with page.expect_download() as current:
        download_button.click()
    sheet = load_workbook(BytesIO(current.value.path().read_bytes())).active
    assert sheet.max_row == page_rows.count() + 1
    assert [cell.value for cell in sheet['A'][1:]] == panel.locator('tbody td:first-child span').all_text_contents()
    assert sheet.auto_filter.ref == 'A1:G' + str(sheet.max_row)
    panel.get_by_role('button', name='返回列表', exact=True).click()
    dialog.wait_for(state='hidden')
    page.set_viewport_size({'width': 1440, 'height': 900})
    expect(grid.locator('.el-table__row .el-checkbox.is-checked')).to_have_count(0)
    print('PASS empty selection, explicit current page, narrow viewport and Excel match')
    if grid.locator('button.btn-next:enabled').count():
        with page.expect_response('**/customer/query-all*') as result:
            grid.locator('button.btn-next').click()
        assert 'pageIndex=2' in result.value.url
        grid.locator('.el-table__row').first.wait_for()
        print('PASS page 2 populated')
    with page.expect_response('**/customer/query-all*') as result:
        grid.get_by_text('仅看归属待核实').click()
    assert 'ownershipPending=true' in result.value.url
    with page.expect_response('**/customer/query-all*'):
        grid.get_by_text('仅看归属待核实').click()
    number = 'QAB' + uuid4().hex[:12]
    grid.get_by_role('button', name='新增', exact=True).click()
    dialog.get_by_placeholder('请输入客户名称').fill(number)
    expect(dialog.get_by_text('保存后自动生成')).to_be_visible()
    expect(dialog.get_by_placeholder('请输入客户编号')).to_have_count(0)
    dialog.get_by_text('由我跟进').click()
    expect(dialog.locator('.hint')).to_contain_text(me['login'])
    expect(dialog.locator('.hint')).to_contain_text(organizations[me['frame']])
    with page.expect_response('**/customer/add-customer') as added:
        dialog.get_by_role('button', name='保存', exact=True).click()
    reply = added.value.json()
    assert reply['code'] == 10000
    assert 'number' not in added.value.request.post_data_json
    allocated = sql(suite.state, 'SELECT number FROM customer WHERE id=' + literal(reply['data']))
    assert re.fullmatch(r'KH\d{8}-\d{6}', allocated)
    expect(page.locator('.el-message--success').filter(has_text=allocated)).to_be_visible()
    dialog.wait_for(state='hidden')
    search = grid.get_by_placeholder('搜索客户名称')
    search.fill(number)
    with page.expect_response('**/customer/query-all*'):
        search.press('Enter')
    row = grid.locator('.el-table__row').filter(has_text=number)
    expect(row).to_contain_text(allocated)
    expect(row).to_contain_text(me['login'])
    row.get_by_role('button', name='编辑', exact=True).click()
    expect(dialog.get_by_placeholder('请输入客户编号')).to_have_value(allocated)
    dialog.get_by_placeholder('请输入客户编号').fill(number)
    expect(dialog.locator('.hint')).to_contain_text(me['login'])
    print('PASS create, assign to myself, search and reopen with real user and department')

    # Clearing a department must also deselect the former owner.
    fields = dialog.locator('.ownership .el-select')
    dialog.evaluate('(el) => Promise.all(el.parentElement.getAnimations({subtree:true}).filter(a => a.effect.getTiming().iterations === 1).map(a => a.finished.catch(() => {})))')
    fields.first.hover()
    fields.first.locator('.el-select__clear').click()
    expect(dialog.locator('.hint')).not_to_contain_text(me['login'])
    user = fields.last.locator('input')
    user.click()
    user.fill(other['login'])
    page.locator('.el-select-dropdown__item:visible').filter(has_text=other['login']).first.click()
    expect(dialog.locator('.hint')).to_contain_text(organizations[other['frame']])
    with page.expect_response('**/customer/update-customer') as updated:
        dialog.get_by_role('button', name='保存', exact=True).click()
    assert updated.value.json()['code'] == 10000
    expect(row).to_contain_text(other['login'])
    expect(row).to_contain_text(organizations[other['frame']])
    grid.get_by_text('更多筛选').click()
    query = grid.locator('.filtering .el-select input').last
    query.click()
    query.fill(other['login'])
    page.locator('.el-select-dropdown__item:visible').filter(has_text=other['login']).first.click()
    with page.expect_response('**/customer/query-all*') as listing:
        grid.get_by_role('button', name='查询客户').click()
    assert 'user=' + other['id'] in listing.value.url and 'frame=' + other['frame'] in listing.value.url
    assert listing.value.json()['data']['total'] == 1
    assert not errors, errors
    print('PASS change team, search login, verify linked department and filter on both IDs')

    # Only the record made by this run is used to simulate a historical mismatch.
    clause = ' WHERE id=' + literal(reply['data']) + ' AND number=' + literal(number)
    sql(suite.state, 'UPDATE customer SET frame=' + literal(me['frame']) + clause)
    grid.get_by_text('更多筛选').click()
    with page.expect_response('**/customer/query-all*'):
        grid.locator('.search-button-row').get_by_role('button', name='重置', exact=True).click()
    search.fill(number)
    with page.expect_response('**/customer/query-all*'):
        grid.get_by_text('仅看归属待核实').click()
    row.locator('.el-checkbox').click()
    grid.get_by_text('导入 / 导出', exact=True).click()
    expect(panel.locator('p.pending')).to_contain_text('1 家客户的归属待核实')
    expect(panel.locator('tbody')).to_contain_text('组织不一致')
    with page.expect_download() as mismatch:
        download_button.click()
    mismatch_sheet = load_workbook(BytesIO(mismatch.value.path().read_bytes())).active
    assert mismatch_sheet['F2'].value == '组织不一致'
    panel.get_by_role('button', name='返回列表', exact=True).click()
    dialog.wait_for(state='hidden')
    row.get_by_text('去分配', exact=False).click()
    expect(dialog.locator('.el-alert')).to_contain_text(other['login'])
    dialog.get_by_text('由我跟进').click()
    with page.expect_response('**/customer/update-customer') as corrected:
        dialog.get_by_role('button', name='保存', exact=True).click()
    assert corrected.value.json()['code'] == 10000
    expect(row).to_have_count(0)
    assert sql(suite.state, 'SELECT `user` FROM customer' + clause) == me['id']
    print('PASS historical warning, repair, SQL match and removal from pending list')

    grid.get_by_text('导入 / 导出', exact=True).click()
    dialog.get_by_text('由我跟进').click()
    with page.expect_download() as download:
        dialog.get_by_text('下载模板', exact=True).click()
    book = load_workbook(BytesIO(download.value.path().read_bytes()))
    imported = number + 'I'
    book.active.append([None, imported, '零售', '常规等级', None, None, None, None, None, None, '验收备注'])
    stream = BytesIO()
    book.save(stream)
    with page.expect_file_chooser() as chooser:
        dialog.get_by_text('上传模板', exact=True).click()
    with page.expect_response('**/customer/import') as result:
        chooser.value.set_files({'name': 'test.xlsx', 'mimeType': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                                 'buffer': stream.getvalue()})
    assert result.value.json()['data'] == 1
    imported_code = sql(suite.state, 'SELECT number FROM customer WHERE name=' + literal(imported) +
                        ' AND frame=' + literal(me['frame']) + ' AND `user`=' + literal(me['id']))
    assert re.fullmatch(r'KH\d{8}-\d{6}', imported_code) and imported_code > allocated
    assert not errors, errors
    print('PASS download real Excel template, fill, upload and verify ownership in MySQL')

    with page.expect_response('**/customer/query-all*'):
        grid.get_by_text('仅看归属待核实').click()
    grid.locator('.el-table__row').filter(has_text=imported).locator('.el-checkbox').click()
    grid.get_by_text('导入 / 导出', exact=True).click()
    expect(dialog.get_by_role('tab', name='导出数据')).to_have_attribute('aria-selected', 'true')
    expect(panel.locator('tbody tr')).to_have_count(1)
    expect(panel.locator('tbody')).to_contain_text(imported_code)
    expect(panel.locator('tbody')).to_contain_text(me['login'])
    expect(download_button).to_contain_text('1 家')
    with page.expect_download() as download:
        download_button.click()
    sheet = load_workbook(BytesIO(download.value.path().read_bytes())).active
    headings, exported = list(sheet.values)
    assert headings == ('客户编号', '客户名称', '客户类别', '客户等级', '所属组织', '跟进人', '备注')
    assert sheet['A2'].data_type == 's' and sheet.column_dimensions['A'].width >= len(imported_code)
    assert sheet.auto_filter.ref == 'A1:G2'
    data = dict(zip(headings, exported))
    assert data['客户编号'] == imported_code and me['login'] in data['跟进人']
    assert organizations[me['frame']] in data['所属组织']
    assert data['备注'] == '验收备注' and data['客户类别'] == '零售' and data['客户等级'] == '常规等级'
    print('PASS exported workbook contains the selected customer, real department and login')

    page.goto(ROOT + '/sales-booking', wait_until='domcontentloaded')
    customer = page.locator('.customer-select input[placeholder="请选择客户"]').first
    customer.click()
    chooser = page.locator('.el-dialog:visible .customer-search-container')
    chooser.get_by_placeholder('请输入客户编号').fill(imported_code)
    expect(chooser.locator('.el-table__row')).to_have_count(1)
    chooser.locator('.el-table__row').filter(has_text=imported_code).click()
    expect(customer).to_have_value(imported)
    assert not errors, errors
    print('PASS imported customer selected in a sales order without saving a sales document')


if __name__ == '__main__':
    suite = Suite(read_state())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(viewport={'width': 1440, 'height': 900}), suite)
        finally:
            browser.close()
