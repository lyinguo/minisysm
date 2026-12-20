"""Read-only browser checks using the full navigation tree and local dev services."""
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import exercise


ENDPOINTS = {
    '/product-manage': '/api/goods/query-list',
    '/warehouse-manage': '/api/basic_information/warehouse/query-list',
    '/fund-account': '/api/account/list',
    '/income-expense-category': '/api/j7-sysargs/iet/queryList',
    '/memo-manage': '/api/j7-sysargs/code/getCodeList',
    '/auxiliary-property': '/api/j7-sysargs/attribute/record',
    '/user-role': '/api/c1-systemparameters/role/query-all',
    '/staff-manage': '/api/c1-systemparameters/personnel/query-by-list',
    '/operation-log': '/api/c1-systemparameters/log/query-log',
    '/purchase-booking-report': '/api/j3-purchase/purchase-order/list',
    '/sales-booking-report': '/api/sale/order/saleOrdersList',
    '/inventory-query': '/api/j2-store/inventory/query/list/select',
    '/batch-query': '/api/j2-store/batch/list',
    '/writeoff-order-report': '/api/verification-sheet/list/bill-written',
    '/transfer-account-report': '/api/allot/getAllotList',
    '/other-income-report': '/api/finance/other-income/list',
    '/other-expense-report': '/api/finance/other-expense/list',
    '/purchase-sales-cost': None,
    '/purchase-sales-cost-report': '/api/finance/trade-expense/list',
    '/purchase-sales-invoice': '/api/finance/trade-invoice/list/invoice',
    '/purchase-sales-invoice-report': '/api/finance/trade-invoice/list/report',
    '/report/purchase/summary': '/api/j5-reportmanagement/purchase-order-summary-form',
    '/report/purchase/ranking': '/api/j5-reportmanagement/purchase-ranking-form',
    '/report/sales/summary': '/api/j5-reportmanagement/sales-summary',
    '/report/sales/ranking': '/api/j5-reportmanagement/sales-ranking-table',
    '/report/fund/current-account': '/api/j5-reportmanagement/cash-bank-statement',
    '/report/fund/receivable-detail': '/api/j5-reportmanagement/detailed-account-receivable-statement',
    '/report/fund/payable-detail': '/api/j5-reportmanagement/detailed-account-payable-statement/query',
    '/report/fund/customer-statement': '/api/j5-reportmanagement/customer-statement',
    '/report/fund/supplier-statement': '/api/j5-reportmanagement/supplier-statement',
    '/report/fund/other-receipt-detail': '/api/j5-reportmanagement/other-income-expenditure/query',
    '/report/fund/profit-statement': '/api/j5-reportmanagement/profit',
    '/report/fund/debt-age-analysis': '/api/j5-reportmanagement/unit-arrears-report-form',
}
MARKER = 'QAfind7891'
DATE_REPORT = '/report/fund/profit-statement'
STATEMENTS = ('/report/fund/customer-statement', '/report/fund/supplier-statement')


def query(page, endpoint, action, marker=MARKER, reset=False):
    def matches(response):
        request = response.request
        return (urlsplit(request.url).path == endpoint and
                (marker in (request.url + (request.post_data or ''))) != reset)

    with page.expect_response(matches, timeout=8000) as result:
        action()
    response = result.value
    assert response.ok, (endpoint, response.status)
    code = response.json().get('code')
    assert str(code) in ('10000', '200', '0'), (endpoint, code)
    if not reset and endpoint == ENDPOINTS['/writeoff-order-report']:
        result = response.json()['data']
        assert result['rows'] == [] and result['total'] == 0, 'Expected a normal empty write-off page'
    return response.request


