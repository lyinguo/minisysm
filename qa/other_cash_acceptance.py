"""Exercise only QA finance. --require-posting also enforces balance and journal effects."""
import argparse
from decimal import Decimal
from uuid import uuid4
from urllib.parse import urlencode, urlsplit

from acceptance import read_state, sql, literal
from purchase_posting_acceptance import PurchasePostingSuite


def exercise(s, key, table):
    s.fixture()
    frame = s.state['frame_id']
    client, person, category = [uuid4().hex for _ in range(3)]
    fixtures = [
        ('customer', 'id,name,py,number,frame,`user`,category,grade',
         [client, 'QA Review Client', 'qa', 'QC' + client[:16], frame, s.actor, 0, 0]),
        ('people', 'id,name,py,number,frame,sex,tel',
         [person, 'QA Review Person', 'qa', 'QP' + person[:16], frame, 0, '19900000000']),
        ('iet', 'id,name,type,sort', [category, 'QA ' + key, int(key == 'expense'), 0])
    ]
    for table_name, keys, values in fixtures:
        sql(s.state, 'INSERT INTO ' + table_name + '(' + keys + ') VALUES(' + ','.join(map(literal, values)) + ')')
    root = '/finance/other-' + key
    number = 'QAJ8' + uuid4().hex[:20]
    timestamp = '2026-11-16 10:30:00' if key == 'income' else '2026-11-16T10:30:00'
    header = dict(frame=frame, time=timestamp, number=number, total=17, actual=17, money=17,
                  account=s.account, people=person, file='[]', data='QA cash', more='{}', user=s.actor)
    line = dict(iet=category, money=17, data='QA cash line')
    if key == 'income':
        payload = dict(header, customer=client, info=[line])
    else:
        payload = dict(otherExpense=dict(header, supplier=s.supplier), otherExpenseInfoList=[dict(line, source='0')])
    before = s.balance('account', s.account)
    result = s.request('POST', root + '/add', payload, service='finance')
    assert result['code'] == 10000, result.get('message')
    identifier = sql(s.state, 'SELECT id FROM ' + table + ' WHERE number=' + literal(number))
    assert identifier and '\n' not in identifier
    assert sql(s.state, 'SELECT COUNT(*) FROM ' + table + '_info WHERE pid=' + literal(identifier)) == '1'

    def verify(flag):
        saved = sql(s.state, 'SELECT CAST(examine AS SIGNED),money FROM ' + table + ' WHERE id=' + literal(identifier))
        state, amount = saved.split()
        assert int(state) == flag and Decimal(amount) == 17, saved
        url = root + '/list?pageIndex=1&pageSize=10&number=' + number
        response = s.request('GET', url + '&startDate=2026-11-16&endDate=2026-11-16', service='finance')
        assert response['code'] == 10000, response.get('message')
        rows = response['data']['rows']
        assert len(rows) == 1 and rows[0]['number'] == number and int(rows[0]['examine']) == flag
        assert Decimal(str(rows[0]['money'])) == 17
        delta = s.balance('account', s.account) - before
        ledger = int(sql(s.state, 'SELECT COUNT(*) FROM account_info WHERE `class`=' + literal(identifier)))
        print(key, 'examine', flag, 'balance change', delta, 'journal entries', ledger)
        return delta, ledger

    if key == 'income':
        mixed = dict(ids=[identifier, uuid4().hex], examine=1)
        result = s.request('POST', root + '/examine', mixed, service='finance')
        assert result['code'] != 10000, 'partial batch must fail'
    assert verify(0) == (0, 0)
    partner = 'customer' if key == 'income' else 'supplier'
    filters = {partner: client if key == 'income' else s.supplier, 'people': person, 'account': s.account}

    def match(params):
        path = root + '/list?' + urlencode(dict(pageIndex=1, pageSize=10, number=number, **params))
        answer = s.request('GET', path, service='finance')
        assert answer['code'] == 10000, answer.get('message')
        page = answer['data']
        if 'rows' not in page:
            assert int(page['total']) == 0
            return []
        return page['rows']

    filtered = match(filters)
    assert len(filtered) == 1 and filtered[0]['number'] == number
    names = {field: filtered[0][field] for field in filters}
    assert all(names.values()) and len(match(names)) == 1
    assert not match({partner: uuid4().hex}) and not match({'endDate': '2026-11-15'})
    if key == 'income':
        duplicate = uuid4().hex
        values = [duplicate, names[partner], 'qa', 'QC' + duplicate[:16], frame, s.actor, 0, 0]
        sql(s.state, 'INSERT INTO customer(id,name,py,number,frame,`user`,category,grade) VALUES('
            + ','.join(map(literal, values)) + ')')
        assert not match({partner: duplicate})
        assert len(match({partner: client})) == 1
    for action in (1, 0):
        if key == 'income':
            result = s.request('POST', root + '/examine', dict(ids=[identifier], examine=action), service='finance')
        else:
            url = root + '/examine?approve=' + ('true' if action else 'false')
            result = s.request('POST', url, [identifier], service='finance')
        assert result['code'] == 10000, result.get('message')
        delta, ledger = verify(action)
        if action:
            posted = delta == (17 if key == 'income' else -17) and ledger == 1
        else:
            assert delta == 0 and ledger == 0
    print(key, 'PASS draft, day filter, approval flags and reversal.', 'PASS' if posted else 'FAILED', 'posting')
    return number, posted


