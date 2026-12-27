"""Read-only browser checks for posted trade lines and the expense demonstration."""
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in


def run(page):
    errors = []
    page.on('pageerror', lambda error: errors.append(error.name))

    def read_only(route):
        request = route.request
        path = urlsplit(request.url).path
        if request.url.startswith(ROOT + '/') and (request.method in ('GET', 'HEAD') or
                (request.method == 'POST' and path == '/api/login/auth-login')):
            return route.continue_()
        if request.method not in ('GET', 'HEAD'):
            errors.append('Unexpected write ' + path)
        return route.abort()

    page.route('**/*', read_only)
    page.set_default_timeout(18000)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()

    side = page.locator('.sidebar-menu')
    expect(side.get_by_text('基础资料', exact=True)).to_be_visible()
    expect(side.get_by_text('系统管理', exact=True)).to_be_visible()
    expect(side.get_by_text('购销费用', exact=True)).to_have_count(0)
    side.get_by_text('基础资料', exact=True).click()
    side.get_by_text('客户管理', exact=True).click()
    page.wait_for_url(ROOT + '/customer-manage')
    print('PASS daily master navigation, no simulated expense in sidebar')

    for path in ('/report/purchase/detail', '/report/sales/detail', '/purchase-sales-cost'):
        address = ROOT + path
        page.goto(address, wait_until='domcontentloaded')
        sidebar = page.locator('.sidebar-menu')
        source = '.sys.area' if path == '/purchase-sales-cost' else '.posted-details .grid-table'
        first = page.locator(source + ' tr.el-table__row').first
        first.wait_for()
        menu = sidebar.element_handle()
        tabs = page.locator('.el-tabs__header .el-tabs__item')
        names = tabs.all_inner_texts()
        panel = page.locator('.document-panel:visible')
        if path == '/purchase-sales-cost':
            expect(page.get_by_text('本页使用示例数据', exact=False)).to_be_visible()
            row = page.locator('tr.el-table__row:visible').filter(has_text='未结算').first
            row.locator('.el-checkbox').click()
            page.get_by_role('button', name='结算预览').click()
            back = '返回购销费用'
        else:
            number = first.locator('td').nth(6).locator('.cell').evaluate(
                '(el) => Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent).join("").trim()')
            assert number
            first.get_by_role('button', name='详情').click()
            expect(panel.locator('.line-detail')).to_contain_text(number)
            back = '返回明细列表'
        expect(panel).to_be_visible()
        expect(first).to_be_hidden()
        expect(sidebar).to_be_visible()
        assert menu.evaluate('node => node.isConnected')
        assert page.url == address and tabs.all_inner_texts() == names and len(page.context.pages) == 1
        panel.get_by_role('button', name=back).click()
        expect(first).to_be_visible()
        expect(panel).to_have_count(0)
        assert page.url == address
        print('PASS', path, 'right panel, original sidebar, tabs and return')
    for kind in ('bor', 'buy', 'sell'):
        address = ROOT + '/work-tasks?kind=' + kind + '&state=all'
        page.goto(address, wait_until='domcontentloaded')
        row = page.locator('.task-row').first
        row.wait_for()
        number = row.locator('div:first-child small').first.inner_text()
        sidebar = page.locator('.sidebar-menu')
        menu = sidebar.element_handle()
        tabs = page.locator('.el-tabs__header .el-tabs__item')
        names = tabs.all_inner_texts()
        row.locator('.operations button').last.click()
        panel = page.locator('.document-panel:visible')
        expect(panel).to_be_visible()
        if kind == 'bor':
            expect(panel.locator('.order-summary .number-input')).to_have_text(number)
        else:
            expect(panel.get_by_placeholder('自动生成', exact=True).first).to_have_value(number)
        expect(row).to_be_hidden()
        expect(sidebar).to_be_visible()
        assert menu.evaluate('node => node.isConnected')
        assert page.url == address and tabs.all_inner_texts() == names
        panel.locator('.detail-heading button').click()
        expect(row).to_be_visible()
        expect(row.locator('div:first-child small').first).to_have_text(number)
        assert page.url == address
        expect(page.locator('.resume-link')).to_have_count(0)
        row.locator('.operations button').last.click()
        expect(panel).to_be_visible()
        expect(page.locator('.doc-path:visible')).to_contain_text('任务')
        page.reload(wait_until='domcontentloaded')
        page.get_by_role('button', name='继续查看', exact=True).click()
        expect(panel).to_be_visible()
        if kind == 'bor':
            expect(panel.locator('.order-summary .number-input')).to_have_text(number)
        else:
            expect(panel.get_by_placeholder('自动生成', exact=True).first).to_have_value(number)
        page.locator('.doc-path:visible button').first.click()
        expect(row).to_be_visible()
        expect(page.locator('.resume-link')).to_have_count(0)
        assert page.url == address
        print('PASS', kind, 'matched task, exact document, retained filter, refresh and return')
    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            run(browser.new_page(viewport={'width': 1360, 'height': 900}))
        finally:
            browser.close()
