"""Close a period through the real QA service, verify posting guards and reopen it."""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from acceptance import read_state, sql, literal
from navigation_browser_acceptance import ROOT, sign_in
from purchase_posting_acceptance import PurchasePostingSuite
from transfer_preview_acceptance import setup, snapshot, api


def run():
    state = read_state()
    assert state['database'].startswith('psi_qa_') and state['c1_port']==18091
    s = PurchasePostingSuite(state)
    day = '2026-11-16'
    original = sql(state,'SELECT id,date FROM period ORDER BY date,id')
    assert not original, 'Requires a QA database without existing period locks'
    payload = setup(s)
    doc, saved = api(s,payload)
    purchase = s.create_document()
    assert s.check([purchase])['code']==10000
    def approve():
        return s.request('PUT','/allot/examineAllots?examine=1',[doc],service='transfer')['code']
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:120]))
        def isolate(route):
            req = route.request
            path = urlsplit(req.url).path
            if not req.url.startswith(ROOT+'/'):
                return route.abort()
            if path.startswith('/api/c1-systemparameters/periods/'):
                suffix = req.url.split('/c1-systemparameters',1)[1]
                if req.method=='DELETE':
                    assert sql(state,'SELECT date FROM period')==day
                if req.method=='POST':
                    assert req.post_data_json=={'data':day}
                if req.method=='GET':
                    assert 'pageIndex=' in suffix and 'pageSize=' in suffix
                result = s.request(req.method,suffix,req.post_data_json if req.post_data else None)
                return route.fulfill(json=result)
            if req.method in ('GET','HEAD') or (path=='/api/login/auth-login' and req.method=='POST'):
                return route.continue_()
            return route.abort()
        page.route('**/*',isolate)
        page.set_default_timeout(15000)
        try:
            page.goto(ROOT+'/login',wait_until='domcontentloaded')
            sign_in(page)
            page.locator('.dashboard-section-heading').first.wait_for()
            page.goto(ROOT+'/account-manage',wait_until='domcontentloaded')
            view=page.locator('.period')
            expect(view).to_contain_text('暂无结账记录')
            field=view.get_by_placeholder('选择结账截止日')
            field.fill(day)
            field.press('Enter')
            view.get_by_text('结账',exact=True).click()
            dialog=page.locator('.el-message-box:visible')
            dialog.get_by_text('取消',exact=True).click()
            assert sql(state,'SELECT COUNT(*) FROM period')=='0'
            view.get_by_text('结账',exact=True).click()
            with page.expect_response('**/periods/save') as response:
                dialog.get_by_text('确认结账',exact=True).click()
            assert response.value.json()['code']==10000
            expect(view.locator('.cutoff')).to_contain_text(day)
            expect(view.locator('.el-table__row')).to_contain_text(day)
            assert sql(state,'SELECT date FROM period')==day
            assert approve()!=10000 and snapshot(s,payload)[1]==saved
            assert s.post([purchase])['code']!=10000 and s.inventory()==0
            print('PASS real close blocks both transfer and purchase without ledger or stock changes')
            view.get_by_text('反结账',exact=True).click()
            expect(dialog).to_contain_text(day)
            dialog.get_by_text('确认反结账',exact=True).click()
            expect(view.locator('.cutoff')).to_contain_text('暂无结账记录')
            assert not errors and sql(state,'SELECT id,date FROM period ORDER BY date,id')==original
            assert approve()==10000 and snapshot(s,payload)[1]==(1,83,57,2)
            assert s.post([purchase])['code']==10000 and s.inventory()>0
            assert s.post([purchase],0)['code']==10000 and s.inventory()==0
            assert s.request('PUT','/allot/examineAllots?examine=0',[doc],service='transfer')['code']==10000
            assert snapshot(s,payload)[1]==saved
            print('PASS real reopen, transfer and purchase post and reverse, original balances restored')
        finally:
            browser.close()
            if sql(state,'SELECT date FROM period')==day:
                s.success('DELETE','/periods/delete')


if __name__=='__main__':
    run()
