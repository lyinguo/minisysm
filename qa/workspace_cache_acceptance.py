"""Exercise real metadata caching, live stock and browser session changes in one fresh context."""
import re
from collections import Counter
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in

OWNERS = '/api/basic_information/customer/ownership-options'
CUSTOMERS = '/api/basic_information/customer/query-all'
SUPPLIERS = '/api/basic_information/supplier/querySupplierList'
STOCK = '/api/j2-store/inventory/query/list/select'


def run():
    counts = Counter()
    blocked, errors = [], []

    def guard(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(ROOT + '/'):
            return route.abort()
        if request.method not in ('GET', 'HEAD') and not (
                request.method == 'POST' and path == '/api/login/auth-login'):
            blocked.append(path)
            return route.abort()
        if path.startswith('/api/'):
            counts[path] += 1
        route.continue_()

    def expect_read(path):
        return page.expect_response(lambda response: urlsplit(response.url).path == path)

    def check(response):
        assert response.value.ok and response.value.json()['code'] == 10000

    def open_view(name, path, endpoint):
        box = page.locator('.navigation-search input').first
        box.click()
        box.fill(name)
        with expect_read(endpoint) as result:
            page.locator('.navigation-search__label:visible').filter(has_text=re.compile('^' + re.escape(name) + '$')).first.click()
        check(result)
        page.wait_for_url(ROOT + '/' + path)

    def switch(path, endpoint):
        with expect_read(endpoint) as result:
            page.locator(f'[id="tab-/{path}"]').click()
        check(result)
        page.wait_for_url(ROOT + '/' + path)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            context = browser.new_context(viewport={'width': 1366, 'height': 768}, service_workers='block')
            context.route('**/*', guard)
            page = context.new_page()
            page.set_default_timeout(20000)
            page.on('pageerror', lambda error: errors.append(error.name))
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            with expect_read(OWNERS) as owners:
                open_view('客户管理', 'customer-manage', CUSTOMERS)
            check(owners)
            open_view('供应商管理', 'supplier-manage', SUPPLIERS)
            page.wait_for_load_state('networkidle')
            assert counts[OWNERS] == 1
            print('PASS customer and supplier share directory, each reads its own business list')

            with expect_read(OWNERS) as owners, expect_read(SUPPLIERS) as refreshed:
                page.locator('.route-page-content').get_by_role('button', name='刷新', exact=True).first.click()
            check(owners)
            check(refreshed)
            assert counts[OWNERS] == 2 and counts[SUPPLIERS] == 2
            page.get_by_role('button', name='刷新当前页面').click()
            with expect_read(OWNERS) as owners, expect_read(SUPPLIERS) as refreshed:
                page.get_by_role('button', name='重新加载', exact=True).click()
            check(owners)
            check(refreshed)
            assert counts[OWNERS] == 3 and counts[SUPPLIERS] == 3
            print('PASS manual refresh reads fresh options and documents')

            open_view('库存查询', 'inventory-query', STOCK)
            switch('customer-manage', CUSTOMERS)
            switch('inventory-query', STOCK)
            page.wait_for_load_state('networkidle')
            assert counts[STOCK] == 2 and counts[CUSTOMERS] == 2
            assert counts['/api/login/current-user'] == counts['/api/login/get-menus'] == 1
            print('PASS one inventory read per visit, session bootstrapped once')

            other = context.new_page()
            other.goto(ROOT + '/dashboard', wait_until='domcontentloaded')
            other.locator('.dashboard-section-heading').first.wait_for()
            # Emulate the marker of a new login only in this disposable browser context.
            other.evaluate("localStorage.setItem('psi.loginInstance', 'qa-new-session')")
            page.wait_for_url(ROOT + '/login')
            expect(page.locator('.login-button')).to_be_visible()
            expect(page.locator('.route-page-content')).to_have_count(0)
            assert other.evaluate("!!localStorage.getItem('token')")
            assert not blocked and not errors, (blocked, errors)
            print('PASS old tab leaves its workspace and does not clear the new session')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
