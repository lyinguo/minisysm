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
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(save,[body,dict(body,number=body['number'].lower())]))
    order,=[r['data'] for r in results if r.get('code')==10000]
    assert count()=='1'
    assert save(body)['code']!=10000
    listed=s.sale('POST','/sale/order/saleOrdersList',dict(pageIndex=1,pageSize=10,customer=customer,number=body['number']))['rows']
    row,=listed
    assert row['id']==order and row['customer']==s.customer and row['customerName']==customer
    assert row['user']==s.actor and row['total']==220 and row['actual']==246
    # The lower-case concurrent request may have won. Continue with the exact
    # stored number; the database forbids even case-only edits of a document ID.
    assert row['number'] in (body['number'],body['number'].lower())
    body['number']=row['number']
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


def allocation_order(s,qty,warehouse=''):
    b=s.body()
    b.update(time='2026-11-15T00:00:00',examine=0)
    b['items'][0].update(warehouse=warehouse,nums=qty,discount=0,tax=0)
    saved=s.sale('POST','/sale/order/draft?withVersion=true',b)
    order=saved['id']
    s.sale('POST','/sale/order/saleOrdersVerify',dict(ids=[order],num=1,versions={order:saved['version']}))
    return order


def two_bins(s):
    a,b=s.warehouse,uuid4().hex
    sql(s.state,'INSERT INTO warehouse(id,name,number,frame) VALUES('+','.join(literal(x) for x in
        [b,'QA-Second-'+b[:8],'W'+b[:10],s.state['frame_id']])+');')
    for s.warehouse,qty in [(a,6),(b,3)]:
        inbound,_=s.create_inbound(qty)
        s.audit(inbound,1)
    s.warehouse=a
    return a,b


def stock_scope(s):
    from resource_fixture import qa_database_permission_switches
    s.fixture(0)
    foreign,blank,other=[uuid4().hex for _ in range(3)]
    sql(s.state,"INSERT INTO frame(id,pid,name) VALUES("+literal(foreign)+",'0','QA Other');")
    def bin_row(warehouse,name,frame,qty):
        sql(s.state,'INSERT INTO warehouse(id,name,number,frame) VALUES('+
            ','.join(literal(v) for v in (warehouse,name,'QW'+warehouse[:10],frame))+');'
            'INSERT INTO room(id,warehouse,goods,attr,nums) VALUES('+
            ','.join(literal(v) for v in (uuid4().hex,warehouse.upper(),s.goods.upper(),'',qty))+');')
    def check(expected):
        p,=s.sale('POST','/sale/order/stock-plan',[dict(goods=s.goods,unit='unit',nums=1)])
        assert p['available']==0 and not p['picks'] and p['shortage']==1 and p['shortageReason']==expected,p
    check('NO_STOCK')
    bin_row(other,'QA Other',foreign,5)
    check('OTHER_ORG')
    bin_row(blank,' ',s.state['frame_id'],3)
    check('MISSING_WAREHOUSE')
    assert all(w['id'] not in (blank,other) for w in s.sale('GET','/sale/order/choices?kind=order')['warehouses'])
    # Change only this run's newly created test user's role, never an existing account.
    role=s.success('POST','/role/add-role',dict(name='QA Sales Stock '+uuid4().hex[:7],data='',root='[]',auth='{}'))
    keyword=s.scalar('SELECT keyword FROM role WHERE id='+literal(role))
    path='/sale/order/saleOrdersAdd'
    with qa_database_permission_switches(s.state,[path],[keyword]) as switch:
        switch(path,True)
        sql(s.state,'UPDATE `user` SET role='+literal(role)+' WHERE id='+literal(s.actor))
        try:
            check('NO_STOCK')
        finally:
            sql(s.state,"UPDATE `user` SET role='0' WHERE id="+literal(s.actor))
    sql(s.state,"UPDATE warehouse SET name='QA Available' WHERE id="+literal(blank))
    p,=s.sale('POST','/sale/order/stock-plan',[dict(goods=s.goods,unit='unit',nums=1)])
    assert p['available']==3 and p['picks'][0]['warehouse']==blank
    print('PASS organization boundaries, missing warehouse, role-limited diagnostics and case-insensitive inventory references')


