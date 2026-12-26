"""Read-only browser checks for batch filters, warehouse scope and tab reactivation."""
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in
from warehouse_fields_acceptance import STOCK, WAREHOUSES, is_response, params, result


BATCH = '/api/j2-store/batch/list'
DETAIL = '/api/j2-store/batch/detail'


def batches(row):
    return (row.get('noAttrBatches') or []) + [
        batch for attr in row.get('attrBatches') or [] for batch in attr.get('batches') or []
    ]


def run():
    lists, blocked, errors, pending = [], [], [], []
    hold = False

    def guard(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(ROOT + '/'):
            return route.abort()
        if request.method not in ('GET', 'HEAD') and not (
            request.method == 'POST' and path == '/api/login/auth-login'
        ):
            blocked.append(path)
            return route.abort()
        if path == BATCH:
            lists.append(request)
            if hold:
                pending.append(route)
                return
        return route.continue_()

    def read(path, click, **expected):
        with page.expect_response(is_response(path, **expected)) as response:
            click()
        return result(response.value), params(response.value)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1366, 'height': 840}, service_workers='block')
            page.route('**/*', guard)
            page.on('pageerror', lambda error: errors.append(error.name))
            page.set_default_timeout(15000)
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            initial, _ = read(BATCH, lambda: page.goto(ROOT + '/batch-query', wait_until='domcontentloaded'))
            grid = page.locator('.stock.area:visible')
            rows = grid.locator('tr.el-table__row')
            options = page.locator('.el-select-dropdown__item:visible')
            size = grid.locator('.el-pagination .el-select')
            size.click()
            resized, _ = read(BATCH, options.filter(has_text='20条/页').first.click, pageIndex='1', pageSize='20')
            assert int(resized['total']) == int(initial['total']) and len(lists) == 2
            print('PASS batch page size change triggers one matching server request')

            item = next((row for row in resized['rows'] if row.get('number') and batches(row)
                         and row.get('goodsWarehouses') and batches(row)[0].get('batchNumber')), None)
            assert item, 'This check needs a batch-numbered product with at least one warehouse'
            number = batches(item)[0]['batchNumber']
            grid.get_by_placeholder('请输入批次号码').fill(number)
            search = grid.get_by_role('button', name='搜索', exact=True).first
            filtered, _ = read(BATCH, search.click, pageSize='20', batchNumber=number)
            row = next(r for r in filtered['rows'] if r['id'] == item['id'])
            warehouse = row['goodsWarehouses'][0]
            warehouse_id = str(warehouse['warehouseId'])
            selector = grid.locator('.inventory-search .warehouse-filter')
            field = selector.locator('input')
            read(WAREHOUSES, field.click, pageSize='50')
            name = warehouse['warehouseName']
            records, _ = read(WAREHOUSES, lambda: field.fill(name), name=name)
            target = next(r for r in records['rows'] if str(r['id']) == warehouse_id)
            matched, _ = read(BATCH, options.filter(has_text=target['number'] or warehouse_id).first.click,
                              warehouseIds=warehouse_id, pageSize='20', batchNumber=number)
            expect(selector).to_contain_text(name)
            assert len(lists) == 4
            print('PASS batch number and warehouse use a real warehouse ID and retain page size')

            scoped = next(r for r in matched['rows'] if r['id'] == item['id'])
            ids = {str(d['batchId']) for b in batches(scoped) for d in b['batchDocuments']}
            details = rows.filter(has_text=item['number']).first.get_by_role('button', name='详情')
            ledger, query = read(DETAIL, details.click, warehouseIds=warehouse_id)
            assert set(query['pid']) == ids
            dialog = page.get_by_role('dialog', name='批次详情')
            form = dialog.locator('.history-filters')
            form.locator('.el-select').click()
            for label in ['采购单', '调拨单']:
                options.get_by_text(label, exact=True).click()
            page.keyboard.press('Escape')
            selected, query = read(DETAIL, form.get_by_role('button', name='查询', exact=True).click,
                                   warehouseIds=warehouse_id)
            assert set(query['type']) == {'buy', 'swap', 'swapEnter', 'swapOut'}
            allowed = {'采购单', '调拨单', '调拨单-入', '调拨单-出'}
            assert all(r['type'] in allowed for r in selected['rows'])
            if any(r['type'] in allowed for r in ledger['rows']):
                assert selected['total'] > 0
            reset, query = read(DETAIL, form.get_by_role('button', name='重置', exact=True).click,
                                warehouseIds=warehouse_id)
            assert 'type' not in query and set(query['pid']) == ids and reset['total'] == ledger['total']
            print('PASS batch detail type selection and reset retain warehouse and batch IDs')
            page.keyboard.press('Escape')
            expect(dialog).to_have_count(0)

            menu = page.locator('.sidebar-menu')
            stock = menu.get_by_text('库存查询', exact=True).first
            if not stock.is_visible():
                menu.get_by_text('仓库管理', exact=True).click()
            read(STOCK, stock.click)
            read(BATCH, page.locator('[id="tab-/batch-query"]').click, pageSize='20',
                 warehouseIds=warehouse_id, batchNumber=number)
            expect(selector).to_contain_text(name)
            assert len(lists) == 5
            print('PASS batch tab returns with one fresh read and restored warehouse selection')
            read(WAREHOUSES, field.click, pageSize='50')
            page.keyboard.press('Escape')
            print('PASS warehouse picker reloads after switching tabs')

            hold = True
            with page.expect_request(is_response(BATCH, batchNumber=number)):
                search.click()
            search.click()
            page.wait_for_timeout(220)
            assert len(pending) == 1 and len(lists) == 6
            hold = False
            cleared, query = read(BATCH, grid.get_by_role('button', name='重置', exact=True).first.click,
                                  pageSize='20', pageIndex='1')
            assert set(query) == {'pageIndex', 'pageSize'} and cleared['total'] == initial['total']
            read(BATCH, pending.pop().continue_, batchNumber=number)
            page.wait_for_timeout(250)
            expect(grid.get_by_placeholder('请输入批次号码')).to_have_value('')
            expect(rows.first).to_be_visible()
            expect(grid.locator('.el-pagination__total')).to_contain_text(str(initial['total']))
            assert len(lists) == 7 and not errors and not blocked, (len(lists), errors, blocked)
            print('PASS duplicate pending searches merge, reset discards the delayed response')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