def check_templates(page, content):
    field = content.get_by_placeholder('按名称或用途搜索', exact=False)
    cards = content.locator('article')
    expect(cards).to_have_count(4)
    field.fill('供应商导入模板')
    expect(cards).to_have_count(1)
    expect(cards.first.locator('h3')).to_contain_text('供应商')
    field.fill('销售')
    expect(cards.first).to_be_visible()
    field.fill(MARKER)
    expect(content.get_by_text('没有匹配的业务模板', exact=False)).to_be_visible()
    content.locator('.catalog-search').get_by_text('重置').click()
    expect(cards).to_have_count(4)
    content.get_by_role('tab', name='已上传的模板').click()
    archive = content.locator('.archive-filters')
    name = archive.get_by_placeholder('模板名称')
    name.fill(MARKER)
    endpoint = '/api/j1-sysc/import-template/list'
    query(page, endpoint, lambda: name.press('Enter'))
    query(page, endpoint, archive.get_by_text('重置').click, reset=True)
    expect(name).to_have_value('')


def check_filters(page, content, path):
    group = content.locator('.quick-lookup:visible, .search-trigger-group:visible')
    expect(group).to_have_count(1)
    fields = group.locator('input:visible')
    expect(fields.first).to_be_visible()
    for field in fields.all():
        assert field.get_attribute('placeholder') not in ('', None, '...', '…'), path
    search = group.get_by_text('搜索', exact=True)
    reset = group.get_by_text('重置', exact=True)
    expect(search).to_be_visible()
    expect(reset).to_be_visible()
    endpoint = ENDPOINTS[path]
    if path == DATE_REPORT:
        expect(fields).to_have_count(2)
        fields.first.fill('2025-01-01')
        fields.first.press('Enter')
        fields.last.fill('2025-01-31')
        fields.last.press('Enter')
        query(page, endpoint, search.click, marker='2025-01-01')
        query(page, endpoint, reset.click, marker='2025-01-01', reset=True)
        return
    if endpoint is None:
        # The cost entry page filters an in-memory table, unlike its report.
        rows = content.locator('.el-table__body tr:visible')
        expect(rows.first).to_be_visible()
        fields.first.fill(MARKER)
        search.click()
        expect(rows).to_have_count(0)
        reset.click()
        expect(rows.first).to_be_visible()
    else:
        fields.first.fill(MARKER)
        query(page, endpoint, lambda: fields.first.press('Enter'))
        if fields.count() > 1:
            fields.first.fill('')
            fields.last.fill(MARKER)
            query(page, endpoint, search.click)
        if path in STATEMENTS:
            reset.click()
            expect(content.get_by_text('或在更多筛选中选择', exact=False)).to_be_visible()
        else:
            query(page, endpoint, reset.click, reset=True)
    for field in fields.all():
        expect(field).to_have_value('')
    more = content.get_by_text('更多筛选', exact=True).first
    more.click()
    panel = page.locator('.el-popover:visible, .dropdown-content:visible, .filter-panel:visible')
    expect(panel.first).to_be_visible()
    expect(panel.first.locator('input').first).to_be_visible()
    if path == '/sales-booking-report':
        panel.locator('.el-select').first.click()
        page.locator('.el-select-dropdown__item:visible').get_by_text('未审核', exact=True).click()
        with page.expect_response('**/saleOrdersList*') as response:
            panel.get_by_text('搜索', exact=True).click()
        assert response.value.request.post_data_json['examine'] == 0
        assert response.value.json()['code'] == 10000
    elif content.get_by_text('收起筛选', exact=True).count():
        content.get_by_text('收起筛选', exact=True).first.click()
    else:
        more.click()
    expect(panel).to_have_count(0)


def main():
    visited = set()
    failures = []

    def visit(page, content, path):
        if path not in ENDPOINTS and path != '/sysmanage/import':
            return
        visited.add(path)
        try:
            if path == '/sysmanage/import':
                check_templates(page, content)
            else:
                check_filters(page, content, path)
            print('SEARCH OK', path, flush=True)
        except Exception as error:
            failures.append((path, type(error).__name__, str(error).splitlines()[0][:180]))
            print('SEARCH FAILED', failures[-1], flush=True)
            page.keyboard.press('Escape')
            page.mouse.click(2, 2)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(viewport={'width': 1366, 'height': 850}), on_first_visit=visit)
        finally:
            browser.close()
    assert visited == set(ENDPOINTS) | {'/sysmanage/import'}, set(ENDPOINTS) - visited
    assert not failures, failures
    print('PASS search and reset across', len(visited), 'pages')


if __name__ == '__main__':
    main()