def allocation(s):
    from decimal import Decimal
    s.fixture(0)
    a,b=two_bins(s)
    def preview(*rows):
        return s.sale('POST','/sale/order/stock-plan',
            [dict(goods=s.goods,unit='unit',attr='',warehouse=w,nums=q) for q,w in rows])
    def bins(p,key='picks'):
        return [(x['warehouse'],x['nums']) for x in p[key]]
    p,=preview((5,''))
    assert bins(p)==[(a,5)] and p['available']==9
    p,q=preview((7,''),(2,a))
    assert bins(p)==[(a,4),(b,3)] and bins(q)==[(a,2)]
    p,=preview((10,a))
    assert bins(p)==[(a,6)] and bins(p,'moves')==[(b,3)] and p['shortage']==1
    assert s.request('POST','/sale/order/stock-plan',[dict(goods=s.goods,unit='unit',warehouse=uuid4().hex,nums=1)],'sale')['code']!=10000
    order=allocation_order(s,10)
    def remaining():
        return s.sale('GET','/sale/order/approved?id='+order)['items'][0]
    line=remaining()
    assert line.get('warehouse','')=='' and bins(line['plan'])==[(a,6),(b,3)] and line['plan']['shortage']==1
    def shipment(picks):
        body=s.body()
        body.update(source=order,items=[dict(body['items'][0],source=line['id'],warehouse=w,nums=q,discount=1,tax=0) for w,q in picks])
        return body
    def stocks():
        return [Decimal(s.scalar('SELECT nums FROM room WHERE goods='+literal(s.goods)+' AND warehouse='+literal(w))) for w in (a,b)]
    def reject(picks):
        r=shipment(picks)
        assert s.request('POST','/sale/form/addSale',r,'sale')['code']!=10000
        assert s.scalar('SELECT COUNT(*) FROM sell WHERE number='+literal(r['number']))=='0'
    reject([(a,6),(b,4)])
    reject([(a,4),(a,3)])
    assert stocks()==[6,3]
    pending=s.create(dict(s.body(),items=[dict(s.body()['items'][0],warehouse=b,nums=2,discount=1)]))
    reject([(a,6),(b,3)])
    assert bins(remaining()['plan'])==[(a,6),(b,1)]
    s.sale('DELETE','/sale/form/deleteSales',[pending])
    doc=s.create(shipment([(a,6),(b,3)]))
    assert remaining()['available']==1 and remaining()['plan']['shortage']==1
    assert preview((1,''))[0]['shortage']==1 and stocks()==[6,3]
    s.sale('POST','/sale/form/check?check=true',[doc])
    assert s.post([doc])['code']==10000
    assert stocks()==[0,0] and s.balance('customer',s.customer)==900
    assert s.scalar('SELECT SUM(handle)=9 FROM sor_info WHERE pid='+literal(order))=='1'
    assert s.post([doc],False)['code']==10000
    assert stocks()==[6,3] and s.balance('customer',s.customer)==0
    s.sale('POST','/sale/form/check?check=false',[doc])
    s.sale('DELETE','/sale/form/deleteSales',[doc])
    assert remaining()['available']==10 and bins(remaining()['plan'])==[(a,6),(b,3)]
    print('PASS real 6+3 of 10, fixed warehouse transfer gap, duplicate SKU, drafts, stale stock, split shipment and reversal')


def workspace(page):
    menu=page.locator('.sidebar-menu')
    expect(menu).to_be_visible()
    tabs=page.locator('.el-tabs__item[id^="tab-/"]').evaluate_all('nodes => nodes.map(n => n.id)')
    assert 'tab-'+urlsplit(page.url).path in tabs, tabs
    return page.url,tabs,menu.element_handle()


def inside_workspace(page,origin,selector):
    url,tabs,menu=origin
    panel=page.locator('.routerPage '+selector+':visible')
    expect(panel).to_be_visible()
    expect(page.locator('.el-dialog.is-fullscreen:visible')).to_have_count(0)
    assert page.url==url,(page.url,url)
    assert menu.evaluate('el => el.isConnected && el.offsetWidth > 0 && el.offsetHeight > 0')
    assert page.locator('.el-tabs__item[id^="tab-/"]').evaluate_all('nodes => nodes.map(n => n.id)')==tabs
    assert panel.evaluate('el => !el.closest(".el-overlay") && el.getBoundingClientRect().left >= document.querySelector(".sidebar-menu").getBoundingClientRect().right - 1')
    return panel


