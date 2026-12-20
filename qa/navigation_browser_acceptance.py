"""Read-only navigation checks for the local development site. Requires Playwright Chromium."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


ROOT = 'http://localhost:3000'
BUILD = os.environ.get('PSI_TEST_BUILD') == '1'
SITE = Path(__file__).resolve().parent / 'runtime' / 'navigation-site'
ALIASES = {'/room/serial': '/serial-query', '/room/batch': '/batch-query', '/room/stock': '/inventory-query'}


def recovery(page):
    """Simulate a failed first visit, without changing the running app or its services."""
    module = '**/src/views/LoginView.vue*'
    page.route(module, lambda route: route.abort())
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.get_by_text('页面加载失败', exact=True).wait_for()
    page.unroute(module)
    page.get_by_role('button', name='重新加载').click()
    page.locator('.login-form button.login-button').wait_for()


def exercise(page):
    page.set_default_timeout(15000)
    errors, reloads = [], []
    page.on('pageerror', lambda error: errors.append((urlsplit(page.url).path, error.name)))
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.get_by_placeholder('请输入账号').fill(os.environ['PSI_USERNAME'])
    page.get_by_placeholder('请输入密码').fill(os.environ['PSI_PASSWORD'])
    page.on('request', lambda req: reloads.append(urlsplit(req.url).path)
            if req.resource_type == 'document' else None)
    with page.expect_response('**/api/login/get-menus*') as result:
        page.locator('.login-button').click()
    tree = result.value.json()['data']
    page.locator('.dashboard-section-heading').first.wait_for()
    if BUILD:
        # Use the dev login session with a production build compiled against /api.
        # Only this Playwright page sees the compiled site. The user's server is unchanged.
        def local_site(request):
            url = request.request.url
            path = urlsplit(url).path
            if not url.startswith(ROOT + '/'):
                request.abort()
            elif path.startswith('/static/'):
                asset = (SITE / path.lstrip('/')).resolve()
                asset.relative_to(SITE.resolve())
                request.fulfill(path=asset)
            elif request.request.resource_type == 'document':
                request.fulfill(path=SITE / 'index.html')
            else:
                request.continue_()
        page.route('**/*', local_site)
        assert not reloads
        page.reload(wait_until='domcontentloaded')
        page.locator('.dashboard-section-heading').first.wait_for()
        assert page.locator('script[src^="/static/"]').count()
        assert reloads == ['/dashboard']
        reloads.clear()
    page.locator('.chart-panel canvas').first.wait_for()
    menu = page.locator('.sidebar-menu')
    tabs = page.locator('.main > .el-tabs')
    content = page.locator('.routerPage .route-page-content')
    visited = set()

    def check(path):
        page.wait_for_url(ROOT + path, wait_until='commit')
        tabs.locator(f'[id="tab-{path}"].is-active').wait_for(state='attached')
        content.locator(':scope > *').first.wait_for(state='attached')
        assert content.count() == 1 and content.inner_text().strip(), path
        assert not page.locator('.routerPage .el-result--error').count(), path
        assert not reloads, ('unexpected full reload', reloads)
        assert not errors, errors
        visited.add(path)

    def walk(items, parent):
        for item in items:
            name = item['name']
            if name == '首页':
                continue
            if item.get('children'):
                group = parent.locator('.el-sub-menu').filter(
                    has=page.locator(':scope > .el-sub-menu__title').get_by_text(name, exact=True))
                if 'is-opened' not in group.get_attribute('class'):
                    group.locator(':scope > .el-sub-menu__title').click()
                walk(item['children'], group)
                continue
            href = item.get('href') or item.get('resource')
            path = ALIASES.get(href, href)
            if name == '数据备份':
                path = '/system/backup'
            leaf = parent.locator('.el-menu-item').filter(has_text=name).first
            label = leaf.get_by_text(name, exact=True)
            if label.count():
                label.first.click()
            else:
                leaf.click()
            check(path)
            if leaf.locator('.report-btn').count():
                leaf.locator('.report-btn').click()
                check(item.get('reportHref') or path + '-report')
                if path == '/purchase-return':
                    assert content.locator('.el-tabs__item.is-active').inner_text() == '已保存退货单'
            print('OK', path, flush=True)

    check('/dashboard')
    # Hold a lazy module until after the user clicks back to the still active page.
    menu.get_by_text('采购管理', exact=True).click()
    menu.get_by_text('采购订单', exact=True).click()
    check('/purchase-booking')
    remark = content.locator('.purchase-entry textarea')
    remark.fill('QA-NAVIGATION')
    if not BUILD:
        module = '**/src/views/purchase/order/PurchaseOrder.vue*'
        pending = []
        page.route(module, lambda request: pending.append(request))
        with page.expect_request(module):
            menu.get_by_text('采购单', exact=True).click()
        page.locator('.navigation-progress').wait_for()
        menu.get_by_text('采购订单', exact=True).click()
        assert pending
        page.unroute(module)
        for request in pending:
            request.continue_()
        page.locator('.navigation-progress').wait_for(state='hidden')
        check('/purchase-booking')
        assert not tabs.locator('[id="tab-/purchase-order"]').count()
    menu.get_by_text('销售管理', exact=True).click()
    menu.get_by_text('销售订单', exact=True).click()
    check('/sales-booking')
    tabs.locator('[id="tab-/purchase-booking"]').click()
    check('/purchase-booking')
    assert remark.input_value() == 'QA-NAVIGATION'
    remark.fill('')
    walk(tree, menu)
    menu.get_by_text('工作台', exact=True).click()
    check('/dashboard')
    menu.locator(':scope > .el-sub-menu > .el-sub-menu__title').get_by_text('仓库管理', exact=True).click()
    serial_url = '**/api/j2-store/serial/**'
    pending = []
    page.route(serial_url, lambda request: pending.append(request))
    with page.expect_request(serial_url):
        menu.get_by_text('序列查询', exact=True).click()
    check('/serial-query')
    assert not page.locator('.el-loading-mask.is-fullscreen:visible').count()
    field = content.get_by_placeholder('序列号', exact=True)
    field.fill('QA-NAVIGATION')
    menu.get_by_text('库存查询', exact=True).click()
    check('/inventory-query')
    assert pending
    page.unroute(serial_url)
    for request in pending:
        request.continue_()
    tabs.locator('[id="tab-/serial-query"]').click()
    check('/serial-query')
    assert field.input_value() == 'QA-NAVIGATION'
    tabs.locator('[id="tab-/serial-query"] .is-icon-close').click()
    tabs.locator('[id="tab-/serial-query"]').wait_for(state='detached')
    menu.get_by_text('序列查询', exact=True).click()
    check('/serial-query')
    assert not field.input_value()
    assert len(visited) >= 80, 'Use an account with the complete navigation tree'
    print(f'PASS {len(visited)} distinct destinations, tab restore and eviction, no full reloads')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            recovery(page)
            exercise(page)
        finally:
            browser.close()
