"""Dictionary navigation checks. --isolated additionally exercises writes against a verified QA database."""
import argparse
import os
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

ROOT = 'http://localhost:3000'
PREFIX = '/api/j1-sysc/dictionary-manager'
QA_API = 'http://127.0.0.1:18027/dictionary-manager'
ITEMS = '/dict-queryList'
TYPES = '/dict-queryList-type'


def verify_qa(client, state):
    """Prove the test service reads the isolated schema before allowing any UI mutations."""
    from acceptance import sql
    marker = uuid4().hex
    sql(state, f"INSERT INTO dict_type(id,name,code) VALUES('{marker}','{marker}','{marker}')")
    try:
        response = client.get(QA_API + TYPES, params={'code': marker, 'pageIndex': 1, 'pageSize': 30},
                              max_redirects=0)
        rows = response.json()['data']['rows']
        if len(rows) != 1 or rows[0]['id'] != marker:
            raise RuntimeError('Cannot confirm isolated dictionary service')
    finally:
        sql(state, f"DELETE FROM dict_type WHERE id='{marker}' AND code='{marker}'")


def button(parent, name):
    return parent.get_by_role('button', name=name, exact=True)


def query(page, endpoint, action, **expected):
    def matches(response):
        return urlsplit(response.url).path == PREFIX + endpoint and response.request.method == 'GET'
    with page.expect_response(matches) as result:
        action()
    params = parse_qs(urlsplit(result.value.url).query)
    for key, value in expected.items():
        assert params.get(key) == [value], key
    body = result.value.json()
    assert body['code'] == 10000
    panel = page.locator('.dictionary-panel:visible')
    expect(panel.locator('.el-table__row')).to_have_count(len(body['data']['rows']))
    return body['data']['rows']


def browse(page, panel, tabs):
    rows = panel.locator('.el-table__row')
    first = rows.first
    first.wait_for()
    expect(panel.locator('.el-form-item__label')).to_have_text(['字典类型', '字典名称', '字典值'])
    if panel.locator('button.btn-next:enabled').count():
        data = query(page, ITEMS, panel.locator('button.btn-next').click, pageIndex='2')
        expect(first.locator('.row-name')).to_have_text(data[0]['name'])
    data = query(page, ITEMS, button(panel, '重置').click, pageIndex='1')
    example = next(row for row in data if row.get('tid') and row.get('type_name'))
    data = query(page, TYPES, tabs.nth(1).click)
    expect(panel.locator('.el-form-item__label')).to_have_text(['类型名称', '类型编码'])
    group = next(row for row in data if row['id'] == example['tid'])
    code = panel.get_by_placeholder('输入类型编码')
    code.fill(group['code'])
    query(page, TYPES, lambda: code.press('Enter'), code=group['code'])
    row = rows.filter(has=page.get_by_text(group['code'], exact=True)).first
    items = query(page, ITEMS, button(row, '查看字典项').click, tid=group['id'], pageIndex='1')
    assert items and all(item['tid'] == group['id'] for item in items)
    expect(panel.locator('.el-select__selected-item').filter(has_text=group['name']).first).to_be_visible()
    button(panel, '新增字典项').click()
    dialog = page.get_by_role('dialog')
    expect(dialog).to_contain_text(group['name'])
    button(dialog, '取消').click()
    expect(dialog).to_be_hidden()
    panel.get_by_placeholder('输入名称').fill(example['name'])
    panel.get_by_placeholder('输入字典值').fill(example['value'])
    data = query(page, ITEMS, button(panel, '查询').click, tid=group['id'], name=example['name'],
                 value=example['value'])
    assert example['id'] in [row['id'] for row in data]
    expect(first).to_contain_text(example['name'])
    query(page, ITEMS, button(panel, '重置').click)
    expect(panel.get_by_placeholder('输入名称')).to_have_value('')
    expect(panel.get_by_placeholder('输入字典值')).to_have_value('')
    expect(panel).to_contain_text('全部类型')
    print('PASS dictionary filters, code search, linked list, preselected add dialog, reset')
    for width in (1440, 1280, 1024, 768, 390):
        page.set_viewport_size({'width': width, 'height': 850})
        if width == 390:
            page.goto(ROOT + '/sysmanage/dictionary', wait_until='domcontentloaded')
        for index, title in enumerate(('字典项', '字典类型')):
            tabs.nth(index).click()
            first.wait_for()
            for label in ('查询', '重置', '刷新', '新增' + title):
                button(panel, label).click(trial=True)
            for label in ('编辑', '删除'):
                button(first, label).click(trial=True)
            if width == 390:
                expect(first.locator('.row-meta')).to_be_visible()
            assert first.evaluate("""row => {
                const viewport = row.closest('.el-scrollbar__wrap')
                const cells = Array.from(row.cells)
                return viewport.scrollWidth <= viewport.clientWidth + 1 &&
                    cells.slice(1).every((cell, index) =>
                        cell.getBoundingClientRect().left >= cells[index].getBoundingClientRect().right - 1)
            }"""), (width, title, 'columns overlap or overflow')
            assert panel.evaluate('(el) => el.scrollWidth <= el.clientWidth + 1'), (width, title)
            assert not panel.locator('.dropdown-button').count()
    print('PASS both tabs at five widths, labels and actionable buttons')


