"""Read-only development-site check. Only authentication may use POST. No invoice contents logged."""
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in


def check_report(page):
    denied = []
    errors = []
    page.on('pageerror', lambda error: errors.append(error.name))

    def read_only(route):
        req = route.request
        if req.url.startswith(ROOT + '/') and (req.method in ('GET', 'HEAD') or
                (req.method == 'POST' and urlsplit(req.url).path == '/api/login/auth-login')):
            route.continue_()
        else:
            # Ignore blocked remote icons, but fail on any attempted business write.
            if req.method not in ('GET', 'HEAD'):
                denied.append(req.method)
            route.abort()

    page.route('**/*', read_only)
    page.set_default_timeout(20000)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()
    with page.expect_response('**/finance/trade-invoice/list/report*') as pending:
        page.goto(ROOT + '/purchase-sales-invoice-report', wait_until='domcontentloaded')
    response = pending.value
    assert response.ok and response.json()['code'] == 10000
    rows = response.json()['data']['rows']
    assert rows, 'A readable invoice is required for the live detail check'
    record = rows[0]
    report = page.locator('.invoice-report-container')
    assert report.get_by_role('button', name='删除', exact=True).count() == 0
    for width in (1366, 390):
        page.set_viewport_size({'width': width, 'height': 810})
        page.wait_for_timeout(350)
        report.get_by_role('button', name='详情', exact=True).first.click()
        dialog = page.locator('.document-panel.invoice-readonly:visible')
        expect(dialog).to_be_visible()
        expect(report).to_be_hidden()
        if width > 1000:
            expect(page.locator('.sidebar-menu')).to_be_visible()
        dialog.get_by_text('只读', exact=True).wait_for()
        assert dialog.locator('input, textarea, select').count() == 0
        assert not dialog.get_by_role('button', name='开票', exact=True).count()
        labels = dialog.locator('dt').all_inner_texts()
        values = dict(zip(labels, dialog.locator('dd').all_inner_texts()))
        assert values['发票号码'] == str(record.get('invNumber') or '未登记').strip()
        assert values['单据编号'] == str(record.get('number') or '未登记').strip()
        assert values['原单开票状态'] == (record.get('invoice') or '未知')
        expected_file = '无' if str(record.get('file') or '').strip() in ('', '0', '[]', 'null') else '有附件'
        assert values['开票附件'] == expected_file
        assert dialog.evaluate('el => el.scrollWidth <= el.clientWidth + 1 && el.getBoundingClientRect().right <= innerWidth')
        dialog.get_by_role('button', name='关闭', exact=True).click()
        dialog.wait_for(state='hidden')
        expect(report).to_be_visible()
        assert urlsplit(page.url).path == '/purchase-sales-invoice-report'
    assert not denied and not errors
    print('PASS invoice report matches GET result, read-only details, desktop and phone, no business writes')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            check_report(browser.new_page(viewport={'width': 1366, 'height': 810}))
        finally:
            browser.close()
