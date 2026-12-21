"""Read-only browser checks using the full navigation tree and local dev services."""
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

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
    if path == '/transfer-account-report':
        # The simplified page keeps both filters visible next to the number lookup.
        header = content.locator('.transfer-register header')
        expect(header.get_by_placeholder('开始日期')).to_be_visible()
        expect(header.get_by_placeholder('结束日期')).to_be_visible()
        header.locator('.el-select').click()
        choose = page.locator('.el-select-dropdown__item:visible').get_by_text('未审核', exact=True)
        req = query(page, endpoint, choose.click, marker='examine=0')
        assert parse_qs(urlsplit(req.url).query)['examine'] == ['0']
        req = query(page, endpoint, reset.click, marker='examine=', reset=True)
        assert 'examine' not in parse_qs(urlsplit(req.url).query)
        expect(header.get_by_text('全部审核状态', exact=True)).to_be_visible()
        return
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


DETAILS = {
    '/report/purchase/detail': '/api/j5-reportmanagement/procurement-detail-form/query',
    '/report/sales/detail': '/api/j5-reportmanagement/sales-detail-form/query',
}
SUMMARIES = {'/report/purchase/summary': 'warehouse', '/report/sales/summary': 'warehouseId'}
TOOLBARS = {
    '/customer-manage': ('搜索客户名称', '/api/basic_information/customer/query-all'),
    '/supplier-manage': ('供应商名称', '/api/basic_information/supplier/querySupplierList'),
    '/serial-query': ('序列号', '/api/j2-store/serial/list'),
    '/other-inbound-report': ('单据编号', '/api/transfer/report-documents/entry'),
    '/other-outbound-report': ('单据编号', '/api/transfer/report-documents/extry'),
    '/transfer-order-report': ('单据编号', '/api/transfer/report-documents/swap'),
    '/receipt-order-report': ('收款单编号', '/api/fund/receipt/documents'),
    '/payment-order-report': ('付款单编号', '/api/payment-order/documents'),
}


def check_toolbar(page, content, path):
    placeholder, endpoint = TOOLBARS[path]
    bar = content.locator('.toolbar:visible, .operation-left:visible').first
    field = bar.get_by_placeholder(placeholder, exact=True)
    field.fill(MARKER)
    query(page, endpoint, bar.get_by_role('button', name='查询', exact=True).click)
    query(page, endpoint, bar.get_by_role('button', name='重置', exact=True).click, reset=True)
    expect(field).to_have_value('')


