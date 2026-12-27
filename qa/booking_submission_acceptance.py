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

    def targeted_payment(self):
        # One order, two receipts from the same supplier. Pay only the newer receipt.
        ReceiveSuite.setup(self)
        first=self.create_receipt(self.receive_body(1))
        second=self.create_receipt(dict(self.receive_body(1),time='2026-11-16'))
        def pay(method,path,body=None):
            return self.request(method,'/payment-order/'+path,body,'payment')
        def request(amount):
            return dict(number='QA-PAY-'+uuid4().hex[:16],time='2026-11-17',supplier=self.supplier,
                        file='[]',infoList=[dict(account=self.account,money=amount,settle='',data1='')])
        create='for-purchase/'+second
        assert pay('GET','purchase-source?id='+second)['code']!=10000
        # Exercise a legacy approval flag on this suite's disposable unposted draft.
        def receipt_status():
            return self.request('GET','/purchase-note/document/'+second,service='purchase')['data']['header']
        sql(self.state,'UPDATE buy SET examine=1 WHERE id='+literal(second))
        try:
            header=receipt_status()
            assert header['postingConfirmed'] is False and '缺少入账凭据' in header['paymentRestriction']
            assert pay('GET','purchase-source?id='+second)['code']!=10000
        finally:
            sql(self.state,'UPDATE buy SET examine=0 WHERE id='+literal(second))
        assert self.check([first,second])['code']==10000
        assert self.post([first,second])['code']==10000
        header=receipt_status()
        assert header['postingConfirmed'] is True and not header.get('paymentRestriction')
        assert self.balance('supplier',self.supplier)==226 and self.inventory()==2
        source=pay('GET','purchase-source?id='+second)
        assert source['code']==10000,source.get('message')
        assert source['data']['remaining']==113
        for invalid in [request(114),dict(request(10),time='2026-11-15')]:
            assert pay('POST',create,invalid)['code']!=10000
            assert sql(self.state,'SELECT COUNT(*) FROM omy WHERE number='+literal(invalid['number']))=='0'
        with ThreadPoolExecutor(2) as pool:
            responses=list(pool.map(lambda x: pay('POST',create,x),[request(60),request(60)]))
        success,=[r for r in responses if r['code']==10000]
        pid=success['data']
        assert pay('GET','purchase-source?id='+second)['data']['pending']==pid
        draft=pay('GET','document/'+pid)['data']
        assert draft['header']['purchaseTarget']==second
        assert pay('PUT','document/'+pid,dict(version=draft['version'],time='2026-11-15'))['code']!=10000
        plan=pay('GET','settlement-preview?id='+pid)['data']
        target,=plan['allocations']
        assert plan['source']=='purchase' and target['id']==second and target['money']==60
        command=dict(id=pid,status=1,version=plan['version'],allocations=[target])
        # Get a valid version for the older document through an ordinary supplier payment.
        standard=pay('POST','add',request(60))['data']
        ordinary=pay('GET','settlement-preview?id='+standard)['data']['allocations']
        assert ordinary[0]['id']==first
        assert pay('POST','settle',dict(command,allocations=ordinary))['code']!=10000
        assert self.balance('account',self.account)==100 and self.balance('supplier',self.supplier)==226
        assert pay('POST','settle',command)['code']==10000
        assert self.balance('account',self.account)==40 and self.balance('supplier',self.supplier)==166
        assert pay('GET','purchase-source?id='+first)['data']['remaining']==113
        assert pay('GET','purchase-source?id='+second)['data']['remaining']==53
        assert self.post([second],0)['code']!=10000 and self.inventory()==2
        posted=pay('GET','document/'+pid)['data']
        assert pay('POST','settle',dict(id=pid,version=posted['version'],status=0))['code']==10000
        assert self.balance('account',self.account)==100 and self.balance('supplier',self.supplier)==226
        assert self.post([second],0)['code']==10000 and self.inventory()==1
        assert pay('GET','settlement-preview?id='+pid)['code']!=10000
        assert self.post([first],0)['code']==10000
        self.unchanged()
        print('PASS two receipts, concurrent targeted draft, wrong allocation blocked, partial payment, reverse payment before stock')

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
        assert order['number']==body['number'] and order['canAudit'] is True
        assert self.split(dict(self.body(),number=body['number']))['code']!=10000 and self.count(body)==1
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

    def batch_actions(self):
        self.setup()
        body=self.body()
        orders=self.split(body)['data']
        assert [o['number'] for o in orders]==[body['number']+'-001',body['number']+'-002']
        assert self.split(dict(body,rows=body['rows'][:1]))['code']!=10000 and self.count(body)==2
        command=[dict(id=o['id'],version=o['version']) for o in orders]
        for invalid in [[],[command[0]]*2,[command[0],dict(command[1],version='0'*64)]]:
            assert self.call('POST','submit-batch',invalid)['code']!=10000
            assert not self.select(body['number'],'待审核')
        result=self.call('POST','submit-batch',command)
        assert result['code']==10000,result.get('message')
        versions={key:value['version'] for key,value in result['data'].items() if value['submitted']}
        ids=[o['id'] for o in orders]
        assert set(versions)==set(ids) and len(self.select(body['number'],'待审核'))==2
        assert self.call('POST','submit-batch',command)['code']!=10000
        assert self.audit(ids,versions=versions)['code']==10000
        assert len(self.select(body['number'],'已审核'))==2
        self.unchanged()
        print('PASS one number per supplier, cross-shape replay blocked, atomic submit rollback and approval without stock or payable')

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
                assert own['canAudit'] is False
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


