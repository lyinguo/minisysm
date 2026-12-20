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
    assert save(dict(body,id=order,items=body['items'][:1]))['code']==10000
    items=s.sale('GET','/sale/order/saleOrderInfo?number='+body['number'])[0]
    assert len(items)==1 and items[0]['goodsName']==goods+'A' and items[0]['warehouseName']==warehouse
    assert s.sale('POST','/sale/order/saleOrdersVerify',dict(ids=[order],num=1))
    assert save(dict(body,id=order))['code']!=10000
    direct=s.create(s.body())
    assert s.sale('GET','/sale/form/document/'+direct)['header']['customer']==s.customer
    print('PASS scoped customers, names and IDs, rollback on second line, duplicate, edit, approval, direct sale')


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
        for suffix in 'AB':
            row=page.locator('.el-table__row:visible').filter(has_text=goods+suffix).first
            row.locator('input[aria-label="销售仓库"]').fill(warehouse)
            page.locator('.el-select-dropdown__item:visible').filter(has_text=warehouse).first.click()
            expect(page.locator('.el-select-dropdown__item:visible').filter(has_text=warehouse)).to_have_count(0)
        with page.expect_response('**/sale/order/draft') as result:
            page.get_by_role('button',name='保存',exact=True).first.click()
        data=result.value.json()
        assert data['code']==10000, data.get('message')
        order=data['data']
        number=sql(s.state,'SELECT number FROM sor WHERE customer='+literal(s.customer)+' AND id='+literal(order))
        assert number
        assert sql(s.state,'SELECT COUNT(*) FROM sor_info WHERE pid='+literal(order)+' AND warehouse='+literal(s.warehouse))=='2'
        assert float(sql(s.state,'SELECT actual FROM sor WHERE id='+literal(order)))==55
        page.goto(ROOT+'/sales-booking-report',wait_until='domcontentloaded')
        query=page.locator('.quick-field input[placeholder="请输入单据编号"]').first
        query.fill(number)
        query.press('Enter')
        row=page.locator('.el-table__row:visible').filter(has_text=number).first
        expect(row).to_contain_text(customer)
        row.get_by_text('详情',exact=True).click()
        dialog=page.locator('.el-dialog:visible').last
        for suffix in 'AB':
            expect(dialog).to_contain_text(goods+suffix)
        expect(dialog).to_contain_text(warehouse)
        print('PASS browser customer and two goods, warehouse, sale price and persisted list/detail')
        dialog.get_by_role('button',name='审核',exact=True).first.click()
        expect(dialog).to_have_count(0)
        for label in ['销售单','采购订单']:
            if label=='采购订单':
                page.goto(ROOT+'/sales-booking-report',wait_until='domcontentloaded')
                query.fill(number)
                query.press('Enter')
            row.get_by_text('详情',exact=True).click()
            expect(dialog).to_contain_text(goods+'A')
            dialog.get_by_role('button',name='生成',exact=True).first.hover()
            page.locator('.el-dropdown-menu:visible').get_by_text(label,exact=True).click()
            if label=='销售单':
                page.wait_for_url('**/sales-order')
                expect(page.locator('.customer-select input:visible').first).to_have_value(customer)
                for suffix in 'AB':
                    expect(page.locator('.el-table__row:visible').filter(has_text=goods+suffix).first).to_contain_text(warehouse)
                with page.expect_response('**/sale/form/addSale') as saved:
                    page.get_by_role('button', name='保存草稿', exact=True).first.click()
                reply = saved.value.json()
                assert reply['code'] == 10000, reply.get('message')
                sale = reply['data']['id']
                assert sql(s.state, 'SELECT customer FROM sell WHERE id='+literal(sale)) == s.customer
                assert sql(s.state, 'SELECT COUNT(*) FROM sell_info WHERE pid='+literal(sale)) == '2'
                print('PASS sales copy saved two lines in actual downstream draft')
            else:
                page.wait_for_url('**/purchase-booking')
                entry=page.locator('.purchase-entry')
                expect(entry.locator('.line')).to_have_count(2)
                expect(entry.get_by_text('＋ 选择或关联供货商')).to_have_count(2)
                expect(entry).not_to_contain_text(customer)
        assert not errors,errors
        print('PASS approved sales order carries customer and goods into sales, only goods into purchase')
    except Exception:
        print(urlsplit(page.url).path,errors,page.locator('button:visible').all_inner_texts()[:14])
        raise


if __name__=='__main__':
    import sys
    suite=SaleDraftSuite(read_state())
    if '--browser' in sys.argv:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            try:
                ui(browser.new_page(viewport=dict(width=1600,height=920)),suite)
            finally:
                browser.close()
    else:
        api(suite)