def check_warehouse(page, content, path):
    """Exercise the actual picker. Check both the display value and the submitted name or ID."""
    detail = path in DETAILS
    if not detail:
        content.get_by_text('更多筛选', exact=True).first.click()
    if detail:
        remark = content.get_by_placeholder('请输入备注信息')
        expect(remark).to_be_hidden()
        content.get_by_text('更多筛选', exact=True).click()
        remark.fill(MARKER)
        content.get_by_text('收起筛选', exact=False).click()
        expect(remark).to_be_hidden()
        expect(content.get_by_text('更多筛选（已选 1 项）', exact=True)).to_be_visible()
    field = content.get_by_placeholder('请选择仓库', exact=True)
    if detail:
        with page.expect_response('**/basic_information/warehouse/query-list*') as choices:
            field.click()
        warehouse_id = str(choices.value.json()['data']['rows'][0]['id'])
    else:
        field.click()
    dialog = page.locator('.el-dialog:visible .warehouse-search-container')
    dialog.locator('.el-table__body tr:visible').first.click()
    expect(dialog).to_have_count(0)
    clear = content.get_by_role('button', name='清除仓库', exact=True)
    expect(clear).to_be_visible()
    warehouse = field.input_value()
    assert warehouse
    other = content.get_by_placeholder('请输入单据编号' if detail else '请输入商品名称', exact=True)
    other.fill(MARKER)
    endpoint = DETAILS[path] if detail else ENDPOINTS[path]
    search = content.get_by_text('搜索', exact=True).first
    selected = parse_qs(urlsplit(query(page, endpoint, search.click).url).query)
    key = SUMMARIES.get(path, 'warehouse')
    assert selected.get(key), path
    if detail:
        assert selected[key] == [warehouse_id], path
    elif key == 'warehouse':
        assert selected[key] == [warehouse], path
    if detail:
        assert selected.get('data') == [MARKER]
        request = query(page, endpoint, clear.click)
    else:
        clear.click()
        request = query(page, endpoint, search.click)
    expect(field).to_have_value('')
    expect(clear).to_have_count(0)
    expect(dialog).to_have_count(0)
    expect(other).to_have_value(MARKER)
    after = parse_qs(urlsplit(request.url).query, keep_blank_values=True)
    assert not {'warehouse', 'warehouseId'} & after.keys(), path
    assert after.get('pageIndex') == ['1'], path
    if detail:
        query(page, endpoint, content.get_by_text('刷新', exact=True).first.click)
        expect(other).to_have_value(MARKER)
    reset = query(page, endpoint, content.get_by_text('重置', exact=True).first.click, reset=True)
    expect(other).to_have_value('')
    if detail:
        expect(content.get_by_text('更多筛选', exact=True)).to_be_visible()
        rows = reset.response().json()['data'].get('rows', [])
        expect(content.locator('.grid-table .el-table__body .el-table__row')).to_have_count(len(rows))
        totals = content.locator('.amount-summary .amount-value')
        for index, flag in enumerate([1, 0]):
            expected = sum(Decimal(str(row.get('tpt') or 0)) for row in rows if row['type'] == flag)
            visible = totals.nth(index).inner_text().replace('¥', '').replace(',', '')
            assert Decimal(visible) == abs(expected), (path, 'incorrect tax-inclusive subtotal', flag)
        if rows:
            guide = page.locator('.page-guide')
            assert '只统计已审核的' in guide.inner_text()
            expect(guide.get_by_role('button', name='查订单到货进度' if 'purchase' in path else '查订单发货进度')).to_be_visible()
            badge = content.locator('.grid-table .kind').first
            assert badge.evaluate("el => el.getClientRects().length === 1"), path
            content.locator('.grid-table').get_by_role('button', name='详情', exact=True).first.click()
            info = page.locator('.line-detail:visible')
            expect(info).to_contain_text(rows[0]['number'])
            expect(info).to_contain_text('税额')
            page.keyboard.press('Escape')
            expect(info).to_have_count(0)
            with page.expect_download(timeout=15000) as file:
                content.get_by_role('button', name='导出全部结果').click()
            download = file.value
            try:
                assert download.suggested_filename.endswith('.xlsx')
                with download.path().open('rb') as stream:
                    assert stream.read(4) == b'PK\x03\x04'
            finally:
                download.delete()


def main():
    visited = set()
    failures = []

    expected = set(ENDPOINTS) | set(DETAILS) | set(TOOLBARS) | {'/sysmanage/import'}

    def visit(page, content, path):
        if path not in expected:
            return
        visited.add(path)
        try:
            if path == '/sysmanage/import':
                check_templates(page, content)
            elif path in TOOLBARS:
                check_toolbar(page, content, path)
            elif path in DETAILS:
                check_warehouse(page, content, path)
            else:
                check_filters(page, content, path)
                if path in SUMMARIES:
                    check_warehouse(page, content, path)
            print('SEARCH OK', path, flush=True)
        except Exception as error:
            failures.append((path, type(error).__name__, (str(error).splitlines() or ['assertion failed'])[0][:180]))
            print('SEARCH FAILED', failures[-1], flush=True)
            page.keyboard.press('Escape')
            page.mouse.click(2, 2)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(viewport={'width': 1366, 'height': 850}), on_first_visit=visit)
        finally:
            browser.close()
    assert visited == expected, expected - visited
    assert not failures, failures
    print('PASS search and reset across', len(visited), 'pages')


if __name__ == '__main__':
    main()