def direct_purchase(page, suite, goods, supplier, warehouse):
    """Open a receipt without an order, stop before checking it, then remove just this draft."""
    from navigation_browser_acceptance import ROOT
    from playwright.sync_api import expect

    writes = []
    def observe(request):
        if urlsplit(request.url).path.endswith('/purchase-note/add'):
            writes.append(request.method)
    page.on('request', observe)
    with page.expect_response('**/purchase-order/supply/eligible*') as eligible:
        page.goto(ROOT + '/purchase-order', wait_until='domcontentloaded')
    assert eligible.value.json()['code'] == 10000

    def choose(selector, name):
        field = page.locator(selector)
        field.locator('input').click()
        field.locator('input').fill(name)
        page.locator('.el-select-dropdown__item:visible').filter(has_text=name).first.click()
        expect(field).to_contain_text(name)

    choose('.supplier-input', supplier)
    number = page.locator('.number-input input').input_value().strip()
    assert number, 'Missing generated receipt number'
    def pick_product(name):
        search = page.get_by_placeholder('名称 / 编号 / 条码')
        search.fill(name)
        search.press('Enter')
        page.locator('.el-table__row:visible').filter(has_text=name).first.locator('.el-checkbox').first.click()
        page.get_by_text('确认选择（1）', exact=True).click()
    page.locator('.order-items-empty button').click()
    pick_product(goods+'A')
    rows = page.locator('.table-wrapper .receipt-line:visible')
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text(goods+'A')
    save = page.locator('.entry-next button').filter(has_text='保存草稿并去核对')
    owned = ('supplier=' + literal(suite.supplier) + ' AND number=' + literal(number)
             + ' AND `user`=' + literal(suite.actor) + ' AND frame=' + literal(suite.state['frame_id']))
    def draft_ids():
        return sql(suite.state, 'SELECT id FROM buy WHERE ' + owned + ' AND examine=0 AND `check`=0').splitlines()
    assert not draft_ids()
    try:
        expect(save).to_be_enabled()
        save.click()
        bad = page.locator('.field-error').first
        expect(bad).to_be_visible()
        expect(bad).to_have_attribute('aria-describedby', 'receipt-warehouse-0')
        expect(bad.locator('#receipt-warehouse-0')).to_contain_text('仓库')
        page.wait_for_function('''() => {
            const field = document.querySelector('.field-error')
            if (!field || !field.contains(document.activeElement)) return false
            const rect = field.getBoundingClientRect()
            return rect.top >= 0 && rect.bottom <= document.querySelector('.entry-next').getBoundingClientRect().top + 1
        }''')
        assert not writes and not draft_ids(), 'A missing warehouse must block saving'
        page.keyboard.press('Escape')
        page.locator('.goods-toolbar').get_by_role('button', name='添加商品', exact=True).click()
        pick_product(goods+'B')
        expect(rows).to_have_count(2)
        # Even in large warehouses, don't mount a full copy of the directory for each line.
        warehouse_controls = page.locator('.goods-toolbar .batch-warehouse input, .receipt-line .warehouse input')
        expect(warehouse_controls).to_have_count(3)
        for control in warehouse_controls.all():
            control.click()
            menu = page.locator('[id="' + control.get_attribute('aria-controls') + '"]')
            expect(menu).to_be_visible()
            assert 0 < menu.get_by_role('option').count() < 100
            control.press('Escape')
        choose('.goods-toolbar .batch-warehouse', warehouse)
        expect(rows).to_contain_text([warehouse, warehouse])
        expect(page.locator('.field-error')).to_have_count(0)
        rows.filter(has_text=goods+'B').get_by_role('button', name='移除', exact=True).click()
        expect(rows).to_have_count(1)
        expect(rows).to_contain_text(goods+'A')
        page.reload(wait_until='domcontentloaded')
        expect(rows).to_have_count(1)
        expect(rows).to_contain_text(goods+'A')
        expect(rows).to_contain_text(warehouse)
        extras = page.locator('.receipt-extras')
        extras.locator('button').first.click()
        expect(extras.get_by_placeholder('请输入实付金额')).to_be_visible()
        extras.locator('button').first.click()
        expect(extras.get_by_placeholder('请输入实付金额')).to_be_hidden()
        with page.expect_response('**/purchase-note/add*') as created:
            save.click()
        result = created.value.json()
        assert result['code'] == 10000 and result['data'], result.get('message')
        identifier = str(result['data'])
        note = page.locator('.po-detail-dialog:visible')
        expect(note).to_have_attribute('data-receipt-id', identifier)
        assert number in note.locator('input').evaluate_all('(els) => els.map(e => e.value)')
        assert page.url == ROOT + '/purchase-order'
        expect(page.locator('.sidebar-menu').first).to_be_visible()
        expect(note.get_by_role('button', name='核对', exact=True)).to_be_enabled()
        expect(note.locator('.el-alert--error')).to_have_count(0)
        assert writes == ['POST'] and draft_ids() == [identifier]
        pid = literal(identifier)
        assert sql(suite.state, "SELECT COUNT(*) FROM buy WHERE id=" + pid +
                   " AND COALESCE(source,'0') IN ('','0') AND money=0 AND total=100 AND actual=100") == '1'
        assert sql(suite.state, 'SELECT COUNT(*) FROM buy_info WHERE pid=' + pid) == '1'
        assert sql(suite.state, 'SELECT COUNT(*) FROM buy_info WHERE pid=' + pid +
                   ' AND goods=' + literal(suite.goods) + ' AND warehouse=' + literal(suite.warehouse) +
                   ' AND nums=1 AND price=100 AND total=100 AND tpt=100') == '1'
        suite.unchanged()
    finally:
        # Only this fresh QA supplier, generated number, actor and frame, and only unverified drafts.
        for draft in draft_ids():
            deleted = suite.request('POST', '/purchase-note/delete', [draft], service='purchase')
            assert deleted.get('code') == 10000, deleted.get('message')
            assert sql(suite.state, 'SELECT COUNT(*) FROM buy WHERE id=' + literal(draft)) == '0'
            assert sql(suite.state, 'SELECT COUNT(*) FROM buy_info WHERE pid=' + literal(draft)) == '0'
        suite.unchanged()
    print('PASS direct receipt: required warehouse focus, batch selection, one line, exact review link, DB and cleanup')


