"""Sales lines and actual customer references, dedicated QA DB and HTTP only."""
from uuid import uuid4
from urllib.parse import urlsplit
from sale_draft_acceptance import SaleDraftSuite
from acceptance import read_state, sql, literal
from navigation_browser_acceptance import ROOT, sign_in
from playwright.sync_api import sync_playwright, expect


def fixture(s):
    token = uuid4().hex[:10]
    customer, goods, warehouse = ['QA-' + prefix + token for prefix in ('C','G','W')]
    other, second, foreign = [uuid4().hex for _ in range(3)]
    sql(s.state, 'UPDATE customer SET name='+literal(customer)+',number='+literal(customer)+' WHERE id='+literal(s.customer)+';'
        'UPDATE goods SET name='+literal(goods+'A')+',sell=30 WHERE id='+literal(s.goods)+';'
        'UPDATE warehouse SET name='+literal(warehouse)+' WHERE id='+literal(s.warehouse)+';'
        'INSERT INTO frame(id,pid,name) VALUES('+literal(foreign)+",'0','QA Outside');"+
        'INSERT INTO customer(id,name,py,number,frame,`user`,category,grade) VALUES('+
        ','.join(literal(x) for x in (other,customer,'qa',customer+'F',foreign,s.actor,'0','0'))+');'
        'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES('+
        ','.join(literal(x) for x in (second,goods+'B','qa','QGS'+token,'0','unit',10,25,0,0,'{}'))+');')
    return customer, goods, warehouse, other, second


def api(s):
    customer, goods, warehouse, other, second = fixture(s)
    for kind in ['order','sale']:
        options=s.sale('GET','/sale/order/choices?kind='+kind)
        assert [c['id'] for c in options['customers'] if c['name']==customer]==[s.customer]
    def save(body):
        return s.request('POST','/sale/order/draft',body,'sale')
    body=s.body()
    body.update(examine=0,time='2026-11-15T00:00:00',user='fake')
    body['items'][0]['tax']=13
    body['items'].append(dict(body['items'][0],goods=second,price=10,tax=0))
    for wrong in [other,customer,uuid4().hex]:
        assert save(dict(body,customer=wrong))['code']!=10000
    assert s.request('POST','/sale/form/addSale',dict(s.body(),customer=other),'sale')['code']!=10000
    assert save(dict(body,items=[dict(body['items'][0],warehouse=warehouse)]))['code']!=10000
    def count():
        return sql(s.state,'SELECT COUNT(*) FROM sor WHERE number='+literal(body['number']))
    assert count()=='0'
    trigger='qa_order_'+uuid4().hex[:10]
    sql(s.state,'DELIMITER $$\nCREATE TRIGGER '+trigger+' BEFORE INSERT ON sor_info FOR EACH ROW BEGIN IF NEW.goods='+
        literal(second)+" THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='QA second line'; END IF; END$$\nDELIMITER ;")
    try:
        assert save(body)['code']!=10000 and count()=='0'
    finally:
        sql(s.state,'DROP TRIGGER IF EXISTS '+trigger)
    order=save(body)['data']
    assert count()=='1'
    assert save(body)['code']!=10000
    listed=s.sale('POST','/sale/order/saleOrdersList',dict(pageIndex=1,pageSize=10,customer=customer,number=body['number']))['rows']
    row,=listed
    assert row['id']==order and row['customer']==s.customer and row['customerName']==customer
    assert row['user']==s.actor and row['total']==220 and row['actual']==246
    edit=dict(body,id=order,version=row['version'],items=body['items'][:1])
    assert save(edit)['code']==10000
    assert save(edit)['code']!=10000
    verify='/sale/order/saleOrdersVerify'
    current=s.sale('POST','/sale/order/saleOrdersList',dict(pageIndex=1,pageSize=10,number=body['number']))['rows'][0]
    assert current['version'] and current['version']!=row['version']
    for stale in [{},{order:row['version']}]:
        assert s.request('POST',verify,dict(ids=[order],num=1,versions=stale),'sale')['code']!=10000
    assert sql(s.state,'SELECT examine FROM sor WHERE id='+literal(order))=='0'
    items=s.sale('GET','/sale/order/saleOrderInfo?number='+body['number'])[0]
    assert len(items)==1 and items[0]['goodsName']==goods+'A' and items[0]['warehouseName']==warehouse
    sibling=save(dict(body,number=s.body()['number']))['data']
    pair=sorted([order,sibling])
    versions={key:s.sale('POST','/sale/order/saleOrdersList',dict(pageIndex=1,pageSize=1,id=key))['rows'][0]['version'] for key in pair}
    stale=dict(versions)
    stale[pair[-1]]=uuid4().hex
    assert s.request('POST',verify,dict(ids=pair,num=1,versions=stale),'sale')['code']!=10000
    assert sql(s.state,'SELECT SUM(examine) FROM sor WHERE id IN ('+','.join(map(literal,pair))+')')=='0'
    assert s.sale('POST',verify,dict(ids=pair,num=1,versions=versions))
    assert s.request('POST',verify,dict(ids=pair,num=1,versions=versions),'sale')['code']!=10000
    print('PASS stale edit, stale approval, mixed-version batch rollback and reviewed batch approval')
    assert save(dict(body,id=order,version=current['version']))['code']!=10000
    direct=s.create(s.body())
    assert s.sale('GET','/sale/form/document/'+direct)['header']['customer']==s.customer
    print('PASS scoped customers, names and IDs, rollback on second line, duplicate, edit, approval, direct sale')