def ui_posting(page,s,order,number,sale,second,origin):
    from decimal import Decimal
    original=s.goods
    bill=sql(s.state,'SELECT number FROM sell WHERE id='+literal(sale))
    sale_selector='.sales-order-detail[data-sale-id="'+sale+'"]'
    order_selector='.sales-book-detail[data-order-id="'+order+'"]'
    dialog=inside_workspace(page,origin,sale_selector)
    expect(dialog).to_contain_text('来源订单 '+number)
    expect(dialog.get_by_role('button',name='审核',exact=True)).to_have_count(0)
    expect(dialog.get_by_role('button',name='核对',exact=True)).to_be_enabled()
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
        panel=inside_workspace(page,origin,order_selector).locator('.fulfillment')
        expect(panel).to_contain_text(bill)
        expect(panel.get_by_role('button',name='开销售单',exact=True)).to_have_count(0)
        panel.get_by_role('button',name=label).click()
        expect(dialog).to_contain_text('来源订单 '+number)
        inside_workspace(page,origin,sale_selector)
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
    def reject_once(label,endpoint):
        pattern='**/sale/form/'+endpoint+'?*'
        page.route(pattern,lambda route:route.fulfill(status=429,headers={'Retry-After':'2'},
                   json={'message':'Test rate limit'}),times=1)
        button=dialog.get_by_role('button',name=label,exact=True).first
        button.click()
        with page.expect_response(pattern) as rejected:
            page.locator('.el-message-box:visible button.el-button--primary').click()
        assert rejected.value.status==429
        notice=dialog.locator('.review-throttle')
        expect(notice).to_contain_text(label+'请求未受理')
        expect(button).to_be_disabled()
        expect(button).to_be_enabled()
        expect(notice).to_contain_text('再次点击')
        expected='0' if endpoint=='check' else '1'
        assert sql(s.state,'SELECT CAST(`check` AS SIGNED) FROM sell WHERE id='+literal(sale))==expected
        check(0,4,0)
    reject_once('核对','check')
    action('核对','check')
    check(0,4,0)
    reopen_from_order('去审核出库')
    expect(dialog.get_by_role('button',name='反核对',exact=True)).to_be_visible()
    reject_once('审核','examine')
    action('审核','examine')
    expect(dialog.locator('.review-throttle')).to_have_count(0)
    print('PASS 429 at check and posting, manual continuation on original shipment')
    check(2,3,55)
    dialog.get_by_role('button',name='去收款',exact=True).click()
    receipt=inside_workspace(page,origin,'.receipt-editor')
    expect(receipt).to_contain_text('来源销售单 '+bill)
    expect(receipt).to_contain_text('实际收款合计：0.0000')
    expect(receipt.locator('.el-form-item').filter(has_text='客户').first).to_contain_text(
        sql(s.state,'SELECT name FROM customer WHERE id='+literal(s.customer)))
    receipt.get_by_role('button',name='返回销售单',exact=True).click()
    expect(dialog).to_contain_text('来源订单 '+number)
    inside_workspace(page,origin,sale_selector)
    check(2,3,55)
    expect(dialog.get_by_role('button',name='反审核',exact=True)).to_be_visible()
    dialog.get_by_role('button',name='返回销售订单').click()
    entry=inside_workspace(page,origin,order_selector)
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


def single_unit_ui(page, s):
    """Compare on-hand stock, picker quantity, order preview and saved shipment holds."""
    s.fixture(0)
    product='QA-SINGLE-'+s.goods[:10]
    sql(s.state,'UPDATE goods SET name='+literal(product)+',stock=99 WHERE id='+literal(s.goods))
    page.goto(ROOT+'/sales-booking',wait_until='domcontentloaded')
    entry=page.locator('.sales-entry')
    dialog=page.locator('.sale-picker:visible')
    def choose(available):
        entry.get_by_text('添加商品',exact=True).first.click()
        search=dialog.get_by_placeholder('名称 / 编号 / 条码')
        search.fill(product)
        search.press('Enter')
        row=dialog.locator('.el-table__row').filter(has_text=product)
        expect(row).to_have_count(1)
        expect(row.locator('.picker-stock')).to_have_text(str(available)+' unit')
        expect(row.get_by_role('spinbutton')).to_have_value('1')
        expect(dialog).to_contain_text('订购数量')
        row.locator('.sale-product').click()
        dialog.get_by_role('button', name='加入订单（1）').click()
        expect(entry.locator('.allocation').last).to_contain_text('可发库存 '+str(available)+' unit')
        expect(entry.locator('input[aria-label="订购数量"]').last).to_have_value('1')
    choose(0)
    page.route('**/api/sale/order/stock-plan',lambda route:route.fulfill(json={'code':500,'message':'QA disconnected'}),times=1)
    with page.expect_response('**/api/sale/order/stock-plan') as interrupted:
        entry.get_by_text('刷新库存',exact=True).click()
    assert interrupted.value.json()['code']==500
    expect(entry.locator('.allocation-help')).to_contain_text('请刷新库存后核对')
    expect(entry.locator('.allocation')).to_have_count(0)
    entry.get_by_text('刷新库存',exact=True).click()
    expect(entry.locator('.allocation')).to_contain_text('还缺 1 unit')
    expect(entry.locator('.allocation')).to_contain_text('本组织暂无现货')
    entry.get_by_text('移除',exact=True).click()
    inbound,_=s.create_inbound(1)
    s.audit(inbound,1)
    def on_hand():
        report=s.store('GET','/inventory/query/list/select?goodsName='+product+'&pageIndex=1&pageSize=20')
        assert report['total']==1 and report['rows'][0]['totalStock']==1
        assert s.inventory()==1
    on_hand()
    choose(1)
    expect(entry.locator('.allocation')).not_to_contain_text('还缺')
    choose(0)
    expect(entry.locator('.allocation').last).to_contain_text('已分给本单其他行')
    entry.get_by_text('移除',exact=True).first.click()
    expect(entry.locator('.allocation')).to_contain_text('可发库存 1 unit')
    doc=s.draft(1)
    entry.get_by_text('刷新库存',exact=True).click()
    expect(entry.locator('.allocation')).to_contain_text('已被待出库单占用')
    on_hand()
    s.sale('POST','/sale/form/check?check=false',[doc])
    s.sale('DELETE','/sale/form/deleteSales',[doc])
    entry.get_by_text('刷新库存',exact=True).click()
    expect(entry.locator('.allocation')).to_contain_text('可发库存 1 unit')
    on_hand()
    entry.get_by_text('移除',exact=True).click()
    print('PASS picker quantity 1 with stock 0/1, stock register, repeat selection, checked draft holds and release')


