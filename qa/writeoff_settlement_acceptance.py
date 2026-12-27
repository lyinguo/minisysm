"""Use the settlement entry point for actual allocations, reversals and independent SQL checks."""
from decimal import Decimal
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from acceptance import literal, read_state, sql
from navigation_browser_acceptance import ROOT, sign_in
from receipt_settlement_acceptance import ReceiptSettlementSuite


def run():
    state=read_state()
    assert state['database'].startswith('psi_qa_') and state['payment_port']==18024 and state['fund_port']==18026
    s=ReceiptSettlementSuite(state)
    f=s.prepare_trade()
    current=s.request('GET','/payment-order/settlement-document/'+f['payment'],service='payment')['data']
    undo=dict(id=f['payment'],status=0,version=current['version'])
    assert s.request('POST','/payment-order/settle',undo,service='payment')['code']==10000

    def check(paid,received):
        for table,k,balance in [('account','account',2125-954*paid+151*received),
                                ('customer','customer',151*(1-received)),('supplier','supplier',954*(1-paid))]:
            assert Decimal(sql(state,'SELECT balance FROM '+table+' WHERE id='+literal(f[k])))==balance
        for table,k,approved in [('imy','receipt',received),('omy','payment',paid)]:
            key=literal(f[k])
            assert int(sql(state,'SELECT CAST(examine AS SIGNED) FROM '+table+' WHERE id='+key))==int(approved)
            assert int(sql(state,'SELECT COUNT(*) FROM account_info WHERE `class`='+key))==int(approved)
            assert int(sql(state,'SELECT COUNT(*) FROM '+table+'_bill WHERE pid='+key))==int(approved)*(2 if k=='receipt' else 3)
            sources = [('sell',239),('sre',88)] if k=='receipt' else [('buy',1130),('bre',176)]
            for source,amount in sources:
                where = ' WHERE type='+literal(table)+' AND source='+key
                actual = sql(state,'SELECT COALESCE(SUM(money),0) FROM '+source+'_bill'+where)
                assert Decimal(actual)==amount*approved, (source,amount,approved,actual)
        assert s.inventory()==6
    check(False,False)
    with sync_playwright() as pw:
        app=pw.chromium.launch(headless=True)
        page=app.new_page(viewport={'width':1520,'height':1040})
        page.set_default_timeout(16000)
        errors=[]
        page.on('pageerror',lambda error:errors.append(error.name))
        def isolate(route):
            req=route.request
            path=urlsplit(req.url).path
            if not req.url.startswith(ROOT+'/'):
                return route.abort()
            if path.startswith(('/api/fund/receipt/','/api/payment-order/')):
                service='fund' if path.startswith('/api/fund/') else 'payment'
                assert req.method=='GET' or (req.method=='POST' and path.endswith('/settle'))
                if req.method=='POST':
                    assert req.post_data_json['id']==f['receipt' if service=='fund' else 'payment']
                r=s.request(req.method,req.url[len(ROOT+'/api'):],req.post_data_json if req.post_data else None,service)
                if r['code']!=10000: errors.append((path,r['code']))
                return route.fulfill(json=r)
            if req.method in ('GET','HEAD') or (path=='/api/login/auth-login' and req.method=='POST'):
                return route.continue_()
            errors.append(path)
            return route.abort()
        page.route('**/*',isolate)
        page.goto(ROOT+'/login',wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        for k,table,title,approve,paid,received in [
            ('payment','omy','付款',True,True,False),('receipt','imy','收款',True,True,True),
            ('receipt','imy','收款',False,True,False),('payment','omy','付款',False,False,False)]:
            page.goto(ROOT+'/writeoff-order',wait_until='domcontentloaded')
            with page.expect_response('**/documents*'):
                page.locator('.settlement-paths').get_by_text('去'+title+'单',exact=True).click()
            workspace=page.locator('.'+k+'-workspace:visible')
            number=sql(state,'SELECT number FROM '+table+' WHERE id='+literal(f[k]))
            workspace.get_by_placeholder(title+'单编号').fill(number)
            with page.expect_response('**/documents*'):
                workspace.get_by_text('查询',exact=True).click()
            row=workspace.locator('.el-table__row').filter(has_text=number)
            expect(row).to_have_count(1)
            row.get_by_text('查看 / 处理',exact=True).click()
            editor=workspace.locator('.document-panel.settlement-editor:visible')
            expect(editor).to_be_visible()
            expect(workspace.locator('.settlement-list')).to_be_hidden()
            expect(page.locator('.sidebar-menu')).to_be_visible()
            expect(editor.get_by_label(title+'单编号',exact=True)).to_have_value(number)
            if approve:
                with page.expect_response('**/settlement-preview*') as preview:
                    editor.get_by_text('核对结算方案',exact=True).click()
                plan=preview.value.json()['data']
                assert Decimal(str(plan['cash']))==(954 if k=='payment' else 151)
                assert len(plan['allocations'])==(3 if k=='payment' else 2)
                action='确认'+title+'并核销'
            else:
                action='反审核并撤销本次'+title
            editor.get_by_text(action,exact=True).click()
            dialog=page.locator('.el-message-box:visible')
            with page.expect_response('**/settle') as saved:
                dialog.locator('button.el-button--primary').click()
            assert saved.value.json()['code']==10000,errors
            check(paid,received)
            next_action='反审核并撤销本次'+title if approve else '核对结算方案'
            expect(editor.get_by_text(next_action,exact=True)).to_be_enabled()
            editor.get_by_role('button',name='关闭',exact=True).click()
            expect(workspace.locator('.settlement-list')).to_be_visible()
            expect(workspace.get_by_placeholder(title+'单编号')).to_have_value(number)
            expect(row).to_be_visible()
            assert len(page.context.pages)==1 and not errors,errors
            print('PASS settlement via UI',k,approve,'cash',2125-954*paid+151*received,flush=True)
        app.close()


if __name__=='__main__':
    run()
