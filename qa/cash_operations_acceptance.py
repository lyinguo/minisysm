"""Actual transfer and other-cash posting, stale reviews and journal integrity. Dedicated QA only."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from io import BytesIO
from urllib.request import Request
import json
from openpyxl import Workbook
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from acceptance import read_state, sql, literal
from navigation_browser_acceptance import ROOT, sign_in
from purchase_posting_acceptance import PurchasePostingSuite
from transfer_preview_acceptance import setup, snapshot, api


def transfer_edges(s):
    payload = setup(s)
    item = payload['allotInfoList'][0]

    def review(doc, target=1):
        return s.request('PUT', '/allot/examineAllots?examine='+str(target), [doc], service='transfer')

    def reject(body):
        result = s.request('POST', '/allot/addAllot', body, service='transfer')
        assert result['code'] != 10000

    reject(dict(payload, total=18))
    reject(dict(payload, allotInfoList=[dict(item, tat=item['account'])]))
    reject(dict(payload, allotInfoList=[dict(item, tat=uuid4().hex)]))
    assert snapshot(s,payload)[1] == (-1,100,40,0)
    doc, saved = api(s,payload)
    reject(payload)
    assert saved == (0,100,40,0)
    first = s.request('GET','/allot/cash-state?id='+doc,service='transfer')['data']
    assert not first.get('reason') and first['revision']
    mixed=s.request('PUT','/allot/examineAllots?examine=1',[doc,uuid4().hex],service='transfer')
    assert mixed['code']!=10000 and snapshot(s,payload)[1]==saved
    barrier = Barrier(2)

    def compete(_):
        barrier.wait(timeout=10)
        return review(doc)['code']

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(compete,[1,2])) == [10000,10000]
    assert snapshot(s,payload)[1] == (1,83,57,2)
    stale=s.request('POST','/allot/cash-review?id='+doc+'&approve=false&revision='+first['revision'],{},'transfer')
    assert stale['code']!=10000 and snapshot(s,payload)[1]==(1,83,57,2)
    assert s.request('DELETE','/allot/deleteAllots',[doc],service='transfer')['code']!=10000
    # Only this test's own line is altered. A changed posting must never be auto-reversed.
    key=sql(s.state,"SELECT id FROM account_info WHERE type='allot' AND direction=1 AND `class`="+literal(doc))
    assert key and '\n' not in key
    sql(s.state,'UPDATE account_info SET money=16 WHERE id='+literal(key))
    try:
        assert review(doc,0)['code']!=10000 and snapshot(s,payload)[1]==(1,83,57,2)
    finally:
        sql(s.state,'UPDATE account_info SET money=17 WHERE id='+literal(key))
    assert review(doc,0)['code']==10000 and snapshot(s,payload)[1]==saved
    assert review(doc,0)['code']==10000 and snapshot(s,payload)[1]==saved
    assert s.request('DELETE','/allot/deleteAllots',[doc],service='transfer')['code']==10000
    assert snapshot(s,payload)[1] == (-1,100,40,0)
    bad = dict(payload,number='QAL'+uuid4().hex[:18],total=110,allotInfoList=[dict(item,money=110)])
    doc,saved=api(s,bad)
    assert review(doc)['code']!=10000 and snapshot(s,bad)[1]==saved
    # Legacy state flag without corresponding evidence is read-only even to the tester.
    sql(s.state,"UPDATE allot SET more='{}' WHERE id="+literal(doc))
    assert review(doc)['code']!=10000 and snapshot(s,bad)[1]==saved
    assert s.request('DELETE','/allot/deleteAllots',[doc],service='transfer')['code']!=10000
    print('PASS amount, invalid accounts, duplicate draft, mixed batch rollback, concurrent approval, stale page, changed ledger, deletion, insufficient funds and legacy protection')


def spreadsheet(s):
    payload = setup(s)
    item = payload['allotInfoList'][0]
    numbers = [sql(s.state,'SELECT number FROM account WHERE id='+literal(item[key])) for key in ('account','tat')]

    def upload(*codes):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(['transfer'])
        sheet.append(['time','number','total','person','note','from','to','money','ref','remark'])
        for code in codes:
            sheet.append(['2026-11-16',code,17,None,'QA import',*numbers,17,'ref','qa'])
        contents = BytesIO()
        workbook.save(contents)
        boundary = uuid4().hex
        data = ('--'+boundary+'\r\nContent-Disposition: form-data; name="file"; filename="test.xlsx"\r\n'
                'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n').encode()
        data += contents.getvalue() + ('\r\n--'+boundary+'--\r\n').encode()
        req = Request('http://127.0.0.1:18030/allot/import', data=data, headers={
            'Content-Type':'multipart/form-data; boundary='+boundary,'Authorization':'Bearer '+s.token})
        with s.opener.open(req, timeout=20) as response:
            return json.load(response)

    code = payload['number']
    response = upload(code)
    assert response['code']==10000, str(response)[:180]
    doc, saved = snapshot(s,payload)
    assert saved == (0,100,40,0)
    alternative = 'QAIT'+uuid4().hex[:16]
    assert upload(alternative,code)['code']!=10000
    assert snapshot(s,dict(payload,number=alternative))[1] == (-1,100,40,0)
    assert snapshot(s,payload)[1]==saved
    for target,expected in [(1,(1,83,57,2)),(0,saved)]:
        result = s.request('PUT','/allot/examineAllots?examine='+str(target),[doc],service='transfer')
        assert result['code']==10000 and snapshot(s,payload)[1]==expected
    print('PASS real xlsx draft, duplicate rollback, post and reverse')


def browser(s):
    payload=setup(s)
    source=payload['allotInfoList'][0]['account']
    dest=payload['allotInfoList'][0]['tat']
    for flag in (0,1):
        key=uuid4().hex
        sql(s.state,"INSERT INTO iet(id,name,type,sort) VALUES("+','.join(map(literal,[key,'QA-Cash-'+key[:10],flag,0]))+');')
    with sync_playwright() as pw:
        app=pw.chromium.launch(headless=True)
        page=app.new_page(viewport=dict(width=1440,height=930))
        page.set_default_timeout(18000)
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)[:160]))

        def route_qa(route):
            req=route.request
            path=urlsplit(req.url).path
            if not req.url.startswith(ROOT+'/'):
                return route.abort()
            if path.startswith(('/api/allot/','/api/finance/other-income/','/api/finance/other-expense/')):
                service='transfer' if path.startswith('/api/allot/') else 'finance'
                result=s.request(req.method,req.url[len(ROOT+'/api'):],
                                 req.post_data_json if req.post_data else None,service)
                if result['code']!=10000:
                    errors.append((path,result.get('message','')))
                return route.fulfill(json=result)
            if req.method in ('GET','HEAD') or (path=='/api/login/auth-login' and req.method=='POST'):
                return route.continue_()
            return route.abort()

        page.route('**/*',route_qa)
        page.goto(ROOT+'/login',wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        for url,table,after,reverse in [('transfer-account','allot',83,57),('other-income','ice',117,40),('other-expense','oce',83,40)]:
            transfer=table=='allot'
            with page.expect_response('**/cash-options*') as opts:
                page.goto(ROOT+'/'+url,wait_until='domcontentloaded')
            options=opts.value.json()['data']
            entry=page.locator('.transfer-preview' if transfer else '.cash-preview')
            selects=entry.locator('.cash-account:visible')
            for i,key in enumerate([source,dest] if transfer else [source]):
                number=next(a['number'] for a in options['accounts'] if a['id']==key)
                selects.nth(i).click()
                selects.nth(i).locator('input').fill(number)
                choice=page.locator('.el-select-dropdown__item:visible').filter(has_text=number)
                choice.first.click()
                choice.first.wait_for(state='hidden')
            if not transfer:
                entry.locator('.el-table .el-select').first.click()
                page.locator('.el-select-dropdown__item:visible').first.click()
            entry.get_by_placeholder('填写金额').fill('17')
            with page.expect_response('**/addAllot' if transfer else '**/add') as result:
                entry.get_by_text('保存草稿',exact=True).click()
            data=result.value.json()
            assert data['code']==10000,(errors,data.get('message'))
            doc=data['data']
            panel=page.locator('.cash-review:visible')

            def verify(approved):
                flag=int(sql(s.state,'SELECT CAST(examine AS SIGNED) FROM '+table+' WHERE id='+literal(doc)))
                count=int(sql(s.state,'SELECT COUNT(*) FROM account_info WHERE `class`='+literal(doc)))
                assert (flag,count)==(int(approved),(2 if transfer else 1) if approved else 0)
                assert s.balance('account',source)==(after if approved else 100)
                assert s.balance('account',dest)==(reverse if approved else 40)

            expect(panel).to_contain_text('待审核')
            verify(False)
            panel.get_by_text('审核入账',exact=True).click()
            page.locator('.el-message-box:visible').get_by_text('取消',exact=True).click()
            verify(False)
            panel.get_by_text('审核入账',exact=True).click()
            page.locator('.el-message-box:visible').get_by_text('确认审核入账',exact=True).click()
            expect(panel).to_contain_text('已入账')
            verify(True)
            number=sql(s.state,'SELECT number FROM '+table+' WHERE id='+literal(doc))
            page.goto(ROOT+'/'+url+'-report',wait_until='domcontentloaded')
            register=page.locator('.transfer-register' if transfer else '.cash-register')
            if transfer:
                search=register.locator('.quick-lookup input')
                search.fill(number)
                search.press('Enter')
            row=register.locator('.el-table__row').filter(has_text=number)
            row.get_by_text('查看明细' if transfer else '详情',exact=True).click()
            detail = page.locator('.document-panel.transfer-detail:visible' if transfer else '.document-panel.cash-detail:visible')
            expect(detail.locator('.cash-review')).to_contain_text(number)
            expect(register).to_be_hidden()
            expect(page.locator('.sidebar-menu')).to_be_visible()
            assert page.url.endswith('/'+url+'-report') and len(page.context.pages)==1
            panel.get_by_text('反审核',exact=True).click()
            with page.expect_response('**/cash-review*') as reversal:
                page.locator('.el-message-box:visible').get_by_text('确认反审核',exact=True).click()
            assert reversal.value.json()['code']==10000
            verify(False)
            expect(panel).to_have_count(0)
            expect(register).to_be_visible()
            row.get_by_text('查看明细' if transfer else '详情',exact=True).click()
            panel.get_by_text('删除草稿',exact=True).click()
            with page.expect_response('**/cash-discard*') as deleted:
                page.locator('.el-message-box:visible').get_by_text('确认删除',exact=True).click()
            assert deleted.value.json()['code']==10000
            expect(register).to_be_visible()
            expect(row).to_have_count(0)
            assert sql(s.state,'SELECT COUNT(*) FROM '+table+' WHERE id='+literal(doc))=='0'
            assert s.balance('account',source)==100 and s.balance('account',dest)==40
            assert not errors,errors
            print('PASS browser draft, cancel, post, locate same record, reverse and delete:',table)
        app.close()


if __name__=='__main__':
    state=read_state()
    assert state['database'].startswith('psi_qa_') and state['transfer_port']==18030 and state['finance_port']==18028
    suite=PurchasePostingSuite(state)
    transfer_edges(suite)
    spreadsheet(suite)
    browser(suite)
