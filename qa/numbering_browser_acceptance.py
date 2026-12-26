"""Document numbers. Browser reads, writes only via explicit isolated service fixtures."""
import re
import uuid
from urllib.parse import urlsplit, urlencode

from playwright.sync_api import expect, sync_playwright

from acceptance import integrity, literal, read_state, sql
from navigation_browser_acceptance import ROOT, sign_in
from purchase_revision_acceptance import PurchaseRevisionSuite
from sale_draft_acceptance import SaleDraftSuite

PREFIX = '/api/c1-systemparameters/number-type/'
TABLES = {
    'CGDD': 'bor', 'CGD': 'buy', 'CGTHD': 'bre', 'XSDD': 'sor', 'XSD': 'sell', 'XSTHD': 'sre',
    'DBD': 'swap', 'QTRKD': 'entry', 'QTCKD': 'extry', 'KCPD': 'psi_inventory_count',
    'SKD': 'imy', 'FKD': 'omy', 'ZZD': 'allot', 'HXD': 'bill', 'QTSRD': 'ice', 'QTZCD': 'oce'
}


def lookup(suite, key, text='', page=1):
    params = urlencode(dict(NumberType=key, pageIndex=page, pageSize=10, keyword=text))
    return suite.success('GET', '/number-type/documents?' + params)


def verify_service(suite):
    state = suite.state
    for key, table in TABLES.items():
        response = lookup(suite, key)
        total = int(sql(state, f"SELECT COUNT(*) FROM `{table}` WHERE number<>''"))
        assert response['total'] == total, (key, response['total'], total)
        assert len(response['rows'] or []) == min(total, 10)
        assert all(row['numberType'] == key and row['receipt'] for row in response['rows'] or [])
    for method, path in [('POST', 'get-number'), ('DELETE', 'remove-number')]:
        try:
            result = suite.request(method, '/number-type/' + path, {'NumberType': 'CGDD'})
        except AssertionError as exc:
            assert str(exc).startswith(('HTTP 404 ', 'HTTP 405 ')), exc
        else:
            assert result['code'] != 10000, path
    invalid = suite.request('GET', '/number-type/documents?NumberType=UNKNOWN&pageIndex=1&pageSize=10')
    assert invalid['code'] != 10000
    print('PASS persisted totals and page bounds for 16 types, no manual issue or deletion API')


def check_persistence(suite, number, sale_number):
    state = suite.state
    body = suite.body()
    body['purchaseNoteBuyDTO']['number'] = number
    body['purchaseNoteInfoDTOS'][0].update(tax=13, discount=0, batch='', mfd=None, serial='[]')
    identifier = suite.create(body)
    assert lookup(suite, 'CGD', number.lower())['total'] == 1
    assert lookup(suite, 'CGD', number[:-3])['rows'][0]['receipt'] == number
    revision = suite.revision(identifier)
    original = suite.document(identifier)
    rejected = suite.revise(dict(revision, number=number.lower()))
    assert rejected['code'] != 10000
    assert suite.document(identifier) == original, 'rejected rename changed document'
    assert suite.revise(revision)['code'] == 10000
    edited = suite.document(identifier)
    assert edited['header']['number'] == number and float(edited['header']['actual']) == 339
    assert suite.request('POST', '/purchase-note/add', body, 'purchase')['code'] != 10000
    assert lookup(suite, 'CGD', number)['total'] == 1
    sales = SaleDraftSuite(state)
    sale = sales.body()
    sale['number'] = sale_number
    sale_id = sales.create(sale)
    assert lookup(suite, 'XSD', sale_number)['total'] == 1
    assert sql(state, 'SELECT number FROM sell WHERE id=' + literal(sale_id)) == sale_number
    print('PASS actual purchase/sale creates, duplicate rejected, rollback on rename, line edit without renumbering')


