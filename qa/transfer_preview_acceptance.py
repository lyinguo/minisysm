"""Check transfer preview and isolation. --ledger verifies the separate posting contract."""
import argparse
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import uuid4

from acceptance import read_state, literal, sql
from purchase_posting_acceptance import PurchasePostingSuite


def setup(s):
    state = s.state
    s.fixture()
    account = uuid4().hex
    person = uuid4().hex
    values = [account, 'QA Transfer Destination', 'QA' + account[:16], state['frame_id'], '2026-11-15', 40, 40]
    sql(state, 'INSERT INTO account(id,name,number,frame,time,initial,balance) VALUES('
        + ','.join(map(literal, values)) + ')')
    values = [person, 'QA Transfer Person', 'qa', 'QP' + person[:16], state['frame_id'], 0, '19900000000']
    sql(state, 'INSERT INTO people(id,name,py,number,frame,sex,tel) VALUES(' + ','.join(map(literal, values)) + ')')
    return dict(frame=state['frame_id'], user=s.actor, time='2026-11-16', number='QATT' + uuid4().hex[:20],
                total=17, people=person, file='[]', data='QA transfer', examine=0,
                allotInfoList=[dict(account=s.account, tat=account, money=17, settle='', data='QA transfer')])


def snapshot(s, payload):
    line = payload['allotInfoList'][0]
    source = s.balance('account', line['account'])
    target = s.balance('account', line['tat'])
    row = sql(s.state, 'SELECT id,CAST(examine AS SIGNED) FROM allot WHERE number=' + literal(payload['number']))
    if not row:
        return '', (-1, source, target, 0)
    identifier, flag = row.split()
    count = sql(s.state, "SELECT COUNT(*) FROM account_info WHERE type='allot' AND `class`=" + literal(identifier))
    return identifier, (int(flag), source, target, int(count))


def api(s, payload):
    line = payload['allotInfoList'][0]
    legacy = dict(payload, frame='', user='', allotInfoList=[dict(outAccount=line['account'],
                  inAccount=line['tat'], money=17, settle='', data='QA transfer')])
    try:
        result = s.request('POST', '/allot/addAllot', legacy, service='transfer')
        assert result['code'] != 10000
    except AssertionError as error:
        if 'HTTP 400' not in str(error):
            raise
    assert snapshot(s, payload)[1] == (-1, 100, 40, 0)
    response = s.request('POST', '/allot/addAllot', payload, service='transfer')
    assert response['code'] == 10000
    identifier, saved = snapshot(s, payload)
    assert identifier
    print('QA saved (state, from, to, journal entries)', saved)
    return identifier, saved


def ledger(s, payload, identifier, saved):
    expected = [(0, 100, 40, 0), (1, 83, 57, 2), (1, 83, 57, 2)]
    observed = [saved]
    for target in (1, 1, 0):
        path = '/allot/examineAllots?examine=' + str(target)
        answer = s.request('PUT', path, [identifier], service='transfer')
        result = snapshot(s, payload)[1]
        observed.append(result)
        print('QA review', target, 'code', answer['code'], 'observed', result)
    assert observed[:3] == expected and observed[3] == (0, 100, 40, 0), 'FAILED transfer posting / idempotency / reversal'


def browser_check(s, payload):
    from playwright.sync_api import sync_playwright, expect
    from navigation_browser_acceptance import ROOT, sign_in

    before = snapshot(s, payload)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 860})
        errors = []
        page.on('pageerror', lambda err: errors.append(err.name))
        page.set_default_timeout(16000)

        def read_only(route):
            req = route.request
            path = urlsplit(req.url).path
            if not req.url.startswith(ROOT + '/'):
                return route.abort()
            if req.method == 'GET' and path.startswith('/api/allot/'):
                return route.fulfill(json=s.request('GET', req.url[len(ROOT + '/api'):], service='transfer'))
            if req.method in ('GET', 'HEAD') or (path == '/api/login/auth-login' and req.method == 'POST'):
                return route.continue_()
            if path.startswith('/api/allot/'):
                errors.append('unexpected transfer write')
            return route.abort()

        page.route('**/*', read_only)
        page.goto(ROOT + '/login', wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        with page.expect_response('**/api/allot/cash-options*') as pending:
            page.goto(ROOT + '/transfer-account', wait_until='domcontentloaded')
        accounts = pending.value.json()['data']['accounts']
        source = next(i for i, row in enumerate(accounts) if Decimal(str(row.get('balance') or 0)) > 1)
        target = next(i for i, row in enumerate(accounts) if row['id'] != accounts[source]['id'])
        preview = page.locator('.transfer-preview')
        expect(preview).to_contain_text('保存不扣款')
        for i, index in enumerate([source, target]):
            preview.locator('.cash-account').nth(i).click()
            items = page.locator('.el-select-dropdown__item:visible')
            preview.locator('.cash-account input').nth(i).fill(accounts[index]['number'])
            items.filter(has_text=accounts[index]['number']).first.click()
            items.first.wait_for(state='hidden')
        amount = preview.get_by_placeholder('填写金额')
        amount.fill('-1')
        expect(preview).to_contain_text('请填写大于零')
        amount.fill('1')
        expect(preview).to_contain_text('账户余额未变')
        expect(preview.locator('strong')).to_have_count(2)
        preview.get_by_text('清空试算', exact=True).click()
        expect(amount).to_have_value('')
        page.goto(ROOT + '/transfer-account-report', wait_until='domcontentloaded')
        register = page.locator('.transfer-register')
        register.locator('.quick-lookup input').fill(payload['number'])
        register.locator('.quick-lookup input').press('Enter')
        row = register.locator('.el-table__row').filter(has_text=payload['number'])
        row.get_by_text('查看明细', exact=True).click()
        detail = page.locator('.document-panel.transfer-detail:visible')
        expect(detail).to_be_visible()
        expect(register).to_be_hidden()
        expect(page.locator('.sidebar-menu')).to_be_visible()
        cells = detail.locator('.transfer-lines .el-table__row td')
        expect(cells.nth(0)).to_contain_text('QA Purchase Posting Account')
        expect(cells.nth(1)).to_contain_text('QA Transfer Destination')
        expect(cells.nth(2)).to_contain_text('17')
        expect(page.locator('.cash-review:visible')).to_contain_text('待审核')
        for label in ('保存', '审核', '反审核', '删除'):
            assert page.get_by_role('button', name=label, exact=True).count() == 0
        detail.get_by_role('button', name='返回转账单列表', exact=True).click()
        expect(register).to_be_visible()
        expect(register.locator('.quick-lookup input')).to_have_value(payload['number'])
        expect(row).to_be_visible()
        assert page.url.endswith('/transfer-account-report') and len(page.context.pages) == 1
        assert not errors, errors
        browser.close()
    assert snapshot(s, payload) == before
    print('PASS trial, invalid amount, clear, lookup, source and destination, no transfer write from browser')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    state = read_state()
    assert state['database'].startswith('psi_qa_') and state['transfer_port'] == 18030
    suite = PurchasePostingSuite(state)
    document = setup(suite)
    identifier, saved = api(suite, document)
    if args.ledger:
        ledger(suite, document, identifier, saved)
    else:
        browser_check(suite, document)