def browser_flow(page, suite, direct=False):
    from navigation_browser_acceptance import ROOT, sign_in
    from playwright.sync_api import expect

    suite.setup()
    suffix = uuid4().hex[:9]
    second = uuid4().hex
    goods = 'QA-G-' + suffix
    supplier = 'QA-S-' + suffix
    warehouse = 'QA-W-' + suffix
    other_id, other_name = uuid4().hex, 'QA-X-' + suffix
    sql(suite.state, 'INSERT INTO warehouse(id,name,number,frame) VALUES(' +
        ','.join(literal(x) for x in [other_id, other_name, 'QW'+other_id[:16], suite.state['frame_id']]) + ');')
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
        if path.startswith('/api/payment-order/'):
            reply=suite.request(req.method,req.url[len(ROOT+'/api'):],req.post_data_json if req.post_data else None,'payment')
            if reply.get('code')!=10000:
                print('Rejected',path,reply.get('code'),reply.get('message'))
            return route.fulfill(json=reply)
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
    if direct:
        direct_purchase(page, suite, goods, supplier+'A', warehouse)
        assert not errors, errors
        return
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
    # Capture actual attempts. An invalid order must never reach the split API.
    writes = []
    def record_split(request):
        if urlsplit(request.url).path.endswith('/purchase-order/split'):
            writes.append(request.method)
    page.reload(wait_until='domcontentloaded')
    expect(first).to_be_visible()
    expect(other).to_be_visible()
    page.on('request', record_split)
    def expect_location():
        bad = entry.locator('.field-error').first
        expect(bad).to_be_visible()
        page.wait_for_function('''() => {
            const field = document.querySelector('.purchase-entry .field-error')
            if (!field || !field.contains(document.activeElement)) return false
            const rect = field.getBoundingClientRect()
            const content = field.closest('.routerPage').getBoundingClientRect()
            const footer = document.querySelector('.purchase-entry .checkout').getBoundingClientRect()
            return rect.top >= content.top - 1 && rect.bottom <= Math.min(innerHeight, footer.top) + 1
        }''')
        assert not writes
        expect(page.locator('.el-message-box:visible')).to_have_count(0)
    page.set_viewport_size(dict(width=390,height=844))
    entry.get_by_role('button',name='保存并提交审批',exact=True).click()
    expect(entry.locator('.warehouse.field-error')).to_have_count(2)
    expect(other.locator('.supplier.field-error')).to_contain_text('请先关联供货商')
    expect_location()
    assert entry.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    page.keyboard.press('Escape')
    arrival = entry.get_by_placeholder('请选择预计到货日期')
    arrival.fill('')
    arrival.press('Enter')
    page.keyboard.press('Escape')
    entry.get_by_role('button',name='保存草稿',exact=True).click()
    expect_location()
    expect(arrival).to_be_focused()
    expect(entry.locator('#booking-arrivalDate')).to_be_visible()
    expect(page.locator('.el-picker-panel:visible')).to_have_count(0)
    arrival.click()
    page.locator('.el-picker-panel:visible .today').first.click()
    expect(entry.locator('#booking-arrivalDate')).to_have_count(0)
    entry.locator('.locate-error').click()
    expect_location()
    page.keyboard.press('Escape')
    other.get_by_text('＋ 选择或关联供货商').click()
    page.get_by_placeholder('按供应商名称或编号搜索').fill(supplier+'B')
    with page.expect_response('**/purchase-order/supply/catalog') as refreshed:
        page.locator('.el-table__row:visible').filter(has_text=supplier+'B').get_by_text('启用并选用').click()
    assert refreshed.value.json()['code']==10000
    expect(other.locator('.supplier')).to_contain_text(supplier+'B')
    assert sql(suite.state, 'SELECT supplier FROM psi_goods_supplier WHERE goods='+literal(second)+' AND enabled=1') == suite.other
    default = entry.locator('.entry-header .bulk-warehouse')
    def choose_warehouse(field, name):
        field.locator('input').fill(name)
        page.locator('.el-select-dropdown__item:visible').filter(has_text=name).first.click()
        expect(field).to_contain_text(name)
    choose_warehouse(first.locator('.warehouse'), warehouse)
    expect(default).to_contain_text(warehouse)
    expect(other.locator('.warehouse')).to_contain_text(warehouse)
    expect(entry.locator('.field-error')).to_have_count(0)
    qty = other.get_by_role('spinbutton',name='数量')
    original_quantity = qty.input_value()
    qty.fill('0')
    entry.get_by_role('button',name='保存草稿',exact=True).click()
    expect(other.locator('.quantity.field-error')).to_contain_text('数量必须大于 0')
    expect_location()
    expect(qty).to_be_focused()
    qty.fill(original_quantity)
    qty.press('Tab')
    expect(entry.locator('.field-error')).to_have_count(0)
    assert not writes
    page.remove_listener('request', record_split)
    print('PASS missing supplier, missing warehouses and zero quantity marked and focused without writes')
    for width in (1280, 1920):
        page.set_viewport_size(dict(width=width, height=960))
        page.wait_for_timeout(300)
        for row in (first, other):
            assert row.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            supplier_y, warehouse_y = [row.locator('.'+field+' .el-select__wrapper').bounding_box()['y']
                                       for field in ('supplier', 'warehouse')]
            assert abs(supplier_y - warehouse_y) < 2
    number_input = entry.locator('.entry-header input[readonly][title]').first
    master = number_input.input_value()
    with page.expect_response('**/purchase-order/split') as saved:
        entry.get_by_text('保存草稿',exact=True).click()
    orders = saved.value.json()['data']
    assert [order['number'] for order in orders]==[master+'-001',master+'-002']
    rows = entry.locator('.saved-row')
    expect(rows).to_have_count(2)
    expect(entry.locator('.entry-header')).to_have_count(0)
    expect(entry.locator('h3')).to_contain_text(master)
    for width in (390,1280):
        page.set_viewport_size(dict(width=width,height=900))
        page.wait_for_timeout(250)
        assert entry.evaluate('el => el.scrollWidth <= el.clientWidth + 1'),width
    entry.get_by_role('button',name='批量提交审批（2 张）').click()
    with page.expect_response('**/purchase-order/submit-batch') as batch:
        page.locator('.el-message-box:visible').get_by_role('button',name='确认提交审批').click()
    assert batch.value.json()['code']==10000
    expect(entry.get_by_role('button',name='批量审核（2 张）')).to_be_enabled()
    assert len(suite.select(master,'待审核'))==2
    selected = rows.filter(has_text=supplier+'B')
    untouched = rows.filter(has_text=supplier+'A')
    def confirm(row, action):
        row.get_by_role('button', name=action, exact=True).click()
        page.locator('.el-message-box:visible').get_by_role('button', name=action, exact=True).click()
    audit=entry.get_by_role('button',name='批量审核（2 张）')
    page.route('**/purchase-order/audit',lambda route:route.fulfill(status=429,
               headers={'Retry-After':'2'},json={'message':'Test rate limit'}),times=1)
    audit.click()
    with page.expect_response('**/purchase-order/audit') as rejected:
        page.locator('.el-message-box:visible').get_by_role('button',name='确认审核').click()
    assert rejected.value.status==429
    expect(entry.locator('.review-throttle')).to_contain_text('批量审核请求未受理')
    expect(audit).to_be_disabled()
    expect(audit).to_be_enabled()
    assert len(suite.select(master,'待审核'))==2
    print('PASS 429 leaves both submitted orders pending without replay')
    audit.click()
    with page.expect_response('**/purchase-order/audit') as approved:
        page.locator('.el-message-box:visible').get_by_role('button',name='确认审核').click()
    assert approved.value.json()['code']==10000
    expect(rows.get_by_text('收货及入库进度',exact=True)).to_have_count(2)
    assert len(suite.select(master,'已审核'))==2
    suite.unchanged()
    selected.get_by_text('收货及入库进度',exact=True).click()
    receiving=page.locator('.receiving-panel:visible')
    expect(receiving).to_contain_text(supplier+'B')
    expect(page.locator('.sidebar-menu').first).to_be_visible()
    expect(page.locator('.el-dialog:visible')).to_have_count(0)
    expect(receiving).to_contain_text(goods+'B')
    with page.expect_response('**/purchase-order/receive') as draft:
        receiving.get_by_role('button',name='生成采购草稿',exact=True).click()
    receipt_b=draft.value.json()['data']
    assert receipt_b['source']==next(o['id'] for o in orders if o['supplier']==suite.other)
    expect(selected).to_contain_text(receipt_b['number'])
    expect(selected.get_by_text('打开采购单',exact=True)).to_be_enabled()
    expect(untouched.get_by_text('打开采购单',exact=True)).to_have_count(0)
    original_url = page.url
    original_tabs = page.locator('.el-tabs__header .el-tabs__item').count()
    selected.get_by_role('button', name='打开采购单', exact=True).click()
    panel = page.locator('.po-detail-dialog:visible')
    expect(panel.get_by_role('button', name='核对', exact=True)).to_be_enabled()
    expect(panel.locator('.toolbar .el-form-item').filter(has_text='单据编号').locator('input')).to_have_value(receipt_b['number'])
    expect(panel).to_contain_text(supplier+'B')
    expect(panel).to_contain_text(goods+'B')
    assert page.url == original_url and page.locator('.el-tabs__header .el-tabs__item').count() == original_tabs
    expect(page.locator('.el-dialog.is-fullscreen:visible')).to_have_count(0)
    sidebar = page.locator('.sidebar-menu:visible')
    expect(sidebar).to_be_visible()
    assert sidebar.bounding_box()['x'] + sidebar.bounding_box()['width'] <= panel.bounding_box()['x'] + 1
    sidebar.get_by_text('采购管理', exact=True).click(trial=True)
    panel.get_by_role('button', name='返回采购订单', exact=True).click()
    expect(rows).to_have_count(2)
    expect(selected).to_contain_text(receipt_b['number'])
    expect(untouched.get_by_text('打开采购单',exact=True)).to_have_count(0)
    print('PASS original tab, usable sidebar, correct supplier receipt and return to both orders')
    suite.unchanged()
    entry.get_by_text('新建下一单',exact=True).click()
    expect(rows).to_have_count(0)
    assert number_input.input_value() and number_input.input_value()!=master
    print('PASS visible master number, two suppliers, one batch submit and approval, B only receipt, explicit fresh entry')

    expect(default).not_to_contain_text(warehouse)
    choose_warehouse(default, warehouse)
    entry.get_by_text('添加商品',exact=True).click()
    search.fill(goods)
    search.press('Enter')
    for letter in 'AB':
        page.locator('.el-table__row:visible').filter(has_text=goods+letter).first.locator('.el-checkbox').first.click()
    page.get_by_text('确认选择（2）').click()
    for line in (first, other):
        expect(line.locator('.warehouse')).to_contain_text(warehouse)
    print('PASS first line sets the order, new order clears it, preselection fills both lines')
    entry.get_by_role('button',name='保存并提交审批',exact=True).click()
    with page.expect_response('**/purchase-order/split') as sent_again:
        page.locator('.el-message-box:visible').get_by_role('button',name='确认提交',exact=True).click()
    orders=sent_again.value.json()['data']
    assert len(orders)==2
    confirm(untouched, '撤回提交')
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
    expect(report.locator('.el-table__row')).to_have_count(2)
    for line in report.locator('.el-table__row').all():
        line.locator('.el-checkbox').first.click()
    expect(report.locator('.selected-actions')).to_contain_text('已选 2 张订单')
    report.get_by_role('button',name='批量审核',exact=True).click()
    page.locator('.el-message-box:visible').get_by_role('button',name='返回核对').click()
    assert len(suite.select(number[:-4],'待审核'))==1
    confirm(other_row, '提交审批')
    expect(other_row).to_contain_text('待审核')
    confirm(other_row, '撤回提交')
    expect(other_row).to_contain_text('未审核')
    other_row.get_by_text('详情', exact=True).click()
    draft=page.locator('.pb-detail-dialog:visible')
    expect(draft.locator('.draft-warehouse')).to_contain_text(warehouse)
    draft.get_by_role('button', name='更换统一仓库').click()
    selector=page.locator('.warehouse-search-container:visible')
    selector.get_by_placeholder('输入名称或编号筛选').fill(other_name)
    selector.get_by_placeholder('输入名称或编号筛选').press('Enter')
    selector.locator('.el-table__row').filter(has_text=other_name).first.click()
    expect(draft.locator('.draft-warehouse')).to_contain_text(other_name)
    with page.expect_response('**/purchase-order/update') as edited:
        draft.get_by_role('button', name='保存', exact=True).click()
    assert edited.value.json()['code']==10000
    expect(draft).to_have_count(0)
    draft_id=next(item['id'] for item in orders if item['number']==other_number)
    assert sql(suite.state,'SELECT warehouse FROM bor_info WHERE pid='+literal(draft_id))==other_id
    suite.unchanged()
    print('PASS draft reopened and changed warehouse without moving stock')
    report.get_by_text('更多筛选', exact=True).click()
    form = page.locator('.searchFrom:visible')
    form.locator('.el-form-item').filter(has_text='审核状态').locator('.el-select').click()
    page.locator('.el-select-dropdown__item:visible').get_by_text('待审核', exact=True).click()
    form.get_by_role('button', name='搜索', exact=True).click()
    results = report.locator('.table-section .el-table__row')
    expect(results).to_have_count(1)
    row = results.filter(has_text=number)
    row.get_by_text('查看并审核').click()
    dialog = page.locator('.pb-detail-dialog:visible')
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
    choose_warehouse(default, warehouse)
    choose_warehouse(other.locator('.warehouse'), other_name)
    entry.get_by_role('button', name='全部改用此仓').click()
    for line in [first,other]:
        expect(line.locator('.warehouse')).to_contain_text(warehouse)
    choose_warehouse(other.locator('.warehouse'), other_name)
    expect(default).to_contain_text(warehouse)
    expect(first.locator('.warehouse')).to_contain_text(warehouse)
    submit=entry.get_by_role('button',name='保存并提交审批',exact=True)
    expect(submit).to_be_enabled()
    for width in [1280, 390, 1600]:
        page.set_viewport_size(dict(width=width,height=900))
        page.wait_for_timeout(250)
        assert entry.evaluate('el => el.scrollWidth <= el.clientWidth + 1'),width
    expected=number_input.input_value()
    submit.click()
    expect(box).to_contain_text(expected)
    expect(box).to_contain_text('生成 1 张采购订单')
    for name in (warehouse, other_name):
        expect(box).to_contain_text(name+' 1 行')
    box.get_by_role('button',name='返回核对').click()
    expect(entry.locator('.line')).to_have_count(2)
    submit.click()
    with page.expect_response('**/purchase-order/split') as sent:
        box.get_by_role('button',name='确认提交',exact=True).click()
    response=sent.value.json()
    assert response['code']==10000,response.get('message')
    merged,=response['data']
    assert merged['submitted'] and merged['lineCount']==2 and merged['supplier']==suite.supplier
    assert merged['number']==expected
    expect(entry.locator('.entry-header')).to_have_count(0)
    expect(entry.locator('h3')).to_contain_text(expected)
    expect(entry.get_by_role('button',name='审核本单')).to_be_enabled()
    expect(rows).to_contain_text(goods+'A')
    expect(rows).to_contain_text(goods+'B')
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text('待审核')
    def check_warehouses(table, pid):
        for product, target in [(suite.goods, suite.warehouse), (second, other_id)]:
            assert sql(suite.state, 'SELECT warehouse FROM '+table+' WHERE pid='+literal(pid)+' AND goods='+literal(product))==target
    check_warehouses('bor_info', merged['id'])
    assert suite.select(merged['number'],'待审核')[0]['id']==merged['id']
    confirm(rows,'撤回提交')
    expect(rows).to_contain_text('提交审批')
    print('PASS one supplier, bulk warehouse, reset and single-line override, two warehouses in one order, withdrawal')
    suite.unchanged()
    confirm(rows, '提交审批')
    expect(rows).to_contain_text('待审核')
    original_url = page.url
    rows.get_by_text('查看本单',exact=True).click()
    booking=page.locator('.pb-detail-dialog:visible')
    expect(booking).to_contain_text('待审核')
    assert page.url == original_url
    expect(booking.locator('.draft-warehouse')).to_have_count(0)
    booking.get_by_role('button',name='审核',exact=True).click()
    booking.get_by_text('收货及入库进度',exact=True).click()
    progress=page.locator('.receiving-panel:visible')
    with page.expect_response('**/purchase-order/receive') as generated:
        progress.get_by_role('button',name='生成采购草稿',exact=True).click()
    result=generated.value.json()
    assert result['code']==10000,result.get('message')
    receipt=result['data']
    assert receipt['source']==merged['id'] and receipt['lineCount']==2
    check_warehouses('buy_info', receipt['id'])
    note=page.locator('.po-detail-dialog:visible')
    def approve_note(action):
        note.get_by_role('button', name=action, exact=True).click()
        page.locator('.el-message-box:visible .el-button--primary').click()
    expect(note.locator('.el-alert--error')).to_have_count(0)
    approve_note('核对')
    assert page.url == original_url
    expect(note.get_by_role('button',name='反核对',exact=True)).to_be_enabled()
    suite.unchanged()
    approve_note('审核')
    expect(note.get_by_role('button',name='反审核',exact=True)).to_be_enabled()
    from decimal import Decimal
    amount=Decimal(str(receipt['actual']))
    assert amount==175 and suite.inventory()==1 and suite.balance('supplier',suite.supplier)==amount
    def other_inventory():
        return Decimal(sql(suite.state, 'SELECT COALESCE(SUM(nums),0) FROM room WHERE goods='+literal(second)+' AND warehouse='+literal(other_id)))
    assert other_inventory()==1
    assert sql(suite.state,'SELECT SUM(handle)=2 FROM bor_info WHERE pid='+literal(merged['id']))=='1'
    assert suite.balance('account',suite.account)==100
    print('PASS specific order opens, both lines received, check precedes posting, stock and payable recorded')
    note.get_by_role('button', name='返回采购订单', exact=True).click()
    expect(booking).to_be_visible()
    expect(booking.locator('.receiving-summary')).to_contain_text('未入库 0')
    expect(booking.locator('.trade-progress .complete')).to_have_count(4)
    booking.get_by_text('收货及入库进度',exact=True).click()
    expect(progress).to_contain_text('全部商品已收货入库')
    expect(progress.get_by_role('button',name='生成采购草稿',exact=True)).to_be_disabled()
    progress.get_by_text(receipt['number']+' · 查看入库与付款',exact=True).click()
    expect(note.get_by_role('button',name='反审核',exact=True)).to_be_enabled()
    print('PASS order history opens the same posted receipt, prevents duplicate receiving')
    account=uuid4().hex
    accountName='QA-PAY-'+suffix
    sql(suite.state,'INSERT INTO account(id,name,number,frame,time,initial,balance) VALUES('+
        ','.join(literal(v) for v in [account,accountName,'QA'+account[:16],suite.state['frame_id'],'2026-11-15',500,500])+');')
    note.get_by_role('button', name='按本单付款').click()
    payment=page.locator('.payment-editor:visible')
    expect(payment).to_be_visible()
    expect(page.locator('.sidebar-menu').first).to_be_visible()
    assert page.url == original_url
    expect(payment).to_contain_text(receipt['number'])
    expect(payment).to_contain_text('175.0000')
    account_field=payment.locator('.el-table .el-select input:visible').first
    account_field.click()
    account_field.fill(accountName)
    page.locator('.el-select-dropdown__item:visible').filter(has_text=accountName).first.click()
    with page.expect_response('**/payment-order/for-purchase/*') as created:
        payment.get_by_role('button',name='保存付款草稿').click()
    result=created.value.json()
    assert result['code']==10000,result.get('message')
    pay_id=result['data']
    review=payment.get_by_role('button',name='核对结算方案',exact=True)
    expect(review).to_be_enabled()
    assert suite.balance('account',account)==500
    expect(payment).to_have_attribute('data-payment-id', str(pay_id))
    assert page.url == original_url
    payment.get_by_role('button',name='返回采购单',exact=True).click()
    expect(note).to_be_visible()
    note.get_by_role('button',name='按本单付款').click()
    expect(payment).to_have_attribute('data-payment-id', str(pay_id))
    expect(payment).to_contain_text(receipt['number'])
    review.click()
    def settle(action):
        payment.get_by_role('button',name=action,exact=True).click()
        with page.expect_response('**/payment-order/settle') as command:
            page.locator('.el-message-box:visible .el-button--primary').click()
        reply=command.value.json()
        assert reply['code']==10000,reply.get('message')
    settle('确认付款并核销')
    expect(payment.get_by_role('button',name='反审核并撤销本次付款')).to_be_enabled()
    back=payment.get_by_role('button',name='返回采购单')
    expect(back).to_be_enabled()
    assert suite.balance('supplier',suite.supplier)==0 and suite.balance('account',account)==325
    assert sql(suite.state,"SELECT COUNT(*) FROM buy_bill WHERE type='omy' AND pid="+literal(receipt['id'])+" AND source="+literal(pay_id)+" AND money=175")=='1'
    back.click()
    expect(note).to_contain_text('本单已结清')
    expect(note.locator('.trade-progress .complete')).to_have_count(4)
    expect(note.get_by_role('button',name='按本单付款')).to_have_count(0)
    expect(note.get_by_role('button',name='反审核',exact=True)).to_be_disabled()
    assert suite.inventory()==1
    print('PASS bound payment after reopening in place, 175 posted only to this receipt, returned to settled receipt')
    note.get_by_text('查看付款单',exact=False).first.click()
    settle('反审核并撤销本次付款')
    expect(review).to_be_enabled()
    expect(back).to_be_enabled()
    assert suite.balance('supplier',suite.supplier)==amount and suite.balance('account',account)==500
    back.click()
    expect(note).to_contain_text('本单待付 175.0000')
    note.get_by_role('button',name='按本单付款').click()
    expect(review).to_be_enabled()
    expect(payment).to_have_attribute('data-payment-id', str(pay_id))
    assert page.url == original_url
    back.click()
    expect(note).to_contain_text('本单待付 175.0000')
    print('PASS reversing payment restores cash, payable and reopens the same unpaid draft')
    approve_note('反审核')
    expect(note.get_by_role('button',name='审核',exact=True)).to_be_enabled()
    suite.unchanged()
    assert sql(suite.state,'SELECT SUM(handle)=0 FROM bor_info WHERE pid='+literal(merged['id']))=='1'
    assert other_inventory()==0
    print('PASS two warehouse allocations on receipt, both posted and reversed')
    page.goto(ROOT+'/payment-order?payment='+str(pay_id), wait_until='domcontentloaded')
    expect(payment).to_have_attribute('data-payment-id', str(pay_id))
    page.reload(wait_until='domcontentloaded')
    expect(payment).to_have_attribute('data-payment-id', str(pay_id))
    expect(payment).to_contain_text(receipt['number'])
    assert not errors, errors
    print('PASS browser: link and choose, align, split, submit one, withdraw, resubmit, filter, review')


def run_browser(suite, direct=False):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport=dict(width=1280, height=900))
        try:
            browser_flow(page, suite, direct)
        except Exception:
            print('UI errors:',page.locator('.el-alert--error:visible,.el-message--error:visible').all_inner_texts()[-3:])
            print('Last page:', urlsplit(page.url).path, 'buttons:', page.locator('button:visible').all_inner_texts()[-10:])
            raise
        finally:
            browser.close()


if __name__ == '__main__':
    import sys
    suite = SubmissionSuite(read_state())
    if '--payment' in sys.argv:
        suite.targeted_payment()
    elif '--direct-browser' in sys.argv:
        run_browser(suite, direct=True)
    elif '--browser' in sys.argv:
        run_browser(suite)
    else:
        suite.unified()
        suite.batch_actions()
        suite.lifecycle()
        suite.rollback_and_roles()