def linked_shipments(s):
    from concurrent.futures import ThreadPoolExecutor
    from decimal import Decimal
    s.fixture()
    body=s.body()
    body.update(time='2026-11-15T00:00:00',examine=0)
    body['items'][0].update(tax=13,discount=10,nums=5)
    order=s.sale('POST','/sale/order/draft',body)
    verify='/sale/order/saleOrdersVerify'
    versions={order:s.sale('POST','/sale/order/saleOrdersList',dict(pageIndex=1,pageSize=10,number=body['number']))['rows'][0]['version']}
    s.sale('POST',verify,dict(ids=[order],num=1,versions=versions))
    def remaining():
        return s.sale('GET','/sale/order/approved?id='+order)['items'][0]
    def shipments(available,state,expected):
        progress=s.sale('GET','/sale/order/shipments?id='+order)
        assert progress['state']==state and progress['availableLines']==available
        assert progress['hasShipments']==bool(expected)
        assert {doc['id']:doc['posted'] for doc in progress['documents']}==expected
    shipments(1,0,{})
    line=remaining()
    assert line['available']==line['nums']==5
    def shipment(qty):
        new=s.body()
        new.update(source=order)
        new['items'][0].update(source=line['id'],discount=.9,nums=qty)
        return new
    def add(payload):
        return s.request('POST','/sale/form/addSale',payload,service='sale')
    for changes in [dict(source=uuid4().hex),dict(price=1),dict(discount=1),dict(tax=0),dict(unit='wrong')]:
        invalid=shipment(1)
        invalid['items'][0].update(changes)
        assert add(invalid)['code']!=10000
    assert add(dict(shipment(1),source=''))['code']!=10000
    assert add(dict(shipment(3),items=shipment(3)['items']*2))['code']!=10000
    first=s.create(shipment(2))
    assert remaining()['available']==3 and s.inventory()==10
    shipments(1,0,{first:0})
    assert s.request('POST',verify,dict(ids=[order],num=0,versions=versions),'sale')['code']!=10000
    detail=s.sale('GET','/sale/form/document/'+first)
    assert detail['header']['sourceNumber']==body['number'] and detail['header']['actual']==203.4
    edit=dict(detail['header'],version=detail['version'],items=detail['items'],data='QA keep source')
    if 'timeEpoch' in edit:edit['time']=edit.pop('timeEpoch')
    assert s.request('PUT','/sale/form/updateSale',dict(edit,source='',items=shipment(2)['items']),'sale')['code']!=10000
    s.sale('PUT','/sale/form/updateSale',edit)
    assert remaining()['available']==3
    def post(identifier):
        s.sale('POST','/sale/form/check?check=true',[identifier])
        assert s.post([identifier])['code']==10000
    def check(state,handled,balance):
        rows=s.sale('POST','/sale/order/saleOrdersList',dict(pageIndex=1,pageSize=10,number=body['number']))['rows']
        assert len(rows)==1 and rows[0]['state']==state, rows[0]['state']
        assert Decimal(s.scalar('SELECT handle FROM sor_info WHERE id='+literal(line['id'])))==handled
        assert s.inventory()==10-handled and s.balance('customer',s.customer)==Decimal(balance)
    post(first)
    check(1,2,'203.4')
    assert remaining()['available']==3
    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts=list(pool.map(add,[shipment(3),shipment(3)]))
    second,=[r['data']['id'] for r in attempts if r['code']==10000]
    assert remaining()['available']==0
    shipments(0,1,{first:1,second:0})
    post(second)
    check(2,5,'508.5')
    shipments(0,2,{first:1,second:1})
    assert add(shipment(1))['code']!=10000
    assert s.post([second],False)['code']==10000
    check(1,2,'203.4')
    assert remaining()['available']==0
    for identifier,left in [(second,3),(first,5)]:
        if identifier==first:
            assert s.post([first],False)['code']==10000
            check(0,0,'0')
        s.sale('POST','/sale/form/check?check=false',[identifier])
        s.sale('DELETE','/sale/form/deleteSales',[identifier])
        assert remaining()['available']==left
    shipments(1,0,{})
    s.sale('POST',verify,dict(ids=[order],num=0,versions=versions))
    assert s.request('GET','/sale/order/shipments?id='+order,service='sale')['code']!=10000
    print('PASS 5 units, 10% discount, 13% tax, 2+3 shipments, concurrent drafts, stock/AR, reversal, release')


