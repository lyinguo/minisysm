"""Read-only Chromium acceptance for daily receipt/payment entry. No draft is saved.

Run with the same PSI_USERNAME and PSI_PASSWORD as navigation_browser_acceptance.py.
Export requests are inspected in the browser and aborted before reaching the server.
"""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in


CASES = (
    ('receipt', '收款', '客户', '/api/fund/receipt'),
    ('payment', '付款', '供应商', '/api/payment-order'),
)
READ_ONLY = {'/api/login/current-user', '/api/login/get-menus'}
READ_ONLY.update(base + suffix for _, _, _, base in CASES for suffix in ('/documents', '/options'))
EXPORTS = {base + '/export/' + mode for _, _, _, base in CASES for mode in ('simple', 'detail')}


def choose(page, selector):
    if selector.get_attribute('aria-expanded') != 'true':
        selector.click()
    menu = page.locator('[id="' + selector.get_attribute('aria-controls') + '"]')
    option = menu.locator('.el-select-dropdown__item:not(.is-disabled)').first
    expect(option).to_be_visible(timeout=12000)
    option.click()


def check(page, kind, label, partner, base, rejected, exports):
    with page.expect_response('**' + base + '/documents*') as first:
        page.goto(ROOT + '/' + kind + '-order', wait_until='domcontentloaded')
    assert first.value.ok and first.value.json()['code'] == 10000
    workspace = page.locator('.' + kind + '-workspace:visible')
    workspace.get_by_role('button', name='新建' + label + '草稿').click()
    editor = workspace.locator('.document-panel.settlement-editor:visible')
    expect(editor).to_be_visible()
    expect(workspace.locator('.settlement-list')).to_be_hidden()
    expect(page.locator('.sidebar-menu')).to_be_visible()
    inputs = editor.locator('.settlement-fields')
    partner_field = inputs.locator('.el-form .el-select input')
    account_field = inputs.locator('.el-table .el-select input').first
    amount = inputs.locator('.el-table .el-input-number input').first
    save = editor.get_by_role('button', name='保存' + label + '草稿', exact=True)
    invalid = inputs.locator('.cash-error')
    expect(amount).to_have_value('')
    expect(invalid).to_have_count(0)
    save.click()
    expect(invalid).to_have_count(3)
    expect(invalid.first).to_contain_text('请选择' + partner)
    expect(partner_field).to_be_focused()
    choose(page, partner_field)
    expect(invalid).to_have_count(2)
    save.click()
    expect(account_field).to_be_focused()
    choose(page, account_field)
    expect(invalid).to_have_count(1)
    save.click()
    expect(amount).to_be_focused()
    amount.fill('12.5')
    amount.press('Tab')
    expect(invalid).to_have_count(0)
    expect(editor).to_contain_text('实际' + label + '合计：12.5000')
    editor.get_by_role('button', name='添加账户明细').click()
    expect(invalid).to_have_count(2)
    expect(inputs.locator('.el-table .el-input-number input').last).to_have_value('')
    save.click()
    expect(inputs.locator('.el-table .el-select input').last).to_be_focused()
    inputs.get_by_role('button', name='移除').last.click()
    expect(invalid).to_have_count(0)
    expect(editor).to_contain_text('实际' + label + '合计：12.5000')
    assert not rejected, rejected
    editor.get_by_role('button', name='返回' + label + '单列表', exact=True).click()
    page.locator('.el-message-box:visible').get_by_role('button', name='取消', exact=True).click()
    expect(editor).to_be_visible()
    expect(editor).to_contain_text('实际' + label + '合计：12.5000')
    editor.get_by_role('button', name='关闭', exact=True).click()
    page.locator('.el-message-box:visible button.el-button--primary').click()
    expect(editor).to_have_count(0)
    expect(workspace.locator('.settlement-list')).to_be_visible()
    assert urlsplit(page.url).path == '/' + kind + '-order'
    print('PASS', kind, 'empty amounts, 3 required fields, first-error focus, 2nd account and discard', flush=True)

    toolbar = workspace.locator('.toolbar')
    number = toolbar.get_by_placeholder(label + '单编号')
    applied = 'QACashFieldCheck'
    number.fill(applied)
    with page.expect_response('**' + base + '/documents*') as searched:
        toolbar.get_by_role('button', name='查询', exact=True).click()
    assert searched.value.json()['code'] == 10000
    assert parse_qs(urlsplit(searched.value.url).query).get('number') == [applied]
    number.fill('QACashNotApplied')
    for mode, title in [('simple', '导出汇总'), ('detail', '导出账户明细')]:
        workspace.get_by_role('button', name='导入 / 导出').click()
        with page.expect_event('requestfailed', predicate=lambda r: urlsplit(r.url).path == base + '/export/' + mode):
            page.get_by_role('menuitem', name=title).click()
        assert exports[-1] == (base + '/export/' + mode, [applied])
    with page.expect_response('**' + base + '/documents*') as reset:
        toolbar.get_by_role('button', name='重置', exact=True).click()
    assert reset.value.json()['code'] == 10000
    assert not parse_qs(urlsplit(reset.value.url).query).get('number')
    expect(number).to_have_value('')
    print('PASS', kind, 'applied query, both export URLs (intercepted before network), reset', flush=True)


def run():
    rejected, exports, errors = [], [], []

    def guard(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(ROOT + '/'):
            return route.abort()
        if request.method == 'POST' and path == '/api/login/auth-login':
            return route.continue_()
        if request.method not in ('GET', 'HEAD'):
            rejected.append((request.method, path))
            return route.abort()
        if path in EXPORTS:
            exports.append((path, parse_qs(urlsplit(request.url).query).get('number')))
            return route.abort()
        if path.startswith('/api/') and path not in READ_ONLY:
            return route.abort()
        return route.continue_()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            context = browser.new_context(viewport={'width': 1366, 'height': 850}, service_workers='block')
            context.route('**/*', guard)
            page = context.new_page()
            page.set_default_timeout(15000)
            page.on('pageerror', lambda e: errors.append(e.name))
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            for case in CASES:
                check(page, *case, rejected, exports)
            assert len(exports) == 4 and not rejected and not errors, (rejected, errors)
            print('PASS settlement fields, no attempted business writes or page errors')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
