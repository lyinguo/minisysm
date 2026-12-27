"""Verify search and responsive lists. All exported trade records come from isolated QA ports."""
import io
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright

from acceptance import Suite, read_state
from navigation_browser_acceptance import ROOT, sign_in

REGISTERS = [
    ('purchase-booking-report', '采购订单'),
    ('purchase-order-report', '采购单'),
    ('sales-booking-report', '销售订单'),
    ('sales-order-report', '销售单'),
]


def check_export(page, rows, booking):
    numbers = [rows.nth(i).locator('.register-number').inner_text() for i in range(3)]
    assert len(set(numbers)) == 3
    for i in (0, 1):
        rows.nth(i).locator('.el-checkbox').first.click()
    page.get_by_role('button', name='导入 / 导出', exact=True).click()
    page.get_by_role('tab', name='导出数据').click()
    buttons = ['导出简单报表']
    if booking:
        buttons.append('导出详细报表')
    else:
        expect(page.get_by_role('button', name='导出详细报表')).to_have_count(0)
    for label in buttons:
        with page.expect_download() as download:
            page.get_by_role('button', name=label, exact=True).click()
        assert download.value.suggested_filename.endswith('.xlsx')
        data = Path(download.value.path()).read_bytes()
        book = load_workbook(io.BytesIO(data), data_only=False)
        values = {str(value) for sheet in book for row in sheet.values for value in row}
        book.close()
        assert set(numbers[:2]) <= values and numbers[2] not in values, 'Unexpected set of documents in export'
        print('Verified 2 selected, excluded unselected document in', label)
    page.keyboard.press('Escape')
    expect(page.locator('.batch-content:visible')).to_have_count(0)


def check_document(page, grid, rows, path, number):
    address = page.url
    rows.first.locator('.op-row button').first.click()
    panel = page.locator('.document-panel:visible')
    expect(panel).to_be_visible(timeout=15000)
    expect(grid).to_be_hidden()
    expect(page.locator('.sidebar-menu')).to_be_visible()
    if path == 'purchase-booking-report':
        expect(panel.locator('.order-summary .number-input')).to_have_text(number)
    else:
        expect(panel.get_by_placeholder('自动生成', exact=True).first).to_have_value(number)
    assert page.url == address and len(page.context.pages) == 1
    panel.locator('.detail-heading').get_by_role('button').click()
    expect(panel).to_be_hidden()
    expect(grid).to_be_visible()
    expect(rows).to_have_count(1)
    expect(rows.first.locator('.register-number')).to_have_text(number)


def run():
    state = read_state()
    assert re.fullmatch('psi_qa_[a-f0-9]{12}', state['database'])
    assert state['purchase_port'] == 18023 and state['sale_port'] == 18022
    suite = Suite(state)
    errors = []
    fail_once = set()
    def isolated(route):
        q = route.request
        u = urlsplit(q.url)
        if not q.url.startswith(ROOT + '/'):
            return route.abort()
        if u.path.startswith('/api/j3-purchase/') or u.path.startswith('/api/sale/'):
            buy = u.path.startswith('/api/j3-purchase/')
            endpoint = u.path[len('/api/j3-purchase') if buy else len('/api'):]
            if endpoint in fail_once:
                fail_once.remove(endpoint)
                return route.fulfill(json={'code': 9995, 'message': '本次测试查询失败，请重新加载'})
            if q.method != 'GET' and not (q.method == 'POST' and endpoint in (
                    '/sale/order/saleOrdersList', '/purchase-order/export/detail')):
                errors.append('Blocked ' + endpoint)
                return route.abort()
            port = 18023 if buy else 18022
            url = 'http://127.0.0.1:' + str(port) + endpoint + ('?' + u.query if u.query else '')
            request = Request(url, method=q.method, data=q.post_data_buffer, headers={
                'Authorization': 'Bearer ' + suite.token,
                'Content-Type': q.headers.get('content-type', 'application/json')
            })
            with suite.opener.open(request, timeout=30) as res:
                return route.fulfill(body=res.read(), content_type=res.headers['Content-Type'])
        if q.method not in ('GET', 'HEAD') and u.path != '/api/login/auth-login':
            errors.append('Blocked ' + u.path)
            return route.abort()
        return route.continue_()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1366, 'height': 768})
        page.set_default_timeout(18000)
        page.route('**/*', isolated)
        page.on('pageerror', lambda e: errors.append(e.name))
        page.goto(ROOT + '/login', wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        for path, label in REGISTERS:
            page.goto(ROOT + '/' + path, wait_until='domcontentloaded')
            grid = page.locator('.trade-register:visible')
            rows = grid.locator('tr.el-table__row')
            rows.nth(2).locator('.register-number').wait_for()
            number = rows.first.locator('.register-number').inner_text()
            if 'booking' in path:
                fail_once.add('/purchase-order/list' if path.startswith('purchase') else '/sale/order/saleOrdersList')
                grid.get_by_role('button', name='刷新', exact=True).click()
                retry = grid.get_by_role('button', name='重新加载', exact=True)
                expect(retry).to_be_visible()
                expect(rows).to_have_count(0)
                expect(page.locator('.el-message--success').filter(has_text='已刷新')).to_have_count(0)
                retry.click()
                rows.nth(2).locator('.register-number').wait_for()
                expect(retry).to_have_count(0)
                assert not fail_once
                print(path, 'verified simulated list failure, stale data removal and retry')
            if path.startswith('purchase'):
                check_export(page, rows, 'booking' in path)
            elif 'booking' in path:
                grid.get_by_role('button', name='导入订单').click()
                expect(page.get_by_role('tab', name='导出数据')).to_have_count(0)
                page.keyboard.press('Escape')
            for repeat in (False, True):
                box = page.locator('.navigation-search input').first
                box.click()
                box.fill(label + ' ' + number)
                lookup = page.locator('.number-lookup:visible')
                expect(lookup).to_have_count(1)
                if repeat:
                    box.press('Enter')
                else:
                    lookup.click()
                expect(rows).to_have_count(1, timeout=15000)
                expect(rows.first.locator('.register-number')).to_have_text(number)
                assert urlsplit(page.url).path == '/' + path
                expect(grid.locator('.status-right')).to_contain_text('本页')
                if not repeat:
                    grid.get_by_role('button', name='重置', exact=True).first.click()
                    rows.nth(2).locator('.register-number').wait_for()
            check_document(page, grid, rows, path, number)
            for width in (390, 320):
                page.set_viewport_size({'width': width, 'height': 844})
                expect(rows.first.locator('.document-brief')).to_contain_text(number)
                expect(rows.first.locator('.op-row button').first).to_be_in_viewport()
                page.wait_for_function("""() => {
                    const row = document.querySelector('.trade-register tr.el-table__row')
                    if (!row) return false
                    const brief = row.querySelector('.compact-document')
                    const action = row.querySelector('.op-row')
                    return brief && action && Math.abs(brief.getBoundingClientRect().right -
                        action.closest('td').getBoundingClientRect().left) < 4
                }""")
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
            if 'order-report' in path:
                grid.get_by_role('button', name='更多筛选', exact=True).click()
                expect(grid.get_by_placeholder('开始日期')).to_be_visible()
                grid.get_by_role('button', name='收起筛选', exact=True).click()
            page.set_viewport_size({'width': 1366, 'height': 768})
            print(path, 'verified search, reset, keyboard repeat, inline detail, preserved result and mobile')
        assert not errors, errors
        browser.close()


if __name__ == '__main__':
    run()
