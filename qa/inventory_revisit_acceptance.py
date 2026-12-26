"""Read-only checks for inventory search, tab caching and ledger filters on a running site."""
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in
from warehouse_fields_acceptance import STOCK, is_response, params, result

DETAIL = STOCK + '/detail'


def run():
    errors, blocked, lists, pending = [], [], [], []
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
        if path == STOCK:
            lists.append(request)
            if hold:
                pending.append(route)
                return
        return route.continue_()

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
            with page.expect_response(is_response(STOCK)) as initial:
                page.locator('.daily').get_by_role('button', name='查询库存').click()
            data = result(initial.value)
            assert data['rows'], 'This read-only check needs at least one inventory item'
            product = next((row for row in data['rows'] if row.get('number') and row.get('totalStock')),
                           next(row for row in data['rows'] if row.get('number')))
            number = product['number']
            stock = page.locator('.stock.area:visible')
            stock.get_by_placeholder('请输入商品编号').fill(number)
            search = stock.get_by_role('button', name='搜索', exact=True).first
            hold = True
            with page.expect_request(is_response(STOCK, goodsNumber=number)):
                search.click()
            search.click()
            page.wait_for_timeout(250)
            assert len(lists) == 2 and len(pending) == 1, 'Expected one opening read plus one simultaneous search'
            hold = False
            with page.expect_response(is_response(STOCK, goodsNumber=number)) as filtered:
                pending.pop().continue_()
            matches = result(filtered.value)
            row = stock.locator('tr.el-table__row').filter(has_text=number).first
            expect(row).to_be_visible()
            assert matches['rows']
            print('PASS identical pending inventory filters issue one request')
            with page.expect_response(is_response(DETAIL, goodsId=str(product['id']))) as history:
                row.get_by_role('button', name='详情').click()
            ledger = result(history.value)
            dialog = page.get_by_role('dialog', name='库存详情')
            expect(dialog).to_be_visible()
            form = dialog.locator('.history-filters')
            form.locator('.el-select').click()
            options = page.locator('.el-select-dropdown__item:visible')
            for label in ('采购单', '调拨单'):
                options.get_by_text(label, exact=True).click()
            page.keyboard.press('Escape')
            with page.expect_response(is_response(DETAIL)) as searched:
                form.get_by_role('button', name='查询', exact=True).click()
            selected = result(searched.value)
            assert set(params(searched.value)['documentTypes']) == {'buy', 'swap', 'swapOut', 'swapEnter'}
            allowed = {'采购单', '调拨单', '调拨单-入', '调拨单-出'}
            assert all(row['type'] in allowed for row in selected['rows'])
            if any(row['type'] in allowed for row in ledger['rows']):
                assert selected['total'] > 0
            print('PASS purchase and both transfer directions filter by ledger code, matched', selected['total'])
            # Back and forward also exercise modal cleanup after navigation outside the tab bar.
            page.go_back(wait_until='commit')
            page.wait_for_url(ROOT + '/dashboard', wait_until='commit')
            expect(dialog).to_have_count(0)
            with page.expect_response(is_response(STOCK, goodsNumber=number)) as revisit:
                page.locator('[id="tab-/inventory-query"]').click()
            result(revisit.value)
            expect(row).to_be_visible()
            expect(stock.get_by_placeholder('请输入商品编号')).to_have_value(number)
            expect(dialog).to_have_count(0)
            assert len(lists) == 3
            print('PASS cache preserves filter, removes old modal and re-reads stock once')
            with page.expect_response(is_response(STOCK, goodsNumber=number)) as refreshed:
                stock.get_by_role('button', name='刷新', exact=True).click()
            result(refreshed.value)
            assert len(lists) == 4
            assert not errors and not blocked, (errors, blocked)
            print('PASS manual refresh always reaches the server')
            menu = page.locator('.sidebar-menu')
            sale = menu.get_by_text('销售单', exact=True).first
            if not sale.is_visible():
                menu.get_by_text('销售管理', exact=True).click()
            sale.click()
            page.wait_for_url(ROOT + '/sales-order', wait_until='commit')
            with page.expect_response(is_response(STOCK, goodsNumber=number)) as from_sale:
                page.locator('[id="tab-/inventory-query"]').click()
            result(from_sale.value)
            expect(row).to_be_visible()
            assert len(lists) == 5 and not errors and not blocked, (len(lists), errors, blocked)
            print('PASS sales to inventory tab retains the query and reads inventory exactly once')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
