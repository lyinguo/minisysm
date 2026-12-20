"""Per-supplier approval lifecycle. All writes require the dedicated QA database and service ports."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode, urlsplit
from uuid import uuid4
from acceptance import read_state, sql, literal
from purchase_split_acceptance import SplitSuite
from booking_receive_acceptance import ReceiveSuite
from resource_fixture import qa_resource_grants
from purchase_ui_acceptance import PurchaseUiSuite


class SubmissionSuite(SplitSuite, ReceiveSuite):
    def call(self, method, path, body=None):
        return self.request(method, '/purchase-order/' + path, body, 'purchase')

    def send(self, order, submit=True):
        return self.call('POST', 'submission', dict(id=order['id'], version=order['version'], submit=submit))

    def select(self, number, status):
        data = self.call('GET', 'list?' + urlencode(dict(pageIndex=1, pageSize=10, number=number, examine=status)))
        assert data['code'] == 10000, data.get('message')
        return data['data']['rows']

    def unified(self):
        self.setup()
        second=uuid4().hex
        sql(self.state,'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES('+
            ','.join(literal(x) for x in [second,'QA second','qa','QGS'+second[:10],'0','unit',75,90,0,0,'{}'])+');')
        assert self.link(self.supplier,False)['code']==10000
        goods=[self.goods,second]
        catalog=self.call('POST','supply/catalog',goods)['data']
        assert catalog['canManage']
        assert any(r['id']==self.supplier and r['enabled']==0 for r in catalog['options'])
        link=dict(goods=goods,supplier=self.supplier,disabled=[self.goods])
        assert self.call('POST','supply/link-batch',dict(link,disabled=[]))['code']!=10000
        assert sql(self.state,'SELECT COUNT(*) FROM psi_goods_supplier WHERE goods='+literal(second))=='0'
        assert self.call('POST','supply/link-batch',link)['code']==10000
        assert self.call('POST','supply/link-batch',link)['code']!=10000
        body=self.body()
        body.update(rows=[body['rows'][0],dict(body['rows'][0],goods=second,price=75)],submit=True)
        with ThreadPoolExecutor(2) as pool:
            replies=list(pool.map(self.split,[body,body]))
        success,=[reply for reply in replies if reply['code']==10000]
        order,=success['data']
        assert order['submitted'] and order['lineCount']==2 and self.count(body)==1
        self.source=order['id']
        pending,=self.select(body['number'],'待审核')
        assert pending['id']==self.source and pending['version']==order['version']
        self.lines=sql(self.state,'SELECT id FROM bor_info WHERE pid='+literal(self.source)).splitlines()
        assert len(self.lines)==2 and self.state_of(self.source)=='0'
        assert self.audit([self.source],versions={self.source:order['version']})['code']==10000
        receipt=self.create_receipt(self.receive_body(1))
        assert sql(self.state,'SELECT COUNT(DISTINCT goods) FROM buy_info WHERE pid='+literal(receipt))=='2'
        self.unchanged()
        print('PASS two different goods in one order, concurrent save and submit, approval to both receipt lines')
        batch=self.body()
        batch['submit']=True
        trigger='qa_pending_'+uuid4().hex[:12]
        sql(self.state,'DELIMITER $\nCREATE TRIGGER '+trigger+' BEFORE INSERT ON psi_purchase_submission FOR EACH ROW BEGIN '
            'IF EXISTS (SELECT 1 FROM bor WHERE id=NEW.order_id AND number='+literal(batch['number']+'-002')+
            ") THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='QA second submission'; END IF; END$\nDELIMITER ;")
        try:
            assert self.split(batch)['code']!=10000
            assert self.count(batch)==0 and not self.select(batch['number'],'待审核')
        finally:
            sql(self.state,'DROP TRIGGER IF EXISTS '+trigger)
        orders=self.split(batch)['data']
        assert len(orders)==2 and len(self.select(batch['number'],'待审核'))==2
        assert self.send(orders[1],False)['code']==10000 and len(self.select(batch['number'],'待审核'))==1
        self.unchanged()
        print('PASS two suppliers, second submission fault rolls back entire save, retry submits both, independent withdrawal')

    def lifecycle(self):
        self.setup()
        body = self.body()
        first, second = self.split(body)['data']
        self.source = first['id']
        candidates = dict(order=self.source, goods=[self.goods,self.goods])
        assert {row['id'] for row in self.call('POST', 'supply/eligible', candidates)['data']} == {self.supplier,self.other}
        candidates['goods'].append(uuid4().hex)
        assert not self.call('POST', 'supply/eligible', candidates)['data']
        self.lines = sql(self.state, 'SELECT id FROM bor_info WHERE pid=' + literal(self.source)).splitlines()
        assert self.link(self.supplier, False)['code'] == 10000
        assert self.send(first)['code'] != 10000
        assert self.link(self.supplier)['code'] == 10000
        with ThreadPoolExecutor(2) as pool:
            answers = list(pool.map(self.send, [first, first]))
        assert sum(r['code'] == 10000 for r in answers) == 1
        pending, = self.select(body['number'], '待审核')
        draft, = self.select(body['number'], '0')
        assert draft['id'] == second['id'] and draft['examineName'] == '未审核'
        assert pending['id'] == self.source and pending['examineName'] == '待审核'
        assert self.state_of(self.source) == '0' and self.preview()['code'] != 10000
        doc = self.call('GET', 'document?id=' + self.source)['data']
        assert doc['header']['submitted'] and doc['version'] == pending['version'] != first['version']
        assert self.call('DELETE', 'delete', [second['id'], self.source])['code'] != 10000
        assert self.count(body) == 2
        update = self.order_body()
        update.update(id=self.source, version=pending['version'], number=first['number'])
        result = self.call('PUT', 'update', update)
        assert result['code'] != 10000 and '撤回' in result.get('message',''), result.get('message')
        assert self.send(first, False)['code'] != 10000
        response = self.send(pending, False)
        assert response['code'] == 10000 and not response['data']['submitted']
        assert not self.select(body['number'], '待审核')
        assert self.audit([self.source], versions={self.source: pending['version']})['code'] != 10000
        first.update(response['data'])
        assert self.send(first)['code'] == 10000
        assert self.audit([self.source])['code'] == 10000
        assert not self.select(body['number'], '待审核') and self.state_of(second['id']) == '0'
        assert self.preview()['code'] == 10000
        self.create_receipt(self.receive_body(1))
        assert self.count_receipts() == 1
        self.unchanged()
        print('PASS independent split, concurrent submit, disabled link, filters, edit/delete guards, withdrawal, stale review, approval to receipt draft')

    def rollback_and_roles(self):
        self.setup()
        order = self.split(self.body())['data'][0]
        trigger = 'qa_pending_' + uuid4().hex[:12]
        before = self.records(order['id'])
        sql(self.state, 'DELIMITER $$\nCREATE TRIGGER ' + trigger +
            " BEFORE INSERT ON record FOR EACH ROW BEGIN IF NEW.source=" + literal(order['id']) +
            " THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='QA submission failure'; END IF; END$$\nDELIMITER ;")
        try:
            assert self.send(order)['code'] != 10000
        finally:
            sql(self.state, 'DROP TRIGGER IF EXISTS ' + trigger)
        assert self.records(order['id']) == before and not self.select(order['number'], '待审核')
        assert self.send(order)['code'] == 10000
        role = self.success('POST', '/role/add-role', dict(name='QA Submit '+uuid4().hex[:8], data='', root='[]', auth='{}'))
        keyword = sql(self.state, 'SELECT keyword FROM role WHERE id=' + literal(role))
        _, user, _ = self.new_user(role=role)
        admin = self.token
        self.token = PurchaseUiSuite.login(self, user)
        try:
            with qa_resource_grants(self.state, ['/purchase-order/add'], [keyword]):
                assert self.send(order, False)['code'] == 403
                assert self.call('GET', 'supply/options?goods=' + self.goods)['code'] == 403
                catalog=self.call('POST','supply/catalog',[self.goods])['data']
                assert not catalog['canManage'] and {r['id'] for r in catalog['options']}=={self.supplier,self.other}
                assert self.call('POST','supply/link-batch',dict(supplier=self.other,goods=[self.goods]))['code']==403
                own = self.split(self.body())['data'][0]
                reply = self.send(own)
                assert reply['code'] == 10000
                own.update(reply['data'])
                assert self.audit([own['id']], versions={own['id']: own['version']})['code'] == 403
                assert self.send(own, False)['code'] == 10000
        finally:
            self.token = admin
        foreign = uuid4().hex
        sql(self.state, 'INSERT INTO frame(id,pid,name) VALUES('+literal(foreign)+",'0','QA Foreign');" +
            'UPDATE supplier SET frame='+literal(foreign)+' WHERE id='+literal(self.other)+';')
        options = self.call('GET', 'supply/options?goods=' + self.goods)['data']
        ids = {s['id'] for s in options}
        assert self.other not in ids and self.supplier in ids
        assert self.call('GET','supply/products?supplier='+self.other)['code'] != 10000
        eligible = {s['id'] for s in self.call('POST','supply/eligible',{})['data']}
        assert self.other not in eligible and self.supplier in eligible
        assert self.other not in {r['id'] for r in self.call('POST','supply/catalog',[self.goods])['data']['options']}
        assert self.call('POST','supply/link-batch',dict(supplier=self.other,goods=[self.goods]))['code']!=10000
        self.unchanged()
        print('PASS storage failure rollback, retry, buyer submits own order only, approval and catalog permissions separate')


def browser_flow(page, suite):
    from navigation_browser_acceptance import ROOT, sign_in
    from playwright.sync_api import expect

    suite.setup()
    suffix = uuid4().hex[:9]
    second = uuid4().hex
    goods = 'QA-G-' + suffix
    supplier = 'QA-S-' + suffix
    warehouse = 'QA-W-' + suffix
    sql(suite.state, 'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES(' +
        ','.join(literal(x) for x in [second, goods+'B', 'qa', 'QGS'+suffix, '0', 'unit', 75, 90, 0, 0, '{}']) + ');' +
        'UPDATE goods SET name='+literal(goods+'A')+' WHERE id='+literal(suite.goods)+';' +
        'UPDATE supplier SET name='+literal(supplier+'A')+' WHERE id='+literal(suite.supplier)+';' +
        'UPDATE supplier SET name='+literal(supplier+'B')+' WHERE id='+literal(suite.other)+';' +
        'UPDATE warehouse SET name='+literal(warehouse)+' WHERE id='+literal(suite.warehouse)+';')
    assert suite.link(suite.other, False)['code'] == 10000
    errors = []
    page.on('pageerror', lambda exc: errors.append(exc.name))

    def isolated(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT+'/'):
            return route.abort()
        if path.startswith(('/api/j3-purchase/', '/api/basic_information/', '/api/goods/')):
            purchase = path.startswith('/api/j3-purchase/')
            prefix = '/api/j3-purchase' if purchase else '/api'
            reply = suite.request(req.method, req.url[len(ROOT + prefix):],
                                  req.post_data_json if req.post_data else None, 'purchase' if purchase else 'basic')
            if reply.get('code') != 10000:
                print('Rejected', path, reply.get('code'), reply.get('message'))
            return route.fulfill(json=reply)
        if req.method not in ('GET', 'HEAD') and path != '/api/login/auth-login':
            return route.abort()
        route.continue_()

    page.set_default_timeout(13000)
    page.route('**/*', isolated)
    page.goto(ROOT+'/login', wait_until='domcontentloaded')
    sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()
    page.goto(ROOT+'/product-manage', wait_until='domcontentloaded')
    query = page.locator('.operation-left input:visible').first
    query.fill(goods+'B')
    query.press('Enter')
    page.locator('.el-table__row:visible').filter(has_text=goods+'B').first.get_by_text('供货商',exact=True).click()
    dlg = page.locator('.el-dialog:visible').last
    dlg.get_by_placeholder('按供应商名称或编号搜索').fill(supplier+'B')
    with page.expect_response('**/purchase-order/supply') as linked:
        dlg.get_by_text('关联',exact=True).click()
    assert linked.value.json()['code']==10000
    dlg.get_by_text('关闭',exact=True).click()
    page.goto(ROOT+'/supplier-manage', wait_until='domcontentloaded')
    query = page.get_by_placeholder('供应商名称',exact=True)
    query.fill(supplier+'B')
    query.press('Enter')
    page.locator('.el-table__row:visible').filter(has_text=supplier+'B').first.get_by_text('供应商品',exact=True).click()
    dlg.get_by_placeholder('按商品名称或编号搜索').fill(goods+'B')
    expect(dlg.locator('.el-table__row:visible').first).to_contain_text('已关联')
    dlg.get_by_text('停用',exact=True).click()
    with page.expect_response('**/purchase-order/supply') as stopped:
        page.locator('.el-message-box:visible .el-button--primary').click()
    assert stopped.value.json()['code']==10000
    expect(dlg.locator('.el-table__row:visible').first).to_contain_text('已停用')
    print('PASS product to supplier, reverse lookup and disable')
    page.goto(ROOT+'/purchase-booking', wait_until='domcontentloaded')
    entry = page.locator('.purchase-entry')
    entry.get_by_text('添加商品', exact=True).click()
    search = page.get_by_placeholder('名称 / 编号 / 条码')
    search.fill(goods)
    search.press('Enter')
    for letter in 'AB':
        page.locator('.el-table__row:visible').filter(has_text=goods+letter).first.locator('.el-checkbox').first.click()
    page.get_by_text('确认选择（2）').click()
    first = entry.locator('.line').filter(has_text=goods+'A')
    other = entry.locator('.line').filter(has_text=goods+'B')
    expect(first.locator('.supplier')).to_contain_text(supplier+'A')
    other.get_by_text('＋ 选择或关联供货商').click()
    page.get_by_placeholder('按供应商名称或编号搜索').fill(supplier+'B')
    with page.expect_response('**/purchase-order/supply/catalog') as refreshed:
        page.locator('.el-table__row:visible').filter(has_text=supplier+'B').get_by_text('启用并选用').click()
    assert refreshed.value.json()['code']==10000
    expect(other.locator('.supplier')).to_contain_text(supplier+'B')
    assert sql(suite.state, 'SELECT supplier FROM psi_goods_supplier WHERE goods='+literal(second)+' AND enabled=1') == suite.other
    for row in (first, other):
        row.locator('.warehouse input').fill(warehouse)
        page.get_by_text(warehouse, exact=True).last.click()
    for width in (1280, 1920):
        page.set_viewport_size(dict(width=width, height=960))
        page.wait_for_timeout(300)
        for row in (first, other):
            assert row.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            supplier_y, warehouse_y = [row.locator('.'+field+' .el-select__wrapper').bounding_box()['y']
                                       for field in ('supplier', 'warehouse')]
            assert abs(supplier_y - warehouse_y) < 2
    with page.expect_response('**/purchase-order/split') as saved:
        entry.get_by_text('保存草稿',exact=True).click()
    orders = saved.value.json()['data']
    assert len(orders) == 2
    rows = entry.locator('.saved-row')
    expect(rows).to_have_count(2)
    selected = rows.filter(has_text=supplier+'B')
    untouched = rows.filter(has_text=supplier+'A')
    def confirm(row, action):
        row.get_by_role('button', name=action, exact=True).click()
        page.locator('.el-message-box:visible').get_by_role('button', name=action, exact=True).click()
    confirm(selected, '提交审批')
    expect(selected).to_contain_text('待审核')
    expect(untouched).to_contain_text('提交审批')
    confirm(selected, '撤回提交')
    expect(selected).to_contain_text('提交审批')
    confirm(selected, '提交审批')
    expect(selected).to_contain_text('待审核')
    entry.get_by_text('查看全部订单').click()
    number = next(item['number'] for item in orders if item['supplier'] == suite.other)
    report = page.locator('.purchase-book-form')
    report.locator('.quick-field input[placeholder="请输入单据编号"]').fill(number[:-4])
    report.locator('.quick-field input[placeholder="请输入单据编号"]').press('Enter')
    other_number = next(item['number'] for item in orders if item['supplier'] == suite.supplier)
    other_row = report.locator('.el-table__row').filter(has_text=other_number).first
    expect(other_row).to_contain_text('未审核')
    confirm(other_row, '提交审批')
    expect(other_row).to_contain_text('待审核')
    confirm(other_row, '撤回提交')
    expect(other_row).to_contain_text('未审核')
    report.get_by_text('更多筛选', exact=True).click()
    form = page.locator('.searchFrom:visible')
    form.locator('.el-form-item').filter(has_text='审核状态').locator('.el-select').click()
    page.locator('.el-select-dropdown__item:visible').get_by_text('待审核', exact=True).click()
    form.get_by_role('button', name='搜索', exact=True).click()
    row = report.locator('.el-table__row').filter(has_text=number).first
    expect(report.locator('.el-table__row')).to_have_count(1)
    row.get_by_text('查看并审核').click()
    dialog = page.locator('.el-dialog:visible').last
    expect(dialog.get_by_role('button', name='保存', exact=True).last).to_be_disabled()
    dialog.get_by_role('button', name='审核', exact=True).click()
    expect(dialog.get_by_role('button', name='反审核', exact=True)).to_be_visible()
    assert not suite.select(number, '待审核')
    for order in orders:
        assert suite.state_of(order['id']) == ('1' if order['number'] == number else '0')
    # Two different products can now be bought from one supplier without editing either line.
    page.goto(ROOT+'/purchase-booking',wait_until='domcontentloaded')
    entry.get_by_text('添加商品',exact=True).click()
    search.fill(goods)
    search.press('Enter')
    for letter in 'AB':
        page.locator('.el-table__row:visible').filter(has_text=goods+letter).first.locator('.el-checkbox').first.click()
    page.get_by_text('确认选择（2）').click()
    expect(first.locator('.supplier')).to_contain_text(supplier+'A')
    expect(other.locator('.supplier')).to_contain_text(supplier+'B')
    bulk = entry.locator('.bulk-settings')
    def pick(letter):
        bulk.locator('.bulk-supplier input').fill(supplier+letter)
        page.locator('.el-select-dropdown__item:visible').filter(has_text=supplier+letter).first.click()
    box=page.locator('.el-message-box:visible')
    pick('B')
    expect(box).to_contain_text('已停用')
    box.get_by_role('button',name='取消').click()
    expect(first.locator('.supplier')).to_contain_text(supplier+'A')
    expect(other.locator('.supplier')).to_contain_text(supplier+'B')
    assert sql(suite.state,'SELECT enabled FROM psi_goods_supplier WHERE goods='+literal(suite.goods)+' AND supplier='+literal(suite.other))=='0'
    pick('A')
    expect(box).to_contain_text(goods+'B')
    with page.expect_response('**/purchase-order/supply/catalog') as refreshed:
        with page.expect_response('**/supply/link-batch') as links:
            box.get_by_role('button',name='关联并统一选用').click()
    assert refreshed.value.json()['code']==10000
    assert links.value.json()['code']==10000
    expect(other.locator('.supplier')).to_contain_text(supplier+'A')
    expect(entry).to_contain_text('合并为 1 张采购订单')
    bulk.locator('.bulk-warehouse input').fill(warehouse)
    page.locator('.el-select-dropdown__item:visible').filter(has_text=warehouse).first.click()
    for line in [first,other]:
        expect(line.locator('.warehouse')).to_contain_text(warehouse)
    submit=entry.get_by_role('button',name='保存并提交审批',exact=True)
    expect(submit).to_be_enabled()
    for width in [1280, 390, 1600]:
        page.set_viewport_size(dict(width=width,height=900))
        page.wait_for_timeout(250)
        assert entry.evaluate('el => el.scrollWidth <= el.clientWidth + 1'),width
    submit.click()
    expect(box).to_contain_text('生成 1 张采购订单')
    box.get_by_role('button',name='返回核对').click()
    expect(entry.locator('.line')).to_have_count(2)
    submit.click()
    with page.expect_response('**/purchase-order/split') as sent:
        box.get_by_role('button',name='确认提交',exact=True).click()
    response=sent.value.json()
    assert response['code']==10000,response.get('message')
    merged,=response['data']
    assert merged['submitted'] and merged['lineCount']==2 and merged['supplier']==suite.supplier
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text('待审核')
    assert sql(suite.state,'SELECT COUNT(DISTINCT goods) FROM bor_info WHERE warehouse='+literal(suite.warehouse)+' AND pid='+literal(merged['id']))=='2'
    assert suite.select(merged['number'],'待审核')[0]['id']==merged['id']
    confirm(rows,'撤回提交')
    expect(rows).to_contain_text('提交审批')
    print('PASS unified supplier and warehouse, cancellation, two product lines to one submitted order, withdrawal')
    suite.unchanged()
    confirm(rows, '提交审批')
    expect(rows).to_contain_text('待审核')
    rows.get_by_text('查看本单',exact=True).click()
    booking=page.locator('.pb-detail-dialog:visible')
    expect(booking).to_contain_text('待审核')
    booking.get_by_role('button',name='审核',exact=True).click()
    booking.get_by_text('收货及入库进度',exact=True).click()
    progress=page.locator('.el-dialog:visible').filter(has_text='本次数量').last
    with page.expect_response('**/purchase-order/receive') as generated:
        progress.get_by_role('button',name='生成采购草稿',exact=True).click()
    result=generated.value.json()
    assert result['code']==10000,result.get('message')
    receipt=result['data']
    assert receipt['source']==merged['id'] and receipt['lineCount']==2
    note=page.locator('.po-detail-dialog:visible')
    def approve_note(action):
        note.get_by_role('button', name=action, exact=True).click()
        page.locator('.el-message-box:visible .el-button--primary').click()
    expect(note.locator('.el-alert--error')).to_have_count(0)
    approve_note('核对')
    expect(note.get_by_role('button',name='反核对',exact=True)).to_be_enabled()
    suite.unchanged()
    approve_note('审核')
    expect(note.get_by_role('button',name='反审核',exact=True)).to_be_enabled()
    from decimal import Decimal
    amount=Decimal(str(receipt['actual']))
    assert amount==175 and suite.inventory()==1 and suite.balance('supplier',suite.supplier)==amount
    assert sql(suite.state,'SELECT SUM(handle)=2 FROM bor_info WHERE pid='+literal(merged['id']))=='1'
    assert suite.balance('account',suite.account)==100
    print('PASS specific order opens, both lines received, check precedes posting, stock and payable recorded')
    page.go_back()
    booking.get_by_text('收货及入库进度',exact=True).click()
    expect(progress).to_contain_text('全部商品已收货入库')
    expect(progress.get_by_role('button',name='生成采购草稿',exact=True)).to_be_disabled()
    progress.get_by_text(receipt['number']+' · 查看入库与付款',exact=True).click()
    expect(note.get_by_role('button',name='反审核',exact=True)).to_be_enabled()
    print('PASS order history opens the same posted receipt, prevents duplicate receiving')
    approve_note('反审核')
    expect(note.get_by_role('button',name='审核',exact=True)).to_be_enabled()
    suite.unchanged()
    assert sql(suite.state,'SELECT SUM(handle)=0 FROM bor_info WHERE pid='+literal(merged['id']))=='1'
    assert not errors, errors
    print('PASS browser: link and choose, align, split, submit one, withdraw, resubmit, filter, review')


def run_browser(suite):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport=dict(width=1280, height=900))
        try:
            browser_flow(page, suite)
        except Exception:
            print('UI errors:',page.locator('.el-alert--error:visible,.el-message--error:visible').all_inner_texts()[-3:])
            print('Last page:', urlsplit(page.url).path, 'buttons:', page.locator('button:visible').all_inner_texts()[-10:])
            raise
        finally:
            browser.close()


if __name__ == '__main__':
    import sys
    suite = SubmissionSuite(read_state())
    if '--browser' in sys.argv:
        run_browser(suite)
    else:
        suite.unified()
        suite.lifecycle()
        suite.rollback_and_roles()
