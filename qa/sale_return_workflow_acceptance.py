"""Exercise the real sales return editor against dedicated QA APIs, never the local business DB."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from urllib.parse import urlencode, urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from acceptance import literal, read_state, sql
from navigation_browser_acceptance import ROOT, sign_in
from sale_return_posting_acceptance import SaleReturnPostingSuite


def prepare(s):
    s.fixture()
    original, other = s.goods, uuid4().hex
    sql(s.state, 'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES(' +
        ','.join(literal(v) for v in [other, 'QA Second Product', 'qa', 'QA'+other[:16], '0', 'unit', 2, 25, 0, 0, '{}']) + ');')
    s.goods = other
    inbound, _ = s.create_inbound(5)
    s.audit(inbound, 1)
    s.goods = original
    local = datetime.now(timezone(timedelta(hours=8))).replace(microsecond=0)
    sold_at = local - timedelta(minutes=3)
    if sold_at.hour == 0 and sold_at.minute < 5:
        sold_at -= timedelta(minutes=10)
    body = s.body()
    body.update(money=50, account=s.account, time=int(sold_at.timestamp()*1000))
    body['items'][0].update(discount=1)
    body['items'].append(dict(body['items'][0], goods=other, price=25, tax=0, nums=1))
    sale = s.post_source(body)
    assert s.inventory() == 8 and s.balance('customer', s.customer) == 201
    assert s.balance('account', s.account) == 150

    def listed(only=True):
        query = urlencode(dict(number=body['number'], onlyAvailable=str(only).lower()))
        return s.sale('GET', '/sale/return/sources?' + query)['rows']
    row, = listed()
    assert row['id'] == sale and row['returnState'] == 'available' and row['customerName']
    assert row['timeText'] == sold_at.strftime('%Y-%m-%d %H:%M:%S')
    draft = s.return_body(sale)
    draft.update(time=(sold_at - timedelta(seconds=1)).strftime('%Y-%m-%d %H:%M:%S'))
    assert s.add_return(draft)['code'] != 10000 and not s.count_return(draft['number'])
    assert listed()[0]['returnCount'] == 0
    print('PASS current sales and same-day return one second before sale blocked before reservation')
    return sale, body['number'], listed


def run(page, s, sale, number, listed):
    errors, reads = [], []
    page.on('pageerror', lambda error: errors.append(str(error)[:110]))

    def isolated(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(ROOT+'/'):
            return route.abort()
        if path.startswith('/api/sale/'):
            if request.method == 'GET':
                reads.append(path)
            result = s.request(request.method, request.url[len(ROOT+'/api'):],
                               request.post_data_json if request.post_data else None, 'sale')
            if result['code'] != 10000:
                print('Rejected', path, result.get('message'))
            return route.fulfill(json=result)
        if request.method not in ('GET', 'HEAD') and path != '/api/login/auth-login':
            return route.abort()
        route.continue_()

    page.set_default_timeout(14000)
    page.route('**/*', isolated)
    page.goto(ROOT+'/login', wait_until='domcontentloaded')
    sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()
    list_url = ROOT + '/sales-return'
    page.goto(list_url, wait_until='domcontentloaded')
    workspace = page.locator('.return-workspace')
    editor = page.locator('.routerPage .sales-return-panel:visible')
    original = page.locator('.routerPage .sales-order-detail:visible')
    preview = page.locator('.routerPage .sale-return-preview:visible')
    sidebar = page.locator('.sidebar-menu')
    tabs = page.locator('.main > .el-tabs [role=tab]')

    def same_workspace(target):
        expect(target).to_be_visible()
        expect(page).to_have_url(list_url)
        expect(sidebar).to_be_visible()
        assert menu.evaluate('node => node.isConnected')
        expect(tabs).to_have_count(count)
        expect(page.locator('.el-dialog:visible')).to_have_count(0)

    def button(name):
        return editor.get_by_role('button', name=name, exact=True)

    def select_source():
        field = workspace.locator('input[aria-label="来源销售单编号"]')
        field.fill(number)
        with page.expect_response('**/sale/return/sources*'):
            field.press('Enter')
        row = workspace.locator('.el-table__row:visible').filter(has_text=number).first
        expect(row).to_contain_text('QA Posting Customer')
        return row

    def save(label, endpoint):
        with page.expect_response('**/sale/return/'+endpoint+'*') as response:
            button(label).click()
        data = response.value.json()
        assert data['code'] == 10000, data.get('message')
        expect(button('核对退货单')).to_be_enabled()
        return data['data']

    def action(label, endpoint):
        button(label).click()
        question = page.locator('.el-message-box:visible')
        if endpoint == 'examine':
            expect(question).to_contain_text('25.0000')
            expect(question).to_contain_text('88.0000')
        with page.expect_response('**/sale/return/document/'+identifier):
            with page.expect_response('**/sale/return/return/'+endpoint+'*') as change:
                question.locator('button.el-button--primary').click()
            assert change.value.json()['code'] == 10000
        expect(question).to_have_count(0)

    def verify(posted):
        assert s.inventory() == (9 if posted else 8)
        assert s.balance('account', s.account) == (125 if posted else 150)
        assert s.balance('customer', s.customer) == (113 if posted else 201)
        assert Decimal(sql(s.state, 'SELECT SUM(retreat) FROM sell_info WHERE pid='+literal(sale))) == int(posted)
        for table in ('summary','room_info','account_info'):
            assert sql(s.state, "SELECT COUNT(*) FROM "+table+" WHERE type='sre' AND `class`="+literal(identifier)) == str(int(posted))

    try:
        source_row = select_source()
        menu, count = sidebar.element_handle(), tabs.count()
        source_row.get_by_role('button', name='开退货单').click()
        same_workspace(editor)
        expect(editor).to_contain_text(number)
        expect(button('保存退货草稿')).to_be_disabled()
        qty = editor.locator('input[aria-label="退货数量 QA Posting Goods"]')
        qty.fill('3')
        expect(editor).to_contain_text('本次最多可退 2')
        expect(button('保存退货草稿')).to_be_disabled()
        qty.fill('1')
        expect(editor.locator('.summary')).to_contain_text('113.0000')
        refund = editor.locator('input[aria-label="计划退款金额"]')
        refund.fill('114')
        expect(editor).to_contain_text('退款不能超过')
        refund.fill('25')
        expect(button('保存退货草稿')).to_be_disabled()
        assert '/api/sale/return/saleReturnList' not in reads
        button('查看原销售单').click()
        same_workspace(original)
        expect(original).to_have_attribute('data-sale-id', sale)
        expect(original.get_by_role('button', name='查看可退明细')).to_be_enabled()
        original.get_by_role('button', name='返回退货单', exact=True).click()
        same_workspace(editor)
        expect(qty).to_have_value('1')
        expect(refund).to_have_value('25')
        button('查看原销售单').click()
        same_workspace(original)
        expect(original.get_by_role('button', name='查看可退明细')).to_be_enabled()
        original.get_by_role('button', name='关闭', exact=True).last.click()
        same_workspace(editor)
        expect(editor).to_contain_text(number)
        expect(qty).to_have_value('1')
        expect(refund).to_have_value('25')
        expect(workspace.locator('input[aria-label="来源销售单编号"]')).to_have_value(number)
        assert listed()[0]['returnCount'] == 0
        print('PASS return to the same unsaved inputs after closing the source, no implicit save')
        account = 'QA'+s.account[:16]
        editor.locator('input[aria-label="退款账户"]').fill(account)
        page.locator('.el-select-dropdown__item:visible').filter(has_text=account).first.click()
        expect(editor.locator('.summary')).to_contain_text('88.0000')
        identifier = save('保存退货草稿', 'addSalesReturnOrder')
        page.wait_for_url('**/sales-return?draft='+identifier)
        assert reads.count('/api/sale/return/document/'+identifier) == 1
        assert reads.count('/api/sale/return/saleReturnList') == 1
        page.reload(wait_until='domcontentloaded')
        expect(button('核对退货单')).to_be_enabled()
        verify(False)
        assert len(s.return_doc(identifier)['items']) == 1
        second = editor.locator('input[aria-label="退货数量 QA Second Product"]')
        second.fill('1')
        expect(button('核对退货单')).to_be_disabled()
        expect(editor.locator('.summary')).to_contain_text('138.0000')
        button('关闭').click()
        page.locator('.el-message-box:visible').get_by_role('button', name='继续编辑').click()
        assert save('保存草稿修改', 'updateSalesReturnOrder') == identifier
        assert len(s.return_doc(identifier)['items']) == 2
        editor.locator('.return-items .el-table__row').filter(has_text='QA Second Product').locator('.el-checkbox').click()
        assert save('保存草稿修改', 'updateSalesReturnOrder') == identifier
        assert len(s.return_doc(identifier)['items']) == 1
        assert listed()[0]['returnCount'] == 1
        print('PASS quantity/refund limits, scoped refund account, refresh and adding omitted sale lines')

        action('核对退货单','check')
        expect(button('审核并入账')).to_be_enabled()
        verify(False)
        action('审核并入账','examine')
        expect(button('反审核退货单')).to_be_enabled()
        verify(True)
        button('关闭').click()
        page.wait_for_url(ROOT+'/sales-return')
        workspace.get_by_role('tab', name='按销售单退货').click()
        select_source().get_by_text('退货记录（1）').click()
        row = workspace.locator('.el-table__row:visible').filter(has_text=number).first
        expect(row).to_contain_text('已入账')
        expect(row.get_by_text('删除')).to_have_count(0)
        viewport = page.viewport_size
        page.set_viewport_size({'width': 390, 'height': 844})
        expect(row).to_have_css('display', 'grid')
        expect(row).to_contain_text('113.0000')
        expect(row).to_contain_text('25.0000')
        expect(row).to_contain_text('88.0000')
        assert row.evaluate('r => r.scrollWidth <= r.clientWidth + 1')
        row.locator('.el-checkbox').click()
        expect(workspace.get_by_role('button', name='反审核选中')).to_be_enabled()
        row.locator('.el-checkbox').click()
        expect(workspace.locator('.batch')).to_have_count(0)
        row.get_by_text('查看入账').click()
        expect(editor).to_contain_text('已入账')
        page.set_viewport_size(viewport)
        print('PASS phone layout retains amount, refund, credit, row selection and detail access')
        action('反审核退货单','examine')
        expect(button('反核对退货单')).to_be_enabled()
        verify(False)
        action('反核对退货单','check')
        expect(qty).to_be_editable()
        verify(False)
        print('PASS scoped history, audit and reverse restore actual gross 113, cash 25, credit 88 and stock')
        button('全部退回').click()
        assert save('保存草稿修改', 'updateSalesReturnOrder') == identifier
        assert listed() == [] and listed(False)[0]['returnState'] == 'reserved'
        button('关闭').click()
        workspace.get_by_role('tab', name='按销售单退货').click()
        row = select_source()
        expect(row).to_contain_text('剩余数量已占用')
        expect(row.get_by_role('button', name='开退货单')).to_have_count(0)
        row.get_by_text('退货记录（1）').click()
        workspace.locator('.el-table__row:visible').filter(has_text=number).first.get_by_text('删除').click()
        with page.expect_response('**/sale/return/document/'+identifier+'*') as deleted:
            page.locator('.el-message-box:visible button.el-button--primary').click()
        assert deleted.value.json()['code'] == 10000
        assert listed()[0]['returnCount'] == 0
        verify(False)
        print('PASS all remaining quantity reserved by draft, delete releases availability without posting')
        workspace.get_by_role('tab', name='按销售单退货').click()
        source_row = select_source()
        menu, count = sidebar.element_handle(), tabs.count()
        source_row.get_by_role('button', name='开退货单').click()
        same_workspace(editor)
        button('查看原销售单').click()
        same_workspace(original)
        expect(original).to_have_attribute('data-sale-id', sale)
        original.get_by_role('button', name='查看可退明细').click()
        same_workspace(preview)
        expect(preview).to_contain_text(number)
        preview.get_by_role('button', name='继续填写退货草稿').click()
        same_workspace(editor)
        expect(editor).to_contain_text(number)
        expect(button('保存退货草稿')).to_be_disabled()
        button('返回销售单列表').click()
        same_workspace(source_row)
        expect(workspace.locator('input[aria-label="来源销售单编号"]')).to_have_value(number)
        version = s.preview(sale)['data']['sourceVersion']
        direct = list_url + '?' + urlencode(dict(source=sale, sourceVersion=version))
        page.goto(direct, wait_until='domcontentloaded')
        expect(editor).to_contain_text(number)
        expect(page).to_have_url(direct)
        expect(button('保存退货草稿')).to_be_disabled()
        button('返回销售单列表').click()
        expect(page).to_have_url(list_url)
        assert listed()[0]['returnCount'] == 0
        assert not errors, errors
        print('PASS view actual sale and return to the matching draft without saving another return')
    except Exception:
        print(urlsplit(page.url).path, errors, page.locator('.el-alert:visible, .controls:visible, .el-message:visible').all_inner_texts()[:5])
        raise


if __name__ == '__main__':
    suite = SaleReturnPostingSuite(read_state())
    context = prepare(suite)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            run(browser.new_page(viewport=dict(width=1360, height=900)), suite, *context)
        finally:
            browser.close()
