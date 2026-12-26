"""Download the real sales order template, then send workbooks to QA purchase/sale ports only."""
from io import BytesIO
import json
import re
from urllib.parse import urlsplit
from urllib.request import Request
from uuid import uuid4

from openpyxl import load_workbook
from playwright.sync_api import sync_playwright
from acceptance import literal, read_state, sql
from navigation_browser_acceptance import ROOT, sign_in
from sale_draft_acceptance import SaleDraftSuite
from sale_relations_acceptance import fixture


def run():
    state = read_state()
    assert re.fullmatch('psi_qa_[a-f0-9]{12}', state['database'])
    assert state['sale_port'] == 18022 and state['purchase_port'] == 18023
    suite = SaleDraftSuite(state)
    customer, goods, warehouse, other, second = fixture(suite)
    endpoint = '/sale/order/saleOrderImport'
    number = 'QAI' + uuid4().hex[:18]

    def isolated(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        if path == '/api' + endpoint and req.method == 'POST':
            request = Request('http://127.0.0.1:18022' + endpoint, data=req.post_data_buffer,
                headers={'Authorization': 'Bearer ' + suite.token, 'Content-Type': req.headers['content-type']})
            with suite.opener.open(request, timeout=25) as response:
                return route.fulfill(json=json.load(response))
        if path == '/api/j3-purchase/purchase-order/supply/frames':
            return route.fulfill(json=suite.request('GET', '/purchase-order/supply/frames', service='purchase'))
        if path.startswith('/api/sale/'):
            return route.fulfill(json=suite.request(req.method, req.url[len(ROOT+'/api'):],
                req.post_data_json if req.post_data else None, 'sale'))
        if req.method not in ('GET','HEAD') and path != '/api/login/auth-login':
            return route.abort()
        return route.continue_()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.set_default_timeout(20000)
        page.route('**/*', isolated)
        page.goto(ROOT + '/login', wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        page.goto(ROOT + '/sales-booking-report', wait_until='domcontentloaded')
        batch = page.get_by_role('button', name='导入订单', exact=True)
        batch.click()
        assert page.locator('.batch-content').get_by_role('tab', name='导出数据').count() == 0
        with page.expect_download() as dl:
            page.locator('.download-btn:visible').first.click()
        template = dl.value.path().read_bytes()
        wb = load_workbook(BytesIO(template))
        ws = wb.active
        assert ws.max_column == 22 and ws.max_row == 2
        print('PASS real template with two header rows')

        def upload(accepted):
            data = BytesIO()
            wb.save(data)
            page.locator('.batch-content input[type=file]').first.set_input_files({
                'name': 'orders.xlsx', 'mimeType': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                'buffer': data.getvalue()})
            with page.expect_response('**/api'+endpoint) as resp:
                page.locator('.el-message-box:visible').get_by_role('button', name='确认导入').click()
            result = resp.value.json()
            assert (result['code'] == 10000 and result.get('data') is True) == accepted, result.get('message')
            page.wait_for_timeout(500)

        ws.append([customer,'2026-11-15',number,999,999,None,'2026-11-16',None,None,
                   goods+'A',None,'unit',warehouse,10,2,0,None,None,10])
        ws.append([None]*9 + [goods+'B',None,'unit',None,20,1])
        upload(True)
        check = ' FROM sor WHERE number=' + literal(number)
        actual = sql(state, 'SELECT id' + check)
        assert actual and sql(state, 'SELECT frame' + check) == state['frame_id']
        assert sql(state, 'SELECT customer' + check) == suite.customer
        assert sql(state, 'SELECT COUNT(*)' + check + ' AND examine=0 AND total=40 AND actual=42') == '1'
        assert sql(state, 'SELECT COUNT(*) FROM sor_info WHERE pid='+literal(actual)) == '2'
        assert sql(state, 'SELECT COUNT(*) FROM sor_info WHERE pid='+literal(actual)+' AND warehouse='+literal(suite.warehouse)) == '1'
        print('PASS actual upload, organization, customer, two lines, optional warehouse and recomputed totals')
        batch.click()
        upload(False)
        assert sql(state, 'SELECT COUNT(*)' + check) == '1'
        ws['C3'] = number + 'A'
        ws.append([customer+'F','2026-11-16',number+'B'] + [None]*6 + [goods+'B',None,'unit',None,20,1])
        upload(False)
        assert sql(state, 'SELECT COUNT(*) FROM sor WHERE number IN ('+literal(number+'A')+','+literal(number+'B')+')') == '0'
        print('PASS duplicate blocked and foreign customer rolls back entire workbook')
        browser.close()


if __name__ == '__main__':
    run()
