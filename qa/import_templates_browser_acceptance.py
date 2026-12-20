"""Local browser acceptance. --isolated checks real imports using dedicated QA services."""
import argparse
from io import BytesIO
import os
from urllib.parse import urlsplit
from uuid import uuid4

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright

ROOT = 'http://localhost:3000'
ARCHIVE = '/api/j1-sysc/import-template'
FILE_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
MODULES = [
    ('供应商', 'supplier', 'supplier', '导入 / 导出'),
    ('客户', 'customer', 'customer', '导入 / 导出'),
    ('商品', 'product', 'goods', '批量'),
    ('仓库', 'warehouse', 'warehouse', '批量'),
]


def button(parent, label):
    return parent.get_by_role('button', name=label, exact=True)


def workbook(filename, content):
    return {'name': filename + '.xlsx', 'mimeType': FILE_TYPE, 'buffer': content}


def qa_services(pw):
    from acceptance import authenticate_isolated, read_state, sql
    state = read_state()
    if state['basic_port'] != 18021:
        raise RuntimeError('Expected isolated basic service')
    _, token, identity = authenticate_isolated(state)
    basic = pw.request.new_context(extra_http_headers={'Authorization': 'Bearer ' + token})
    archive = pw.request.new_context()
    # Prove the test ports serve the isolated schema before routing browser writes.
    owner = basic.get('http://127.0.0.1:18021/basic_information/customer/ownership-options',
                      max_redirects=0).json()['data']['currentUserId']
    if owner != identity['id']:
        raise RuntimeError('Unverified test identity')
    key = uuid4().hex
    sql(state, f"INSERT INTO tmpl_import(id,name,code,save_type,save_path,status) "
               f"VALUES('{key}','{key}','{key}','local','local:qa-unused',0)")
    try:
        rows = archive.get('http://127.0.0.1:18027/import-template/list',
                           params={'templateName': key, 'pageIndex': 1, 'pageSize': 30},
                           max_redirects=0).json()['data']['rows']
        if len(rows) != 1 or rows[0]['id'] != key:
            raise RuntimeError('Unverified archive service')
    finally:
        sql(state, f"DELETE FROM tmpl_import WHERE id='{key}' AND code='{key}'")
    return state, basic, archive


