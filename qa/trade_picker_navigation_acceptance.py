"""Read-only browser acceptance for product and customer pickers on cached trade pages."""
import re
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in


def run():
    blocked, errors = [], []
    stock_reads = {
        '/api/j3-purchase/purchase-order/supply/eligible',
        '/api/j3-purchase/purchase-order/supply/catalog',
        '/api/sale/order/stock-plan',
        '/api/sale/order/saleOrdersList'
    }

    def guard(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(ROOT + '/'):
            return route.abort()
        if request.method not in ('GET', 'HEAD') and not (
                request.method == 'POST' and (path == '/api/login/auth-login' or path in stock_reads)):
            blocked.append(path)
            return route.abort()
        return route.continue_()

    def navigate(label, path):
        search = page.locator('.navigation-search input').first
        search.click()
        search.fill(label)
        page.locator('.navigation-search__label:visible').filter(has_text=re.compile(
            '^' + re.escape(label) + '$')).first.click()
        page.wait_for_url(ROOT + path)
        expect(page.locator('.route-page-content')).to_be_visible()
        page.wait_for_load_state('networkidle')

    def unlocked():
        expect(page.locator('.el-overlay:visible,.el-dialog:visible')).to_have_count(0)
        expect(page.locator('body')).not_to_have_class(re.compile(r'el-popup-parent--hidden'))

    def leave_and_return(previous, path, selector):
        opener = page.locator('.route-page-content').locator(selector).first
        expect(opener).to_be_visible()
        opener.click()
        expect(page.locator('.el-dialog:visible').first).to_be_visible()
        page.go_back(wait_until='commit')
        page.wait_for_url(ROOT + previous)
        unlocked()
        page.locator(f'[id="tab-{path}"]').click()
        page.wait_for_url(ROOT + path)
        expect(opener).to_be_visible()
        page.wait_for_load_state('networkidle')
        unlocked()
        # Closing a picker by navigation must not leave focus trapped on the old dialog.
        opener.click()
        expect(page.locator('.el-dialog:visible').first).to_be_visible()
        page.keyboard.press('Escape')
        unlocked()
        print('PASS back, reactivation, reopen and close', path, selector)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1366, 'height': 768}, service_workers='block')
            page.route('**/*', guard)
            page.on('pageerror', lambda error: errors.append(error.name))
            page.set_default_timeout(20000)
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            previous = '/dashboard'
            for label, path in [('采购订单', '/purchase-booking'), ('采购单', '/purchase-order'),
                                ('销售订单', '/sales-booking'), ('销售单', '/sales-order')]:
                navigate(label, path)
                if path == '/purchase-booking':
                    remark = page.get_by_placeholder('采购备注（可选）', exact=True)
                    remark.fill('QA-KEEP-DRAFT')
                leave_and_return(previous, path, '.order-items-empty button')
                if path == '/purchase-booking':
                    expect(remark).to_have_value('QA-KEEP-DRAFT')
                if path.startswith('/sales-'):
                    leave_and_return(previous, path, '.customer-select input')
                previous = path
            assert not errors and not blocked, (errors, blocked)
        finally:
            browser.close()


if __name__ == '__main__':
    run()