def ui_posting(page,s,order,number,sale,second):
    from decimal import Decimal
    original=s.goods
    for s.goods in [original,second]:
        entry,_=s.create_inbound(4)
        s.audit(entry,1)
    s.goods=original
    bill=sql(s.state,'SELECT number FROM sell WHERE id='+literal(sale))
    page.wait_for_url('**/sales-order-report?**')
    assert sale in page.url
    dialog=page.locator('.sb-detail-dialog:visible')
    expect(dialog).to_contain_text('来源订单 '+number)
    expect(dialog.get_by_role('button',name='审核',exact=True)).to_be_disabled()
    def action(label,endpoint):
        dialog.get_by_role('button',name=label,exact=True).first.click()
        confirm=page.locator('.el-message-box:visible')
        expect(confirm).to_contain_text('确认销售单操作')
        with page.expect_response('**/sale/form/document/'+sale):
            with page.expect_response('**/sale/form/'+endpoint+'?*') as r:
                confirm.locator('button.el-button--primary').click()
            assert r.value.json()['code']==10000,r.value.json().get('message')
        expect(confirm).to_have_count(0)
    def check(state,stock,receivable):
        assert sql(s.state,'SELECT CAST(state AS SIGNED) FROM sor WHERE id='+literal(order))==str(state)
        assert Decimal(sql(s.state,'SELECT SUM(handle) FROM sor_info WHERE pid='+literal(order)))==state
        for product in [original,second]:
            assert Decimal(sql(s.state,'SELECT SUM(nums) FROM room WHERE warehouse='+literal(s.warehouse)+' AND goods='+literal(product)))==stock
        assert Decimal(sql(s.state,'SELECT COALESCE(balance,0) FROM customer WHERE id='+literal(s.customer)))==receivable
    def reopen_from_order(label):
        dialog.get_by_role('button',name='返回销售订单').click()
        panel=page.locator('.sales-entry .fulfillment')
        expect(panel).to_contain_text(bill)
        expect(panel.get_by_role('button',name='开销售单',exact=True)).to_have_count(0)
        panel.get_by_role('button',name=label).click()
        expect(dialog).to_contain_text('来源订单 '+number)
        assert sale in page.url
    reopen_from_order('去核对销售单')
    sale_note=dialog.get_by_placeholder('请输入备注信息')
    sale_note.fill('QA dispatch change')
    expect(dialog.get_by_role('button',name='核对',exact=True)).to_be_disabled()
    with page.expect_response('**/sale/form/document/'+sale):
        with page.expect_response('**/sale/form/updateSale*') as update:
            dialog.get_by_role('button',name='保存修改').first.click()
        assert update.value.json()['code']==10000
    expect(sale_note).to_have_value('QA dispatch change')
    assert sql(s.state,'SELECT data FROM sell WHERE id='+literal(sale))=='QA dispatch change'
    action('核对','check')
    check(0,4,0)
    reopen_from_order('去审核出库')
    expect(dialog.get_by_role('button',name='反核对',exact=True)).to_be_visible()
    action('审核','examine')
    check(2,3,55)
    expect(dialog.get_by_role('button',name='反审核',exact=True)).to_be_visible()
    dialog.get_by_role('button',name='返回销售订单').click()
    entry=page.locator('.sales-entry')
    expect(entry).to_contain_text('已全部出库')
    expect(entry).to_contain_text(bill)
    expect(entry.get_by_role('button',name='开销售单')).to_have_count(0)
    entry.get_by_role('button',name='查看出库单').click()
    expect(dialog).to_contain_text('来源订单 '+number)
    action('反审核','examine')
    check(0,4,0)
    dialog.get_by_role('button',name='返回销售订单').click()
    expect(entry).to_contain_text(bill)
    expect(entry.locator('.shipment .el-tag')).to_have_text('已核对')
    entry.get_by_role('button',name='去审核出库').click()
    expect(dialog).to_contain_text('来源订单 '+number)
    action('反核对','check')
    check(0,4,0)
    dialog.get_by_role('button',name='返回销售订单').click()
    expect(entry.locator('.shipment .el-tag')).to_have_text('草稿')
    expect(entry.get_by_role('button',name='去核对销售单')).to_be_visible()
    expect(entry.get_by_role('button',name='反审核后修改')).to_have_count(0)
    expect(entry.get_by_role('button',name='开销售单')).to_have_count(0)
    print('PASS browser check, audit and reverse restore both product stocks, source quantities, order state and receivable')