def allocation_ui(page,s):
    s.fixture(0)
    a,b=two_bins(s)
    product='QA-ALLOC-'+s.goods[:10]
    customer='QA-CUST-'+s.customer[:10]
    sql(s.state,'UPDATE goods SET name='+literal(product)+' WHERE id='+literal(s.goods)+';'
        'UPDATE customer SET name='+literal(customer)+' WHERE id='+literal(s.customer)+';')
    page.goto(ROOT+'/sales-booking',wait_until='domcontentloaded')
    entry=page.locator('.sales-entry')
    entry.locator('.customer-select input').first.click()
    picker=page.locator('.customer-search-container:visible')
    picker.get_by_placeholder('请输入客户名称').fill(customer)
    expect(picker.locator('.el-table__row')).to_have_count(1)
    picker.get_by_text('选用',exact=True).click()
    entry.get_by_text('添加商品',exact=True).first.click()
    search=page.get_by_placeholder('名称 / 编号 / 条码')
    search.fill(product)
    search.press('Enter')
    page.locator('.el-table__row:visible').filter(has_text=product).first.locator('.el-checkbox').first.click()
    expect(page.locator('.sale-picker .picker-stock')).to_have_text('9 unit')
    page.get_by_text('加入订单（1）').click()
    expect(entry.locator('.allocation')).to_contain_text('可发库存 9 unit')
    qty=entry.locator('.sale-line input[aria-label="订购数量"]')
    qty.fill('10')
    qty.press('Tab')
    expect(entry.locator('.allocation')).to_contain_text('还缺 1 unit')
    with page.expect_response('**/sale/order/draft*') as saved_order:
        entry.get_by_role('button',name='保存订单',exact=True).click()
    order=saved_order.value.json()['data']['id']
    assert s.scalar('SELECT COUNT(*) FROM sor_info WHERE pid='+literal(order)+" AND warehouse='' AND nums=10")=='1'
    entry.get_by_role('button',name='审核订单',exact=True).click()
    panel=page.locator('.fulfillment:visible')
    def show(identifier):
        page.goto(ROOT+'/sales-booking?orderId='+identifier,wait_until='domcontentloaded')
        expect(panel.locator('.allocation')).to_contain_text('还缺 1 unit')
    expect(panel.locator('.allocation')).to_contain_text('发 6 unit')
    expect(panel.locator('.allocation')).to_contain_text('发 3 unit')
    expect(panel.get_by_text('开调拨单')).to_have_count(0)
    origin=workspace(page)
    panel.get_by_role('button',name='开销售单',exact=True).click()
    inside_workspace(page,origin,'.sales-issue')
    entries=page.locator('.el-table__row:visible').filter(has_text=product)
    expect(entries).to_have_count(2)
    expect(entries.first).to_contain_text('可开 6')
    expect(entries.last).to_contain_text('可开 3')
    with page.expect_response('**/sale/form/addSale') as saved:
        page.get_by_role('button',name='保存草稿并去核对',exact=True).first.click()
    doc=saved.value.json()['data']['id']
    assert s.scalar('SELECT COUNT(DISTINCT warehouse)=2 AND COUNT(DISTINCT source)=1 AND SUM(nums)=9 FROM sell_info WHERE pid='+literal(doc))=='1'
    details=inside_workspace(page,origin,'.sales-order-detail[data-sale-id="'+doc+'"]')
    details.get_by_role('button',name='返回销售订单',exact=True).click()
    inside_workspace(page,origin,'.sales-entry')
    expect(panel.locator('.allocation')).to_contain_text('还缺 1 unit')
    expect(panel.get_by_role('button',name='去核对销售单',exact=True)).to_be_enabled()
    expect(panel.get_by_role('button',name='开销售单',exact=True)).to_have_count(0)
    panel.get_by_text('缺货转采购订单',exact=True).click()
    purchase=inside_workspace(page,origin,'.purchase-entry')
    expect(purchase.locator('.line')).to_have_count(1)
    expect(purchase.locator('.line input[aria-label="数量"]')).to_have_value('1.0000')
    expect(purchase.get_by_text('＋ 选择或关联供货商')).to_have_count(1)
    back_to_sale = page.get_by_role('button',name='返回上一步',exact=True)
    back_to_sale.click()
    page.locator('.el-message-box:visible').get_by_role('button',name='继续编辑').click()
    expect(purchase.locator('.line input[aria-label="数量"]')).to_have_value('1.0000')
    back_to_sale.click()
    page.locator('.el-message-box:visible').get_by_role('button',name='放弃修改').click()
    expect(panel).to_be_visible()
    print('PASS browser multi-bin shipment from one source and only missing quantity copied to purchase')

    s.fixture(0)
    a,b=two_bins(s)
    order=allocation_order(s,10,a)
    show(order)
    expect(panel.locator('.allocation')).to_contain_text('调入 3 unit')
    origin=workspace(page)
    panel.get_by_text('开调拨单',exact=True).click()
    move=inside_workspace(page,origin,'.movement-workspace')
    expect(move.locator('input[aria-label="调拨数量"]')).to_have_value('3')
    with page.expect_response('**/transfer/documents') as created:
        move.get_by_role('button',name='保存草稿',exact=True).click()
    response=created.value.json()
    assert response['code']==10000,response.get('message')
    doc=s.store('GET','/transfer/documents/'+response['data'])
    line,=doc['items']
    assert line['goods']==s.goods and line['warehouse']==b and line['storehouse']==a and line['nums']==3
    assert s.scalar('SELECT nums=6 FROM room WHERE goods='+literal(s.goods)+' AND warehouse='+literal(a))=='1'
    move.get_by_role('button',name='审核调拨',exact=True).click()
    with page.expect_response('**/transfer/documents/audit') as posted:
        page.locator('.el-message-box:visible .el-button--primary').click()
    assert posted.value.json()['code']==10000,posted.value.json().get('message')
    move.get_by_text('返回销售订单配货',exact=True).click()
    inside_workspace(page,origin,'.sales-entry')
    expect(panel.locator('.allocation')).to_contain_text('发 9 unit')
    expect(panel.locator('.allocation')).to_contain_text('还缺 1 unit')
    expect(panel.get_by_text('开调拨单')).to_have_count(0)
    print('PASS browser prefilled B to A transfer, persisted draft, audit and return with 9 ready, 1 shortage')