def write_test(page, panel, tabs, state):
    from acceptance import sql
    code = 'qa_' + uuid4().hex[:12]
    name = 'Type_' + code
    item = 'Item_' + code
    dialog = page.get_by_role('dialog')
    types = tabs.nth(1)
    rows = panel.locator('.el-table__row')
    group = rows.filter(has_text=name)
    entry = rows.filter(has_text=item)
    types.click()
    button(panel, '新增字典类型').click()
    dialog.get_by_placeholder('请输入字典类型名称').fill(name)
    dialog.get_by_placeholder('请输入唯一编码').fill(code)
    button(dialog, '确定').click()
    expect(dialog).to_be_hidden()
    panel.get_by_placeholder('输入类型编码').fill(code)
    query(page, TYPES, button(panel, '查询').click, code=code)
    group.wait_for()
    tid = sql(state, f"SELECT id FROM dict_type WHERE code='{code}'")
    assert tid.isalnum() and len(tid) == 32
    button(group, '编辑').click()
    dialog.locator('textarea').fill('updated')
    button(dialog, '保存').click()
    expect(group).to_contain_text('updated')
    assert sql(state, f"SELECT remark FROM dict_type WHERE id='{tid}'") == 'updated'
    query(page, ITEMS, button(group, '查看字典项').click, tid=tid)
    button(panel, '新增字典项').click()
    expect(dialog).to_contain_text(name)
    dialog.get_by_placeholder('用户看到的名称', exact=False).fill(item)
    dialog.get_by_placeholder('系统保存的值', exact=False).fill('A1')
    button(dialog, '添加').click()
    entry.wait_for()
    assert sql(state, f"SELECT value FROM dict WHERE tid='{tid}' AND name='{item}'") == 'A1'
    button(entry, '编辑').click()
    dialog.get_by_placeholder('系统保存的值', exact=False).fill('A2')
    button(dialog, '保存').click()
    expect(entry).to_contain_text('A2')
    assert sql(state, f"SELECT value FROM dict WHERE tid='{tid}'") == 'A2'
    types.click()
    button(group, '删除').click()
    with page.expect_response('**/remove-dict-type/*') as blocked:
        button(dialog, '删除').click()
    assert blocked.value.json()['code'] != 10000
    assert sql(state, f"SELECT COUNT(*) FROM dict_type WHERE id='{tid}'") == '1'
    query(page, ITEMS, button(group, '查看字典项').click, tid=tid)
    button(entry, '删除').click()
    button(dialog, '删除').click()
    expect(entry).to_have_count(0)
    assert sql(state, f"SELECT COUNT(*) FROM dict WHERE tid='{tid}'") == '0'
    types.click()
    button(group, '删除').click()
    button(dialog, '删除').click()
    expect(group).to_have_count(0)
    assert sql(state, f"SELECT COUNT(*) FROM dict_type WHERE id='{tid}'") == '0'
    tabs.first.click()
    expect(panel).to_contain_text('全部类型')
    print('PASS isolated type and item create, edit, reference guard, deletion and database checks')


def run(pw, isolated):
    state = None
    if isolated:
        from acceptance import read_state
        state = read_state()
        client = pw.request.new_context()
        verify_qa(client, state)

    def route_request(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            route.abort()
        elif isolated and (path == PREFIX or path.startswith(PREFIX + '/')):
            # A separate client never receives the local login headers or cookies.
            target = QA_API + req.url[len(ROOT + PREFIX):]
            response = client.fetch(target, method=req.method, max_redirects=0,
                                    data=req.post_data_json if req.post_data else None)
            assert not (300 <= response.status < 400)
            route.fulfill(json=response.json(), status=response.status)
        elif req.method in ('GET', 'HEAD') or path == '/api/login/auth-login':
            route.continue_()
        else:
            route.abort()

    browser = pw.chromium.launch(headless=True)
    try:
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(e.name))
        page.set_default_timeout(15000)
        page.route('**/*', route_request)
        page.goto(ROOT + '/login', wait_until='domcontentloaded')
        page.get_by_placeholder('请输入账号').fill(os.environ['PSI_USERNAME'])
        page.get_by_placeholder('请输入密码').fill(os.environ['PSI_PASSWORD'])
        page.locator('.login-button').click()
        page.locator('.dashboard-section-heading').first.wait_for()
        page.goto(ROOT + '/sysmanage/dictionary', wait_until='domcontentloaded')
        panel = page.locator('.dictionary-panel:visible')
        tabs = page.locator('.dictionary-page [role=tab]')
        if isolated:
            write_test(page, panel, tabs, state)
        else:
            browse(page, panel, tabs)
        assert not errors, errors
        assert not page.locator('vite-error-overlay').count()
    finally:
        browser.close()
        if isolated:
            client.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--isolated', action='store_true')
    with sync_playwright() as playwright:
        run(playwright, parser.parse_args().isolated)