def exercise(pw, page, isolated):
    errors, archive_requests = [], []
    if isolated:
        state, basic, archive = qa_services(pw)

    def intercept(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        if path.startswith(ARCHIVE + '/'):
            archive_requests.append(path)
        if isolated and path.startswith(('/api/basic_information/', '/api/goods/', ARCHIVE + '/')):
            is_archive = path.startswith(ARCHIVE + '/')
            client = archive if is_archive else basic
            prefix = '/api/j1-sysc' if is_archive else '/api'
            port = 18027 if is_archive else 18021
            target = f'http://127.0.0.1:{port}' + req.url[len(ROOT + prefix):]
            response = client.fetch(target, method=req.method, data=req.post_data_buffer,
                                    headers={'Content-Type': req.headers.get('content-type', 'application/json')},
                                    max_redirects=0)
            assert not 300 <= response.status < 400
            return route.fulfill(response=response)
        if req.method in ('GET', 'HEAD') or path == '/api/login/auth-login':
            return route.continue_()
        route.abort()

    page.route('**/*', intercept)
    page.on('pageerror', lambda error: errors.append(error.name))
    page.set_default_timeout(18000)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.get_by_placeholder('请输入账号').fill(os.environ['PSI_USERNAME'])
    page.get_by_placeholder('请输入密码').fill(os.environ['PSI_PASSWORD'])
    page.locator('.login-button').click()
    page.locator('.dashboard-section-heading').first.wait_for()
    dialog = page.get_by_role('dialog')
    catalog = page.locator('.catalog')
    for name, path, table, entry in MODULES:
        page.goto(ROOT + '/sysmanage/import', wait_until='domcontentloaded')
        card = catalog.get_by_role('article', name=name + '导入模板')
        button(card, '查看填写示例').click()
        expect(dialog).to_contain_text('必填')
        columns = dialog.locator('tbody tr td:first-child').all_inner_texts()
        button(dialog, '关闭').click()
        with page.expect_download() as event:
            button(card, '下载模板').click()
        content = event.value.path().read_bytes()
        book = load_workbook(BytesIO(content))
        data, example = book.worksheets
        assert data.max_row == 1 and example.title == '填写示例'
        assert [c.value for c in data[1]] == columns == [c.value for c in example[1]]
        assert all(c.value is not None for c, required in zip(example[2], example[3]) if required.value == '必填')
        assert not archive_requests
        if name == '供应商':
            original = content
        button(card, '去' + name + '管理').click()
        page.wait_for_url(ROOT + '/' + path + '-manage')
        button(page.locator('.routerPage'), entry).click()
        expect(dialog).to_contain_text('导入数据')
        with page.expect_download() as standard:
            button(dialog, '下载模板').click()
        reference = load_workbook(BytesIO(standard.value.path().read_bytes()))
        assert [c.value for c in reference.active[1]] == columns
        print('PASS', name, 'preview, workbook and actual import entry', flush=True)
        if not isolated:
            continue
        from acceptance import sql
        count = int(sql(state, f"SELECT COUNT(*) FROM {table}"))
        if name in ('供应商', '客户'):
            dialog.get_by_text('由我跟进', exact=True).click()
        values = [cell.value for cell in example[2]]
        number = 'QAT' + uuid4().hex[:12]
        values[columns.index(name + '编号')] = number
        values[columns.index(name + '名称')] = name + number
        data.append(values)
        buf = BytesIO()
        book.save(buf)
        with page.expect_file_chooser() as choose:
            button(dialog, '上传模板').click()
        with page.expect_response('**/' + table + '/import') as result:
            choose.value.set_files(workbook(number, buf.getvalue()))
        body = result.value.json()
        assert body['code'] == 10000, (table, body['code'], body.get('message'))
        assert sql(state, f"SELECT COUNT(*) FROM {table} WHERE number='{number}'") == '1'
        assert int(sql(state, f"SELECT COUNT(*) FROM {table}")) == count + 1
        print('PASS', name, 'isolated workbook import and persistence', flush=True)

    page.goto(ROOT + '/sysmanage/import', wait_until='domcontentloaded')
    page.set_viewport_size({'width': 390, 'height': 840})
    catalog.wait_for()
    assert catalog.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
    page.set_viewport_size({'width': 1440, 'height': 900})
    with page.expect_response('**/import-template/list*') as listing:
        page.get_by_role('tab', name='已上传的模板').click()
    panel = page.locator('.template-page')
    if isolated:
        archive_test(page, panel, dialog, original, state)
    else:
        row = panel.locator('.el-table__row').first
        if listing.value.json()['data']['total']:
            page.route('**/import-template/file/*', lambda r: r.fulfill(status=500, json={
                'code': 9999, 'message': '历史模板文件存储在 FastDFS，当前无法访问。'}))
            for action in ('详情', '编辑'):
                button(row, action).click()
                button(dialog, '下载原文件').click()
                button(dialog, '业务模板（含示例）').click()
                catalog.wait_for()
                page.get_by_role('tab', name='已上传的模板').click()
            print('PASS simulated legacy storage failure and recovery')
    assert not errors, errors
    assert not page.locator('vite-error-overlay').count()


def archive_test(page, panel, dialog, content, state):
    from acceptance import sql
    name = 'blank_' + uuid4().hex[:14]
    button(panel, '上传模板文件').click()
    dialog.locator('input[type=file]').set_input_files(workbook(name, content))
    button(dialog, '添加').click()
    row = panel.locator('.el-table__row').filter(has_text=name)
    row.wait_for()
    assert sql(state, f"SELECT COUNT(*) FROM tmpl_import WHERE name='{name}'") == '1'
    button(row, '详情').click()
    with page.expect_download() as result:
        button(dialog, '下载原文件').click()
    assert result.value.path().read_bytes() == content
    button(dialog, '关闭').click()
    button(row, '编辑').click()
    button(dialog, '更换文件').click()
    book = load_workbook(BytesIO(content))
    book.worksheets[1]['A10'] = 'QA replacement'
    replacement = BytesIO()
    book.save(replacement)
    dialog.locator('input[type=file]').set_input_files(workbook(name, replacement.getvalue()))
    with page.expect_response('**/import-template/update/*') as update:
        button(dialog, '保存').click()
    assert update.value.json()['code'] == 10000
    expect(dialog).to_be_hidden()
    button(row, '详情').click()
    with page.expect_download() as result:
        button(dialog, '下载原文件').click()
    assert result.value.path().read_bytes() == replacement.getvalue()
    button(dialog, '关闭').click()
    button(row, '删除').click()
    button(page.locator('.el-message-box'), '确定').click()
    expect(row).to_have_count(0)
    assert sql(state, f"SELECT COUNT(*) FROM tmpl_import WHERE name='{name}'") == '0'
    print('PASS archive upload, replacement, byte-identical downloads and removal in QA')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--isolated', action='store_true')
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        try:
            exercise(driver, browser.new_page(viewport={'width': 1440, 'height': 900}),
                     parser.parse_args().isolated)
        finally:
            browser.close()