def direct_sale_ui(page,s,customer,goods,warehouse,second):
    from decimal import Decimal
    page.goto(ROOT+'/sales-order',wait_until='domcontentloaded')
    entry=page.locator('.sales-issue')
    picker=page.locator('.sale-picker:visible')
    lines=entry.locator('.sale-lines .el-table__row')
    save=entry.get_by_role('button',name='保存草稿',exact=True)
    def add():
        entry.get_by_role('button',name='添加商品',exact=True).click()
        expect(picker).to_be_visible()
    def search(keyword):
        field=picker.get_by_placeholder('名称 / 编号 / 条码')
        field.fill(keyword)
        with page.expect_response('**/goods/query-list?*') as result:
            field.press('Enter')
        assert result.value.json()['code']==10000
        return picker.locator('.el-table__row')
    def quantity(locator,value):
        locator.fill(str(value))
        locator.press('Tab')
    def assert_fit(locator):
        assert locator.evaluate('el => el.scrollWidth <= el.clientWidth+2')
    expect(save).to_have_count(0)
    expect(entry.locator('.table-wrapper')).to_have_count(0)
    add()
    rows=search(goods)
    expect(rows).to_have_count(2)
    rows.filter(has_text=goods+'A').locator('.sale-product').click()
    expect(picker).to_contain_text('已选 1 种')
    picker.get_by_text('取消',exact=True).click()
    expect(picker).to_have_count(0)
    expect(lines).to_have_count(0)
    add()
    rows=search(goods+'A')
    expect(rows).to_have_count(1)
    quantity(rows.first.locator('input[role="spinbutton"]'),2)
    expect(picker).to_contain_text('已选 1 种')
    rows=search(goods+'B')
    rows.first.locator('.el-checkbox').click()
    expect(picker).to_contain_text('已选 2 种 · 未税 85.0000 元')
    rows=search(goods)
    expect(rows).to_have_count(2)
    expect(rows.filter(has_text=goods+'A').locator('input[role="spinbutton"]')).to_have_value('2.0000')
    for width in [390,1280]:
        page.set_viewport_size(dict(width=width,height=880))
        page.wait_for_timeout(300)
        assert_fit(picker)
        expect(picker.get_by_text('加入销售单（2）')).to_be_visible()
    picker.get_by_text('加入销售单（2）').click()
    expect(lines).to_have_count(2)
    expect(entry.locator('.summary')).to_contain_text('85.0000')
    expect(save).to_be_enabled()
    save.click()
    expect(entry.locator('.customer-select input').first).to_be_focused()
    expect(entry.locator('.sale-warehouse .field-error')).to_have_count(2)
    entry.get_by_role('button',name='选择客户',exact=True).click()
    customers=page.locator('.customer-search-container:visible')
    customers.get_by_placeholder('请输入客户名称').fill(customer)
    expect(customers.locator('.el-table__row')).to_have_count(1)
    customers.get_by_text('选用',exact=True).click()
    expect(entry.locator('.summary')).to_contain_text('2 行需要选择发货仓库')
    lines.filter(has_text=goods+'B').get_by_text('移除',exact=True).click()
    expect(lines).to_have_count(1)
    entry.get_by_text('继续添加商品').click()
    rows=search(goods+'B')
    rows.first.locator('.sale-product').click()
    picker.get_by_text('加入销售单（1）').click()
    expect(lines).to_have_count(2)
    expect(lines.first.locator('input[aria-label="销售数量"]')).to_have_value('2.0000')
    entry.locator('input[aria-label="批量选择仓库"]').fill(warehouse)
    page.locator('.el-select-dropdown__item:visible').filter(has_text=warehouse).first.click()
    quantity(lines.last.locator('input[aria-label="销售数量"]'),3)
    expect(entry.locator('.summary')).to_contain_text('135.0000')
    page.reload(wait_until='domcontentloaded')
    expect(lines).to_have_count(2)
    expect(entry.locator('.summary')).to_contain_text('135.0000')
    expect(entry.locator('.document-form-section .el-form-item__error')).to_have_count(0)
    expect(save).to_be_enabled()
    for width in [390,1280]:
        page.set_viewport_size(dict(width=width,height=900))
        page.wait_for_timeout(250)
        assert_fit(entry)
        if width==390:
            assert_fit(entry.locator('.sale-lines .el-table__body-wrapper .el-scrollbar__wrap').first)
    with page.expect_response('**/sale/form/addSale') as response:
        save.click()
    result=response.value.json()
    assert result['code']==10000,result.get('message')
    identifier=result['data']['id']
    def read():
        return s.sale('GET','/sale/form/document/'+identifier)
    saved=read()
    assert saved['header']['customer']==s.customer and saved['header']['actual']==135
    assert {(i['goods'],i['warehouse'],i['nums']) for i in saved['items']}=={(s.goods,s.warehouse,2),(second,s.warehouse,3)}
    review=entry.get_by_role('button',name='去核对销售单',exact=True)
    expect(review).to_be_enabled()
    quantity(lines.last.locator('input[aria-label="销售数量"]'),1)
    expect(review).to_have_count(0)
    with page.expect_response('**/sale/form/updateSale*') as updated:
        entry.get_by_role('button',name='保存修改',exact=True).click()
    assert updated.value.json()['code']==10000
    assert read()['header']['actual']==85
    origin=workspace(page)
    review.click()
    dialog=inside_workspace(page,origin,'.sales-order-detail[data-sale-id="'+identifier+'"]')
    expect(dialog).to_contain_text(goods+'A')
    expect(dialog).to_contain_text(goods+'B')
    def action(label,endpoint):
        dialog.get_by_role('button',name=label,exact=True).first.click()
        with page.expect_response('**/sale/form/document/'+identifier):
            with page.expect_response('**/sale/form/'+endpoint+'?*') as posted:
                page.locator('.el-message-box:visible .el-button--primary').click()
            assert posted.value.json()['code']==10000
    def stock(expected):
        for product,qty in zip([s.goods,second],expected[:2]):
            assert Decimal(sql(s.state,'SELECT SUM(nums) FROM room WHERE warehouse='+literal(s.warehouse)+' AND goods='+literal(product)))==qty
        assert Decimal(sql(s.state,'SELECT COALESCE(balance,0) FROM customer WHERE id='+literal(s.customer)))==expected[2]
    stock((4,4,0))
    action('核对','check')
    stock((4,4,0))
    action('审核','examine')
    stock((2,3,85))
    action('反审核','examine')
    stock((4,4,0))
    action('反核对','check')
    expect(dialog.get_by_role('button',name='核对',exact=True).first).to_be_enabled()
    dialog.get_by_role('button',name='返回销售开单',exact=True).click()
    inside_workspace(page,origin,'.sales-issue')
    expect(entry.locator('.sale-lines .el-table__row')).to_have_count(0)
    page.wait_for_load_state('networkidle')
    print('PASS direct sale: multi-search and quantities, cancel/re-add, customer and warehouses, edit, review, post, reverse and balances')


