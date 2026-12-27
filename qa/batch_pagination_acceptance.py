"""Exercise the batch list with at least 60 batch products in the dedicated QA database.

Sign in to the local workspace for navigation. Only batch list requests are redirected
to the QA store, using its own disposable identity. No normal business writes.
"""
from decimal import Decimal
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

from acceptance import Suite, literal, read_state, sql
from batch_revisit_acceptance import BATCH
from navigation_browser_acceptance import ROOT, sign_in
from warehouse_fields_acceptance import is_response, result


def run():
    state = read_state()
    assert state['store_port'] == 18020
    suite = Suite(state)
    ordered = sql(state, 'SELECT id FROM goods WHERE batch=1 AND COALESCE(type,0)!=1 '
                          'ORDER BY name,id').splitlines()
    expected = ordered[:60]
    assert len(expected) == 60, 'Need at least three pages of batch products in QA'
    requests, blocked, errors = [], [], []

    def guard(route):
        request = route.request
        url = urlsplit(request.url)
        if not request.url.startswith(ROOT + '/') or not (
            request.method in ('GET', 'HEAD') or
            (request.method == 'POST' and url.path == '/api/login/auth-login')
        ):
            blocked.append(url.path)
            return route.abort()
        if url.path == BATCH:
            requests.append(url.query)
            payload = suite.request('GET', '/batch/list?' + url.query, service='store')
            return route.fulfill(json=payload)
        return route.continue_()

    def read_page(index, size, action):
        count = len(requests)
        with page.expect_response(is_response(BATCH, pageIndex=str(index), pageSize=str(size))) as reply:
            action()
        data = result(reply.value)
        rows = grid.locator('tr.el-table__row:visible')
        expect(rows).to_have_count(size)
        assert len(data['rows']) == size
        numbers = [str(item['number']) for item in data['rows']]
        assert all(number in line for number, line in zip(numbers, rows.all_inner_texts()))
        assert len(requests) == count + 1, 'One request per page change'
        return [str(item['id']) for item in data['rows']]

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1366, 'height': 840}, service_workers='block')
            page.on('pageerror', lambda error: errors.append(error.name))
            page.route('**/*', guard)
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            grid = page.locator('.stock.area:visible')
            initial = read_page(1, 30, lambda: page.goto(ROOT + '/batch-query', wait_until='domcontentloaded'))
            grid.locator('.el-pagination .el-select').click()
            choice = page.locator('.el-select-dropdown__item:visible').filter(has_text='20条/页').first
            items = read_page(1, 20, choice.click)
            for index in (2, 3):
                button = grid.locator('.el-pager').get_by_text(str(index), exact=True)
                items += read_page(index, 20, button.click)
            print('Three pages:', len(items), 'items,', len(set(items)), 'unique,',
                  len(set(expected) - set(items)), 'missing from the expected first 60')
            assert len(set(items)) == 60, 'Batch pages overlap'
            assert items == expected and initial == items[:30], 'Inconsistent order across page sizes'
            repeat = read_page(2, 20, grid.locator('.el-pagination .btn-prev').click)
            assert repeat == items[20:40]
            assert not blocked and not errors and len(requests) == 5
            print('PASS 30 to 20 rows, 3 consecutive pages and back, all IDs match QA database order')
        finally:
            browser.close()

    def compare_totals(warehouse=None):
        clause = ' WHERE warehouse=' + literal(warehouse) if warehouse else ''
        amounts = sql(state, 'SELECT goods, COALESCE(SUM(nums),0) FROM room' + clause + ' GROUP BY goods')
        return {key: Decimal(value) for key, value in (line.split('\t') for line in amounts.splitlines())}

    def verify_rows(rows, expected):
        for row in rows:
            warehouses = row['goodsWarehouses']
            grouped = sum(Decimal(str(item['stockNum'] or 0)) for item in warehouses)
            assert Decimal(str(row['totalStock'])) == grouped == expected.get(row['id'], 0)

    totals = compare_totals()
    all_ids = []
    for index in range(1, (len(ordered) + 99) // 100 + 1):
        response = suite.request('GET', f'/batch/list?pageIndex={index}&pageSize=100', service='store')
        assert response['code'] == 10000
        data = response['data']
        assert int(data['total']) == len(ordered)
        verify_rows(data['rows'], totals)
        all_ids.extend(str(row['id']) for row in data['rows'])
    assert all_ids == ordered, 'Full batch list differs from SQL order'
    warehouse = sql(state, 'SELECT r.warehouse FROM room r JOIN goods g ON g.id=r.goods '
                           'WHERE g.batch=1 AND COALESCE(g.type,0)!=1 AND r.nums>0 ORDER BY g.name,g.id LIMIT 1')
    assert warehouse
    query = urlencode(dict(warehouseIds=warehouse, pageIndex=1, pageSize=100))
    filtered = suite.request('GET', '/batch/list?' + query, service='store')
    assert filtered['code'] == 10000 and filtered['data']['rows']
    verify_rows(filtered['data']['rows'], compare_totals(warehouse))
    assert all(w['warehouseId'] == warehouse for r in filtered['data']['rows'] for w in r['goodsWarehouses'])
    print('PASS warehouse and full stock totals match independently aggregated room quantities')
    print('PASS', len(all_ids), 'batch products in pages of 100 match the database without duplicates')


if __name__ == '__main__':
    run()