def verify_ui(suite, results):
    from zipfile import ZipFile
    from playwright.sync_api import sync_playwright, expect
    from navigation_browser_acceptance import ROOT, sign_in

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 880})
        page.set_default_timeout(15000)
        errors = []
        page.on('pageerror', lambda err: errors.append(str(err)[:100]))

        def only_read(route):
            request = route.request
            path = urlsplit(request.url).path
            if not request.url.startswith(ROOT + '/'):
                return route.abort()
            if request.method == 'GET' and path.endswith(('/cash-options','/cash-state')):
                return route.fulfill(json=suite.request('GET',request.url[len(ROOT+'/api'):],service='finance'))
            if path in ('/api/finance/other-income/list', '/api/finance/other-expense/list') and request.method == 'GET':
                key = path.split('-')[1].split('/')[0]
                url = request.url[len(ROOT + '/api'):]
                url += ('&' if '?' in url else '?') + 'number=' + results[key][0]
                return route.fulfill(json=suite.request('GET', url, service='finance'))
            if request.method in ('GET', 'HEAD') or (path == '/api/login/auth-login' and request.method == 'POST'):
                return route.continue_()
            if path.startswith('/api/finance/'):
                errors.append('Unexpected write ' + path)
            return route.abort()

        def download(button, expected):
            with page.expect_download() as event:
                button.click()
            file = event.value
            try:
                with ZipFile(file.path()) as book:
                    xml = book.read('xl/worksheets/sheet1.xml').decode()
                    assert expected in xml and '<v>17</v>' in xml, expected
                    if expected == '试算，未入账':
                        summary = book.read('xl/worksheets/sheet2.xml').decode()
                        assert 'QA preview note' in summary and '<v>22.78</v>' in summary
            finally:
                file.delete()

        page.route('**/*', only_read)
        page.goto(ROOT + '/login', wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        for key, (number, _) in results.items():
            url = ROOT + '/other-' + key
            page.goto(url, wait_until='domcontentloaded')
            preview = page.locator('.cash-preview')
            expect(preview).to_contain_text('保存草稿后，审核才入账')
            amounts = preview.get_by_placeholder('填写金额')
            for i, value in enumerate(('17', '5.78')):
                if i:
                    preview.get_by_text('添加一行', exact=True).click()
                preview.locator('.el-table .el-select').nth(i).click()
                page.locator('.el-select-dropdown__item:visible').first.click()
                page.locator('.el-select-dropdown__item:visible').first.wait_for(state='hidden')
                amounts.nth(i).fill(value)
            expect(preview.locator('footer')).to_contain_text('22.78')
            preview.locator('summary').click()
            preview.get_by_placeholder('整张单的备注').fill('QA preview note')
            download(preview.get_by_text('下载试算表', exact=True), '试算，未入账')
            for choice in ('取消', '清空'):
                preview.get_by_text('清空试算', exact=True).click()
                box = page.locator('.el-message-box:visible')
                box.get_by_text(choice, exact=True).click()
                box.wait_for(state='hidden')
                expect(amounts).to_have_count(2 if choice == '取消' else 1)
            expect(amounts.first).to_have_value('')
            page.goto(url + '-report', wait_until='domcontentloaded')
            report = page.locator('.cash-register')
            expect(report).to_contain_text(number, timeout=15000)
            for forbidden in ('编辑', '删除', '审核', '批量审核', '保存'):
                assert report.get_by_role('button', name=forbidden, exact=True).count() == 0
            report.get_by_text('详情', exact=True).first.click()
            detail = page.locator('.document-panel.cash-detail:visible')
            expect(detail.locator('dl.cash-info')).to_contain_text(number)
            expect(report).to_be_hidden()
            expect(page.locator('.sidebar-menu')).to_be_visible()
            detail.get_by_role('button', name='关闭', exact=True).click()
            expect(report).to_be_visible()
            expect(report).to_contain_text(number)
            assert page.url == url + '-report' and len(page.context.pages) == 1
            download(report.get_by_text('导出本页', exact=True), number)
            print(key, 'PASS preview total, reset and cancel, QA register, details and both exports')
        assert not errors, errors
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-posting', action='store_true')
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    state = read_state()
    assert state['database'].startswith('psi_qa_') and state['finance_port'] == 18028
    suite = PurchasePostingSuite(state)
    results = {key: exercise(suite, key, table) for key, table in [('income', 'ice'), ('expense', 'oce')]}
    if args.browser:
        verify_ui(suite, results)
    if args.require_posting and not all(result[1] for result in results.values()):
        raise SystemExit('FAILED: approval must change account balance and create a journal entry')


if __name__ == '__main__':
    main()
