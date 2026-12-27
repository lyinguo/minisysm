"""Exercise the current Vue invoice form against QA login, gateway and finance only."""
import re
from playwright.sync_api import expect, sync_playwright
from invoice_number_acceptance import Invoices
from work_tasks_acceptance import makeUser
from acceptance import literal, sql


def check(page, suite):
    admin = makeUser('0')
    key = suite.source()
    code = 'IV' + key[:16]
    errors, submissions = [], []
    page.set_default_timeout(15000)
    page.on('pageerror', lambda error: errors.append(error.name))

    def isolate(route):
        req = route.request
        if req.url.startswith('http://localhost:3000/api/'):
            suffix = req.url.split('/api/', 1)[1]
            if not (suffix.startswith('login/') or suffix.startswith('finance/trade-invoice/')):
                return route.abort()
            if suffix == 'finance/trade-invoice/add':
                submissions.append(req.post_data_json)
            return route.fulfill(response=route.fetch(url='http://127.0.0.1:18001/' + suffix, max_redirects=0))
        if req.url.startswith('http://localhost:3000/') and req.method == 'GET':
            return route.continue_()
        return route.abort()

    page.route('**/*', isolate)
    page.goto('http://localhost:3000/login', wait_until='domcontentloaded')
    page.get_by_placeholder('请输入账号').fill(admin[1])
    page.get_by_placeholder('请输入密码').fill(admin[2])
    page.locator('.login-button').click()
    page.wait_for_url('**/dashboard')
    with page.expect_response('**/finance/trade-invoice/list/invoice*'):
        page.goto('http://localhost:3000/purchase-sales-invoice', wait_until='domcontentloaded')
    grid = page.locator('.invoice-container')
    search = grid.locator('.quick-field input').first
    search.fill(code)
    with page.expect_response('**/finance/trade-invoice/list/invoice*'):
        grid.get_by_role('button', name='搜索', exact=True).first.click()
    row = grid.locator('.el-table__row').filter(has_text=code)
    expect(row).to_have_count(1)
    row.locator('.el-checkbox').first.click()
    start = grid.get_by_role('button', name='开票', exact=True)
    start.click()
    dialog = page.locator('.document-panel.invoice-editor:visible')
    expect(dialog).to_be_visible()
    expect(grid).to_be_hidden()
    expect(page.locator('.sidebar-menu')).to_be_visible()
    expect(dialog.locator('.auto-number')).to_contain_text('自动生成')
    expect(dialog.locator('.auto-number input')).to_have_count(0)
    dialog.get_by_role('button', name='关闭', exact=True).click()
    dialog.wait_for(state='hidden')
    expect(grid).to_be_visible()
    expect(row.locator('.el-checkbox input').first).to_be_checked()
    assert not submissions
    start.click()
    dialog.get_by_placeholder('请输入票面上的购买方名称').fill('QA buyer')
    amount = dialog.locator('.amounts input').first
    amount.fill('36.52')
    amount.press('Tab')
    expect(dialog.locator('.amounts b')).to_contain_text('36.52')
    with page.expect_response('**/finance/trade-invoice/add') as posted:
        dialog.get_by_text('确认登记', exact=True).click()
    result = posted.value.json()
    assert result['code'] == 10000 and re.fullmatch(r'FP[0-9]{8}-[0-9]{6,}', result['data'])
    assert len(submissions) == 1 and 'number' not in submissions[0]
    number = result['data']
    expect(grid.locator('.number-result')).to_contain_text(number)
    expect(row).to_contain_text('部分开票')
    assert sql(suite.state, 'SELECT number FROM invoice WHERE `class`=' + literal(key)) == number
    original_url = page.url
    grid.get_by_text('查看这张发票', exact=True).click()
    report = page.locator('.invoice-report-container')
    expect(report.locator('.el-table__row')).to_have_count(1)
    expect(report.locator('.el-table__row')).to_contain_text(number)
    report.get_by_text('详情', exact=True).first.click()
    detail = page.locator('.document-panel.invoice-readonly:visible')
    expect(report).to_be_hidden()
    expect(grid).to_be_hidden()
    expect(page.locator('.sidebar-menu')).to_be_visible()
    expect(detail).to_contain_text(number)
    expect(detail).to_contain_text(code)
    expect(detail).to_contain_text('36.52')
    expect(detail.locator('input')).to_have_count(0)
    detail.get_by_role('button', name='返回发票列表', exact=True).click()
    expect(report).to_be_visible()
    page.locator('.linked-document:visible > .source-link').get_by_role('button').click()
    expect(grid).to_be_visible()
    expect(search).to_have_value(code)
    expect(grid.locator('.number-result')).to_contain_text(number)
    assert page.url == original_url and len(page.context.pages) == 1
    assert not errors, errors
    print('PASS cancel, immutable system number, partial amount, persisted number, direct report and read-only detail')


if __name__ == '__main__':
    suite = Invoices()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            check(browser.new_page(viewport={'width': 1440, 'height': 900}), suite)
        finally:
            browser.close()