def ui(page,s,allocation_only=False,direct_only=False):
    customer, goods, warehouse, other, second = fixture(s)
    original=s.goods
    for s.goods in [original,second]:
        inbound,_=s.create_inbound(4)
        s.audit(inbound,1)
    s.goods=original
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)[:100]))
    def isolated(route):
        req=route.request
        path=urlsplit(req.url).path
        if not req.url.startswith(ROOT+'/'):
            return route.abort()
        if path.startswith('/api/fund/receipt'):
            assert req.method == 'GET'
            return route.fulfill(json=s.request(req.method,req.url[len(ROOT+'/api'):],service='fund'))
        if path.startswith('/api/j2-store/'):
            return route.fulfill(json=s.request(req.method,req.url[len(ROOT+'/api/j2-store'):],
                                    req.post_data_json if req.post_data else None,'store'))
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
    if direct_only:
        try:
            direct_sale_ui(page,s,customer,goods,warehouse,second)
            assert not errors,errors
        except Exception:
            print(urlsplit(page.url).path,errors,page.locator('.el-message:visible,.el-alert:visible,.sale-checkout:visible').all_inner_texts()[:5])
            raise
        return
    if allocation_only:
        from sale_posting_acceptance import SalePostingSuite
        try:
            single_unit_ui(page,SalePostingSuite(s.state))
            allocation_ui(page,SalePostingSuite(s.state))
            assert not errors,errors
        except Exception:
            print(urlsplit(page.url).path,errors,page.locator('.el-message:visible,.el-alert:visible,.fulfillment:visible').all_inner_texts()[:5])
            raise
        return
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
        expect(page.locator('.sale-picker .picker-stock')).to_have_text(['4 unit','4 unit'])
        page.get_by_text('加入订单（2）').click()
        entry=page.locator('.sales-entry')
        expect(entry.locator('.sale-line')).to_have_count(2)
        expect(entry.get_by_role('button',name='保存订单')).to_be_enabled()
        page.reload(wait_until='domcontentloaded')
        expect(entry.locator('.sale-line')).to_have_count(2)
        expect(entry.locator('.allocation')).to_have_count(2)
        expect(entry.locator('.allocation').first).to_contain_text(warehouse)
        entry.get_by_text('批量设置仓库和税率').click()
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
        qty_input=entry.locator('.sale-line').filter(has_text=goods+'A').locator('input[aria-label="订购数量"]')
        qty_input.fill('2')
        qty_input.press('Tab')
        expect(entry.locator('.next')).to_contain_text('85.00 元')
        entry.get_by_role('button',name='销售订单列表').click()
        page.locator('.el-message-box:visible').get_by_role('button',name='继续编辑').click()
        expect(qty_input).to_have_value('2')
        entry.locator('.order-details summary').click()
        editor_note.fill('unsaved change')
        expect(entry.get_by_role('button',name='审核订单')).to_have_count(0)
        expect(entry.get_by_role('button',name='保存修改')).to_be_enabled()
        assert sql(s.state,'SELECT examine FROM sor WHERE id='+literal(order))=='0'
        with page.expect_response('**/sale/order/draft*') as update:
            entry.get_by_role('button',name='保存修改').click()
        assert update.value.json()['data']['id']==order
        page.reload(wait_until='domcontentloaded')
        expect(editor_note).to_have_value('unsaved change')
        expect(qty_input).to_have_value('2')
        assert float(sql(s.state,'SELECT actual FROM sor WHERE id='+literal(order)))==85
        qty_input.fill('1')
        qty_input.press('Tab')
        with page.expect_response('**/sale/order/draft*') as restored:
            entry.get_by_role('button',name='保存修改').click()
        assert restored.value.json()['data']['id']==order
        assert float(sql(s.state,'SELECT actual FROM sor WHERE id='+literal(order)))==55
        entry.get_by_role('button',name='审核订单').click()
        expect(entry.get_by_role('button',name='开销售单')).to_be_enabled()
        expect(qty_input).to_be_hidden()
        entry.get_by_role('button',name='查看订单明细').click()
        expect(qty_input).to_be_visible()
        expect(qty_input).not_to_be_editable()
        entry.get_by_role('button',name='反审核后修改').click()
        page.locator('.el-message-box:visible').get_by_role('button',name='反审核并修改').click()
        expect(entry.get_by_role('button',name='审核订单')).to_be_enabled()
        assert sql(s.state,'SELECT examine FROM sor WHERE id='+literal(order))=='0'
        expect(qty_input).to_be_editable()
        print('PASS unified warehouse, qty 1-2-1, total 55-85-55, cancel leaving, refresh, approve and unlock')
        origin=workspace(page)
        entry.get_by_role('button',name='销售订单列表').click()
        register=inside_workspace(page,origin,'.sales-book-form')
        query=register.locator('.quick-field input[placeholder="请输入单据编号"]').first
        query.fill(number)
        query.press('Enter')
        row=page.locator('.el-table__row:visible').filter(has_text=number).first
        expect(row).to_contain_text(customer)
        row.get_by_text('编辑 / 审核',exact=True).click()
        dialog=inside_workspace(page,origin,'.sales-book-detail[data-order-id="'+order+'"]')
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
        inside_workspace(page,origin,'.sales-book-form')
        expect(query).to_have_value(number)
        assert sql(s.state,'SELECT arrival FROM sor WHERE id='+literal(order))==arrival
        assert sql(s.state,'SELECT data FROM sor WHERE id='+literal(order))==note
        row.get_by_text('编辑 / 审核',exact=True).click()
        expect(dialog.get_by_placeholder('请输入备注信息')).to_have_value(note)
        expect(dialog.get_by_placeholder('请选择到货日期')).to_have_value(arrival)
        print('PASS browser refuses unsaved approval and persists changed delivery date and remarks')
        print('PASS browser customer and two goods, warehouse, sale price and persisted list/detail')
        dialog.get_by_role('button',name='审核订单').click()
        dialog.get_by_role('button',name='开销售单',exact=True).click()
        inside_workspace(page,origin,'.sales-issue')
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
        ui_posting(page,s,order,number,sale,second,origin)
        order_panel=inside_workspace(page,origin,'.sales-book-detail[data-order-id="'+order+'"]')
        order_panel.get_by_role('button',name='返回销售订单列表',exact=True).click()
        inside_workspace(page,origin,'.sales-book-form')
        expect(query).to_have_value(number)
        page.get_by_role('button',name='返回上一步',exact=True).click()
        inside_workspace(page,origin,'.sales-entry')
        expect(entry.get_by_role('button',name='去核对销售单',exact=True)).to_be_enabled()
        expect(entry.get_by_role('button',name='缺货转采购订单')).to_have_count(0)
        assert not errors,errors
        print('PASS covered or reserved lines cannot be accidentally repurchased')
    except Exception:
        print(page.locator('.el-message:visible,.el-alert:visible,.next:visible,.fulfillment:visible').all_inner_texts()[:5])
        print(urlsplit(page.url).path,errors,page.locator('button:visible').all_inner_texts()[:14])
        raise


if __name__=='__main__':
    import sys
    suite=SaleDraftSuite(read_state())
    if '--allocation' in sys.argv:
        from sale_posting_acceptance import SalePostingSuite
        stock_scope(SalePostingSuite(read_state()))
        allocation(SalePostingSuite(read_state()))
    elif '--shipments' in sys.argv:
        from sale_posting_acceptance import SalePostingSuite
        linked_shipments(SalePostingSuite(read_state()))
    elif '--browser' in sys.argv or '--allocation-browser' in sys.argv or '--direct-browser' in sys.argv:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            try:
                ui(browser.new_page(viewport=dict(width=1600,height=920)),suite,'--allocation-browser' in sys.argv,'--direct-browser' in sys.argv)
            finally:
                browser.close()
    else:
        api(suite)
