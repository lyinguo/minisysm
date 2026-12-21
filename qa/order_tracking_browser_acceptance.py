"""Read-only checks for the purchase and sales order tracking reports."""
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in


def check(page, kind):
    endpoint = '/api/j5-reportmanagement/' + kind + '-order-tracking-form'
    content = page.locator('.route-page-content')
    grid = content.locator('.el-table__body')
    groups = grid.locator('tr.el-table__row--level-0')
    search = content.get_by_role('button', name='搜索', exact=True)
    number = content.get_by_placeholder('请输入单据编号')

    def query(action, sort, index=1):
        with page.expect_response(lambda response: urlsplit(response.url).path == endpoint) as result:
            action()
        response = result.value
        params = parse_qs(urlsplit(response.url).query)
        assert response.ok and params['type'] == [str(sort)] and params['pageIndex'] == [str(index)]
        data = response.json()
        assert data.get('code') == 10000, (kind, sort, data.get('code'))
        rows = data['data']['rows']
        expect(groups).to_have_count(len(rows))
        expect(page.locator('.el-message--error:visible, .el-message--warning:visible')).to_have_count(0)
        return rows, params, data['data']['total']

    def check_group(row):
        children = row['items']
        first = {**row, **children[0]}
        groups.first.locator('.el-table__expand-icon').click()
        lines = grid.locator('tr.el-table__row--level-1:visible')
        expect(lines).to_have_count(len(children))
        for key in ('number', 'goodsName', 'warehouseName', 'frameName'):
            if first.get(key):
                assert first[key] in lines.first.inner_text(), (kind, key)
        headings = content.locator('.el-table__header th .cell').all_inner_texts()
        for label, key in [('数量', 'nums'), ('金额', 'total')]:
            column = headings.index(label)
            displayed = Decimal(lines.first.locator('td').nth(column).inner_text())
            aggregate = Decimal(groups.first.locator('td').nth(column).inner_text())
            assert displayed == Decimal(str(first.get(key) or 0)), (kind, label)
            expected = sum(Decimal(str(item.get(key) or 0)) for item in children)
            assert abs(aggregate - expected) < Decimal('0.000001'), (kind, label)
        groups.first.locator('.el-table__expand-icon').click()

    def export(sort):
        with page.expect_response(lambda res: urlsplit(res.url).path == endpoint + '/export') as response:
            with page.expect_download() as result:
                content.get_by_role('button', name='导出', exact=True).click()
        params = parse_qs(urlsplit(response.value.url).query)
        assert response.value.ok and params['type'] == [str(sort)]
        assert not result.value.failure() and result.value.suggested_filename.endswith('.xlsx')
        with ZipFile(result.value.path()) as workbook:
            assert 'xl/worksheets/sheet1.xml' in workbook.namelist()
            assert workbook.testzip() is None

    url = ROOT + '/report/' + kind + '/order-followup'
    rows, params, total = query(lambda: page.goto(url, wait_until='domcontentloaded'), 0)
    assert rows and params['pageSize'] == ['10'], 'Requires existing read-only order records'
    check_group(rows[0])
    export(0)
    if total > 10:
        next_rows, _, _ = query(content.locator('.el-pager li').get_by_text('2', exact=True).click, 0, 2)
        assert next_rows[0]['number'] != rows[0]['number']
    number.fill(rows[0]['number'])
    matches, _, _ = query(lambda: number.press('Enter'), 0)
    assert any(row['number'] == rows[0]['number'] for row in matches)
    number.fill('QA-NO-ORDER-TEST')
    empty, _, _ = query(search.click, 0)
    assert empty == []
    number.fill('')
    content.get_by_role('button', name='日期与排序', exact=True).click()
    content.locator('.searchFrom .el-select').last.click()
    page.locator('.el-select-dropdown__item:visible').get_by_text('商品排序', exact=True).click()
    for label, text in [('单据开始日期', '2000-01-01'), ('单据结束日期', '2099-12-31')]:
        field = content.get_by_placeholder(label)
        field.fill(text)
        field.press('Enter')
    products, filtered, _ = query(search.click, 1)
    assert filtered['begintime'] == ['2000-01-01'] and filtered['endtime'] == ['2099-12-31']
    check_group(products[0])
    export(1)
    restored, params, _ = query(content.get_by_role('button', name='刷新', exact=True).click, 0)
    assert restored and 'begintime' not in params and 'number' not in params
    print('PASS', kind, 'initial, groups, amounts, paging, number filter, empty result, dates, sorts, exports, refresh')


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            errors = []
            page.set_default_timeout(15000)
            page.on('pageerror', lambda error: errors.append(error.name))
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            for kind in ('purchase', 'sales'):
                check(page, kind)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == '__main__':
    main()