def exercise(page, suite, archive):
    errors = []
    writes = []

    def intercept(route):
        req = route.request
        url = urlsplit(req.url)
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        if url.path.startswith(PREFIX):
            if req.method != 'GET':
                writes.append(req.method)
                return route.abort()
            path = '/number-type/' + url.path[len(PREFIX):] + '?' + url.query
            return route.fulfill(json=suite.request('GET', path))
        if req.method == 'POST' and url.path == '/api/j3-purchase/purchase-order/supply/eligible':
            result = suite.request('POST', '/purchase-order/supply/eligible',
                                   req.post_data_json if req.post_data else None, 'purchase')
            return route.fulfill(json=result)
        if req.method in ('GET', 'HEAD') or (req.method == 'POST' and url.path == '/api/login/auth-login'):
            return route.continue_()
        writes.append(url.path)
        return route.abort()

    page.route('**/*', intercept)
    page.on('pageerror', lambda error: errors.append(str(error)[:140]))
    page.set_default_timeout(18000)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()

    numbers = {}
    for path, key in [('purchase-booking','CGDD'), ('purchase-order','CGD'), ('sales-booking','XSDD'),
                      ('sales-order','XSD'), ('other-inbound','QTRKD'), ('other-outbound','QTCKD'),
                      ('transfer-order','DBD'), ('inventory-check','KCPD'), ('receipt-order','SKD'),
                      ('payment-order','FKD'), ('writeoff-order','HXD'), ('transfer-account','ZZD'),
                      ('other-income','QTSRD'), ('other-expense','QTZCD')]:
        page.goto(ROOT + '/' + path, wait_until='domcontentloaded')
        if key in ('SKD','FKD'):
            page.get_by_role('button', name='新建收款草稿' if key == 'SKD' else '新建付款草稿').click()
        field = page.locator('input[readonly][title^="' + key + '"]:visible').first
        if key == 'HXD':
            panel = page.locator('.settlement-paths')
            expect(panel).to_be_visible()
            expect(panel.get_by_role('button')).to_have_count(3)
            expect(field).to_have_count(0)
            for idx, link in enumerate(('/receipt-order', '/payment-order', '/writeoff-order-report')):
                panel.get_by_role('button').nth(idx).click()
                page.wait_for_url('**' + link, timeout=8000)
                page.goto(ROOT + '/writeoff-order', wait_until='domcontentloaded')
                expect(panel).to_be_visible()
            continue
        expect(field).to_have_value(re.compile('^' + key + r'[0-9]{17}[A-Z0-9]{7}$'))
        numbers[key] = field.input_value()
        assert len(numbers[key]) <= (28 if key == 'CGDD' else 32)
        if field.is_enabled():
            field.click()
            field.press('Backspace')
            assert field.input_value() == numbers[key]
        print('PASS locked new number', path)
    check_persistence(suite, numbers['CGD'], numbers['XSD'])
    page.goto(ROOT + '/doc-numbering', wait_until='domcontentloaded')
    page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {
        value: {writeText: async text => {window.copiedNumber = text}}
    }) && true""")
    panel = page.locator('.number-center')
    rows = panel.locator('.el-table__body tr.el-table__row')
    expect(panel.get_by_role('button', name=re.compile('生成编号|删除|修改'))).to_have_count(0)
    expect(rows.first).to_be_visible()
    panel.locator('.el-select').first.click()
    page.locator('.el-select-dropdown__item:visible').get_by_text('采购单', exact=True).click()
    search = panel.get_by_placeholder('输入完整编号或部分字符')
    search.fill(numbers['CGD'].lower())
    search.press('Enter')
    expect(rows).to_have_count(1)
    expect(rows.first.locator('.code')).to_have_text(numbers['CGD'])
    rows.first.get_by_text('复制', exact=True).click()
    assert page.evaluate('window.copiedNumber') == numbers['CGD']
    search.fill('QA-does-not-exist')
    panel.get_by_text('清空搜索', exact=True).click()
    expect(rows.first).to_be_visible()
    panel.get_by_text('历史领号', exact=True).click()
    search.fill(archive)
    expect(rows).to_have_count(10)
    panel.locator('.el-pager li').get_by_text('2', exact=True).click()
    expect(rows).to_have_count(1)
    expect(rows.first.locator('.code')).to_have_text(archive + '1')
    panel.get_by_text('已保存单据', exact=True).click()
    expect(rows.first).to_be_visible()
    for width in (1024, 1440):
        page.set_viewport_size(dict(width=width, height=820))
        assert panel.evaluate('el=>el.scrollWidth <= el.clientWidth + 1')
    assert not writes, writes
    assert not errors, errors
    print('PASS real business lookup, copy, reset, archive separation, paging and read-only browser')


def main():
    state = read_state()
    assert state['c1_port'] == 18091 and state['oauth_port'] == 18002
    integrity.install_document_numbers(state['container'], state['database'])
    suite = PurchaseRevisionSuite(state)
    verify_service(suite)
    serial = str(1000000 + int(uuid.uuid4().hex[:7], 16) % 8000000)
    archive = 'CGD20241011' + serial
    identifiers = ','.join(serial + str(n) for n in range(1, 12))
    where = "number_type='CGD' AND create_time='20241011' AND number IN (" + identifiers + ")"
    assert sql(state, 'SELECT COUNT(*) FROM number WHERE ' + where) == '0'
    values = ','.join("('CGD'," + serial + str(n) + ",'20241011')" for n in range(1, 12))
    sql(state, 'INSERT INTO number(number_type,number,create_time) VALUES ' + values)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                exercise(browser.new_page(viewport={'width': 1280, 'height': 860}), suite, archive)
            finally:
                browser.close()
        assert sql(state, 'SELECT COUNT(*) FROM number WHERE ' + where) == '11'
    finally:
        sql(state, 'DELETE FROM number WHERE ' + where)


if __name__ == '__main__':
    main()
