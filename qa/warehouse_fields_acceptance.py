"""Read-only checks for the local inventory filter, transfer and stocktake forms."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in


WAREHOUSES = '/api/basic_information/warehouse/query-list'
STOCK = '/api/j2-store/inventory/query/list/select'


def params(response):
    return parse_qs(urlsplit(response.url).query)


def is_response(path, **expected):
    def matches(response):
        return (urlsplit(response.url).path == path and
                all(params(response).get(k) == [v] for k, v in expected.items()))
    return matches


def result(response):
    assert response.ok
    body = response.json()
    assert body['code'] == 10000, (urlsplit(response.url).path, body.get('code'))
    return body['data']


def inventory(page):
    with page.expect_response(is_response(STOCK)) as stock:
        page.goto(ROOT + '/inventory-query', wait_until='domcontentloaded')
    result(stock.value)
    field = page.locator('.inventory-search .warehouse-filter')
    search = field.locator('input')
    requests = []

    def count(request):
        if urlsplit(request.url).path == WAREHOUSES:
            requests.append(request)

    page.on('request', count)
    with page.expect_response(is_response(WAREHOUSES, pageIndex='1', pageSize='50')) as initial:
        search.click()
    records = result(initial.value)['rows']
    item = next(row for row in records if row.get('name') and row.get('number'))
    options = page.locator('.el-select-dropdown__item:visible')
    expect(options.first).to_be_visible()
    assert len(requests) == 1, 'Opening the warehouse selector must load only the first page'
    for token in [item['name'], item['number']]:
        with page.expect_response(is_response(WAREHOUSES, name=token)) as by_name, \
             page.expect_response(is_response(WAREHOUSES, number=token)) as by_number:
            search.fill(token)
        result(by_name.value)
        result(by_number.value)
        expect(options.filter(has_text=item['number']).first).to_be_visible()
    with page.expect_response(is_response(STOCK)) as selected:
        options.filter(has_text=item['number']).first.click()
    result(selected.value)
    assert params(selected.value).get('warehouseId') == [str(item['id'])]
    expect(field).to_contain_text(item['name'])
    field.hover()
    with page.expect_response(is_response(STOCK)) as cleared:
        field.locator('.el-select__clear').click()
    result(cleared.value)
    assert 'warehouseId' not in params(cleared.value)
    page.remove_listener('request', count)
    print('PASS inventory: one opening page, name/code lookup, selected warehouse id, clear to all', flush=True)


def movement(page, counting):
    path = '/inventory-check' if counting else '/transfer-order'
    page.goto(ROOT + path, wait_until='domcontentloaded')
    panel = page.locator('.movement-workspace')
    add = panel.get_by_role('button', name='选择商品', exact=True)
    save = panel.get_by_role('button', name='保存草稿', exact=True)
    expect(add).to_be_enabled(timeout=15000)
    expect(panel.locator('table')).to_have_count(0)
    expect(save).to_have_count(0)
    expect(panel.get_by_role('button', name='删除草稿')).to_have_count(0)
    with page.expect_response(is_response('/api/goods/query-list')) as offered:
        add.click()
    products = result(offered.value)['rows']
    index = next(i for i, row in enumerate(products)
                 if str(row.get('type', 0)) == '0' and str(row.get('batch', 0)) == '0'
                 and str(row.get('serial', 0)) == '0')
    page.locator('.operation-pop-dialog:visible .el-table__row').nth(index).locator('.el-checkbox').first.click()
    page.get_by_text('确认选择（1）', exact=True).click()
    expect(panel.locator('tbody tr')).to_have_count(1)
    expect(save).to_be_enabled()
    qty = panel.locator('input[aria-label="实盘数量"]' if counting else 'input[aria-label="调拨数量"]')
    qty.fill('' if counting else '0')
    save.click()
    expect(panel.locator('.invalid')).to_have_count(2 if counting else 3)
    first = panel.locator('td.invalid').first
    expect(first.locator('input')).to_be_focused()
    expect(first).to_be_in_viewport()
    expect(first).to_contain_text('请选择盘点仓库' if counting else '请选择调出仓库')
    qty.fill('0' if counting else '1')
    expect(panel.locator('.invalid')).to_have_count(1 if counting else 2)
    if not counting:
        fields = panel.locator('td input[role="combobox"]')
        expect(fields).to_have_count(2)
        for selector in fields.all():
            if selector.get_attribute('aria-expanded') != 'true':
                selector.click()
            menu = page.locator('[id="' + selector.get_attribute('aria-controls') + '"]')
            expect(menu).to_be_visible()
            menu.get_by_role('option').first.click()
            expect(menu).to_be_hidden()
        expect(panel.locator('.invalid')).to_have_count(1)
        expect(panel.locator('.invalid')).to_contain_text('调入仓库不能与调出仓库相同')
        save.click()
        expect(panel.locator('.invalid input')).to_be_focused()
    for width in [390, 1366]:
        page.set_viewport_size({'width': width, 'height': 840})
        expect(save).to_be_visible()
        assert panel.evaluate('e => e.scrollWidth <= e.clientWidth + 2')
    panel.get_by_role('button', name='移除', exact=True).click()
    expect(save).to_have_count(0)
    print('PASS', path, 'empty, select, block invalid save and focus, correct quantity, narrow layout and remove', flush=True)


def run():
    errors, blocked = [], []

    def guard(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        if req.method in ('GET', 'HEAD') or (req.method == 'POST' and path == '/api/login/auth-login'):
            return route.continue_()
        blocked.append((req.method, path))
        return route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1366, 'height': 840}, service_workers='block')
            page.route('**/*', guard)
            page.on('pageerror', lambda error: errors.append(error.name))
            page.set_default_timeout(16000)
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            inventory(page)
            movement(page, False)
            movement(page, True)
            assert not errors, errors
            assert not blocked, blocked
            print('PASS no browser errors and no attempted business writes')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