def ui(page,s):
    customer, goods, warehouse, other, second = fixture(s)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)[:100]))
    def isolated(route):
        req=route.request
        path=urlsplit(req.url).path
        if not req.url.startswith(ROOT+'/'):
            return route.abort()
        if path.startswith('/api/j3-purchase/'):
            return route.fulfill(json=s.request(req.method,req.url[len(ROOT+'/api/j3-purchase'):],
                                                req.post_data_json if req.post_data else None,'purchase'))
        if path.startswith(('/api/sale/','/api/goods/','/api/basic_information/')):
            service='sale' if path.startswith('/api/sale/') else 'basic'
            answer=s.request(req.method,req.url[len(ROOT+'/api'):],req.post_data_json if req.post_data else None,service)
            if answer['code']!=10000:
                print('Rejected',path,answer.get('message'))
            return route.fulfill(json=answer)
        if req.method not in ('GET','HEAD') and path!='/api/login/auth-login':
            return route.abort()
        route.continue_()
    page.set_default_timeout(14000)
    page.route('**/*',isolated)
    page.goto(ROOT+'/login',wait_until='domcontentloaded')
    sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()
    page.goto(ROOT+'/sales-booking',wait_until='domcontentloaded')
    try:
        picker=page.locator('.customer-select input').first
        picker.click()
        dlg=page.locator('.customer-search-container:visible')
        dlg.get_by_placeholder('请输入客户名称').fill(customer)
        expect(dlg.locator('.el-table__row')).to_have_count(1)
        dlg.get_by_text('选用',exact=True).click()
        expect(picker).to_have_value(customer)
        page.get_by_text('添加商品',exact=True).first.click()
        query=page.get_by_placeholder('名称 / 编号 / 条码')
        query.fill(goods)
        query.press('Enter')
        for suffix in 'AB':
            page.locator('.el-table__row:visible').filter(has_text=goods+suffix).first.locator('.el-checkbox').first.click()
        page.get_by_text('确认选择（2）').click()
        entry=page.locator('.sales-entry')
        expect(entry.locator('.sale-line')).to_have_count(2)
        expect(entry.get_by_role('button',name='保存订单')).to_be_disabled()
        entry.locator('input[aria-label="统一出库仓库"]').fill(warehouse)
        page.locator('.el-select-dropdown__item:visible').filter(has_text=warehouse).first.click()
        for suffix in 'AB':
            expect(entry.locator('.sale-line').filter(has_text=goods+suffix)).to_contain_text(warehouse)
        for width in [1280,390,1600]:
            page.set_viewport_size(dict(width=width,height=920))
            page.wait_for_timeout(200)
            assert entry.evaluate('el=>el.scrollWidth<=el.clientWidth+1'),width
        with page.expect_response('**/sale/order/draft*') as result:
            entry.get_by_role('button',name='保存订单').click()
        data=result.value.json()
        assert data['code']==10000, data.get('message')
        order=data['data']['id']
        assert data['data']['version']
        number=sql(s.state,'SELECT number FROM sor WHERE customer='+literal(s.customer)+' AND id='+literal(order))
        assert number
        assert sql(s.state,'SELECT COUNT(*) FROM sor_info WHERE pid='+literal(order)+' AND warehouse='+literal(s.warehouse))=='2'
        assert float(sql(s.state,'SELECT actual FROM sor WHERE id='+literal(order)))==55
        editor_note=page.get_by_placeholder('请输入备注信息')
        qty_input=entry.locator('.sale-line').filter(has_text=goods+'A').locator('input[aria-label="数量"]')
        qty_input.fill('2')
        qty_input.press('Tab')
        expect(entry.locator('.next')).to_contain_text('85.0000')
        entry.get_by_role('button',name='销售订单列表').click()
        page.locator('.el-message-box:visible').get_by_role('button',name='继续编辑').click()
        expect(qty_input).to_have_value('2.0000')
        editor_note.fill('unsaved change')
        expect(entry.get_by_role('button',name='审核订单')).to_have_count(0)
        expect(entry.get_by_role('button',name='保存修改')).to_be_enabled()
        assert sql(s.state,'SELECT examine FROM sor WHERE id='+literal(order))=='0'
        with page.expect_response('**/sale/order/draft*') as update:
            entry.get_by_role('button',name='保存修改').click()
        assert update.value.json()['data']['id']==order
        page.reload(wait_until='domcontentloaded')
        expect(editor_note).to_have_value('unsaved change')
        expect(qty_input).to_have_value('2.0000')
        assert float(sql(s.state,'SELECT actual FROM sor WHERE id='+literal(order)))==85
        qty_input.fill('1')
        qty_input.press('Tab')
        with page.expect_response('**/sale/order/draft*') as restored:
            entry.get_by_role('button',name='保存修改').click()
        assert restored.value.json()['data']['id']==order
        assert float(sql(s.state,'SELECT actual FROM sor WHERE id='+literal(order)))==55
        entry.get_by_role('button',name='审核订单').click()
        expect(entry.get_by_role('button',name='开销售单')).to_be_enabled()
        expect(qty_input).not_to_be_editable()
        entry.get_by_role('button',name='反审核后修改').click()
        page.locator('.el-message-box:visible').get_by_role('button',name='反审核并修改').click()
        expect(entry.get_by_role('button',name='审核订单')).to_be_enabled()
        assert sql(s.state,'SELECT examine FROM sor WHERE id='+literal(order))=='0'
        expect(qty_input).to_be_editable()
        print('PASS unified warehouse, qty 1-2-1, total 55-85-55, cancel leaving, refresh, approve and unlock')
        entry.get_by_role('button',name='销售订单列表').click()
        query=page.locator('.quick-field input[placeholder="请输入单据编号"]').first
        query.fill(number)
        query.press('Enter')
        row=page.locator('.el-table__row:visible').filter(has_text=number).first
        expect(row).to_contain_text(customer)
        row.get_by_text('编辑 / 审核',exact=True).click()
        dialog=page.locator('.el-dialog:visible').last
        for suffix in 'AB':
            expect(dialog).to_contain_text(goods+suffix)
        expect(dialog).to_contain_text(warehouse)
        qty=dialog.locator('.el-table__row:visible').filter(has_text=goods+'A').first.locator('.editable-cell').nth(1)
        qty.fill('3')
        qty.press('Tab')
        expect(dialog.get_by_role('button',name='审核订单')).to_be_disabled()
        assert sql(s.state,'SELECT examine FROM sor WHERE id='+literal(order))=='0'
        dialog.get_by_role('button',name='关闭',exact=True).last.click()
        page.locator('.el-message-box:visible').get_by_role('button',name='继续编辑').click()
        expect(qty).to_have_text('3')
        qty.fill('1')
        qty.press('Tab')
        from datetime import date,timedelta
        arrival=(date.today()+timedelta(days=7)).isoformat()
        date_input=dialog.get_by_placeholder('请选择到货日期')
        date_input.fill(arrival)
        date_input.press('Enter')
        note='QA reviewed '+number
        dialog.get_by_placeholder('请输入备注信息').fill(note)
        with page.expect_response('**/sale/order/saleOrdersList'):
            with page.expect_response('**/sale/order/draft*') as updated:
                dialog.get_by_role('button',name='保存修改',exact=True).click()
            assert updated.value.json()['code']==10000, updated.value.json().get('message')
        expect(dialog.get_by_role('button',name='审核订单')).to_be_enabled()
        dialog.get_by_role('button',name='关闭',exact=True).last.click()
        expect(dialog).to_have_count(0)
        assert sql(s.state,'SELECT arrival FROM sor WHERE id='+literal(order))==arrival
        assert sql(s.state,'SELECT data FROM sor WHERE id='+literal(order))==note
        row.get_by_text('编辑 / 审核',exact=True).click()
        expect(dialog.get_by_placeholder('请输入备注信息')).to_have_value(note)
        expect(dialog.get_by_placeholder('请选择到货日期')).to_have_value(arrival)
        print('PASS browser refuses unsaved approval and persists changed delivery date and remarks')
        print('PASS browser customer and two goods, warehouse, sale price and persisted list/detail')
        dialog.get_by_role('button',name='审核订单').click()
        dialog.get_by_role('button',name='开销售单',exact=True).click()
        page.wait_for_url('**/sales-order')
        expect(page.locator('.customer-select input:visible').first).to_have_value(customer)
        for suffix in 'AB':
            expect(page.locator('.el-table__row:visible').filter(has_text=goods+suffix).first).to_contain_text(warehouse)
        with page.expect_response('**/sale/form/addSale') as saved:
            page.get_by_role('button', name='保存草稿并去核对', exact=True).first.click()
        reply=saved.value.json()
        assert reply['code']==10000,reply.get('message')
        sale=reply['data']['id']
        assert sql(s.state,'SELECT customer FROM sell WHERE id='+literal(sale))==s.customer
        assert sql(s.state,'SELECT COUNT(*) FROM sell_info WHERE pid='+literal(sale))=='2'
        assert sql(s.state,'SELECT source FROM sell WHERE id='+literal(sale))==order
        assert sql(s.state,'SELECT COUNT(*) FROM sell_info si JOIN sor_info oi ON oi.id=si.source AND oi.goods=si.goods '
                   'WHERE oi.pid='+literal(order)+' AND si.pid='+literal(sale))=='2'
        print('PASS downstream draft preserves both order and line identities')
        ui_posting(page,s,order,number,sale,second)
        entry.get_by_role('button',name='转采购订单').click()
        page.wait_for_url('**/purchase-booking')
        purchase=page.locator('.purchase-entry')
        expect(purchase.locator('.line')).to_have_count(2)
        expect(purchase.get_by_text('＋ 选择或关联供货商')).to_have_count(2)
        expect(purchase).not_to_contain_text(customer)
        assert not errors,errors
        print('PASS approved sales order carries customer and goods into sales, only goods into purchase')
    except Exception:
        print(page.locator('.el-message:visible,.el-alert:visible,.next:visible,.fulfillment:visible').all_inner_texts()[:5])
        print(urlsplit(page.url).path,errors,page.locator('button:visible').all_inner_texts()[:14])
        raise


if __name__=='__main__':
    import sys
    suite=SaleDraftSuite(read_state())
    if '--shipments' in sys.argv:
        from sale_posting_acceptance import SalePostingSuite
        linked_shipments(SalePostingSuite(read_state()))
    elif '--browser' in sys.argv:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            try:
                ui(browser.new_page(viewport=dict(width=1600,height=920)),suite)
            finally:
                browser.close()
    else:
        api(suite)
