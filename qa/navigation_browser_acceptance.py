"""Read-only navigation checks for the local development site. Requires Playwright Chromium."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


ROOT = 'http://localhost:3000'
BUILD = os.environ.get('PSI_TEST_BUILD') == '1'
SITE = Path(__file__).resolve().parent / 'runtime' / 'navigation-site'
ALIASES = {'/room/serial': '/serial-query', '/room/batch': '/batch-query', '/room/stock': '/inventory-query'}
WORKSPACE = '/src/components/workspace/WorkspacePages.vue'


def verify_workspace_modules(page):
    """Check the actual Vite transforms, including the entry that imports WorkspacePages."""
    home = '/src/views/HomeView.vue'
    for path in (home, WORKSPACE, '/src/components/workspace/NavigationSearch.vue',
                 '/src/components/workspace/PageGuide.vue'):
        response = page.request.get(ROOT + path, headers={'Cache-Control': 'no-cache'})
        assert response.ok and 'javascript' in response.headers.get('content-type', ''), (path, response.status)
        if path == home:
            assert WORKSPACE in response.text(), 'HomeView did not resolve WorkspacePages'


def recovery(page):
    """Simulate a failed first visit, without changing the running app or its services."""
    module = '**/src/views/LoginView.vue*'
    page.route(module, lambda route: route.abort())
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.get_by_text('页面加载失败', exact=True).wait_for()
    page.unroute(module)
    page.get_by_role('button', name='重新加载').click()
    page.locator('.login-form button.login-button').wait_for()


def sign_in(page):
    page.get_by_placeholder('请输入账号').fill(os.environ['PSI_USERNAME'])
    page.get_by_placeholder('请输入密码').fill(os.environ['PSI_PASSWORD'])
    with page.expect_response('**/api/login/get-menus*') as result:
        page.locator('.login-button').click()
    return result.value.json()['data']


def workspace_recovery(page):
    """Fail just this page's workspace import after authentication, then restore it."""
    errors, logins = [], []
    page.on('pageerror', lambda error: errors.append(error.name))
    page.on('request', lambda req: logins.append(req.method)
            if urlsplit(req.url).path == '/api/login/auth-login' else None)
    module = '**' + WORKSPACE + '*'
    page.route(module, lambda route: route.abort())
    with page.expect_event('requestfailed', predicate=lambda req: urlsplit(req.url).path == WORKSPACE):
        sign_in(page)
    page.get_by_text('工作台加载失败', exact=True).wait_for()
    assert not page.locator('.login-button').count()
    page.unroute(module)
    page.get_by_role('button', name='重新加载工作台').click()
    page.wait_for_url(ROOT + '/dashboard')
    page.locator('.routerPage .dashboard-section-heading').first.wait_for()
    assert not page.locator('vite-error-overlay').count()
    assert logins == ['POST'], logins
    assert not errors, errors
    print('PASS workspace import recovery with a single login', flush=True)


def verify_workspace_layout(page):
    """Use real navigation and statistics at desktop and phone widths, without saving documents."""
    errors = []
    page.on('pageerror', lambda error: errors.append(error.name))
    page.set_default_timeout(15000)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.locator('.login-button').wait_for()
    assert page.get_by_text('记住账号', exact=True).is_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    sign_in(page)
    page.locator('.welcome .page-guide__actions').wait_for()
    page.locator('.kpi-card').first.wait_for()
    assert page.locator('.kpi-card').count() == 4
    page.get_by_role('button', name='如何使用').click()
    page.locator('#page-operation-guide').wait_for()
    page.get_by_role('button', name='收起指引').click()
    page.locator('.chart canvas').first.wait_for()
    for title, endpoint in [('销售单', 'query-overview-sales'), ('库存数据', 'data-overview-room')]:
        page.locator('.trend-select').click()
        with page.expect_response('**/homepage/' + endpoint + '*') as response:
            page.locator('.el-select-dropdown__item:visible').get_by_text(title, exact=True).click()
        assert response.value.ok and response.value.json()['data'] is not None
        page.locator('.chart[aria-label="' + title + '统计图"] canvas').first.wait_for()
    for width in (1280, 768, 390):
        page.set_viewport_size({'width': width, 'height': 844})
        page.wait_for_function("""() => {
          const view = document.querySelector('.routerPage')
          const chart = document.querySelector('.chart')
          const canvas = chart.querySelector('canvas')
          return document.documentElement.scrollWidth <= innerWidth &&
              view.scrollWidth <= view.clientWidth + 1 && canvas &&
              Math.abs(canvas.offsetWidth - chart.clientWidth) < 2
        }""")
    check_pending_work(page)
    check_first_order(page)
    check_document_shortcuts(page)
    for group, label, target in [('销售', '客户先订货', '/sales-booking'), ('采购', '向供应商订货', '/purchase-booking')]:
        panel = page.locator('.document-shortcuts')
        choose_area(panel, group)
        panel.locator('.start-actions button').filter(has_text=label).click()
        page.wait_for_url(ROOT + target)
        page.locator('.page-guide h1').wait_for()
        add = page.locator('.order-items-empty').get_by_role('button', name='添加商品')
        add.wait_for()
        add.scroll_into_view_if_needed()
        assert add.evaluate("""button => {
          const rect = button.getBoundingClientRect()
          return button.contains(document.elementFromPoint(rect.x + rect.width/2, rect.y + rect.height/2))
        }"""), target
        page.get_by_role('button', name='返回工作台', exact=True).click()
        page.locator('.welcome').wait_for()
    page.get_by_role('button', name='展开导航').click()
    menu = page.locator('.sidebar-menu')
    if not menu.get_by_text('销售退货单', exact=True).is_visible():
        menu.get_by_text('销售管理', exact=True).click()
    menu.get_by_text('销售退货单', exact=True).click()
    page.locator('.return-workspace').wait_for()
    page.locator('.sidebar-menu').wait_for(state='hidden')
    for name in ['按销售单退货', '退货单列表']:
        page.get_by_role('tab', name=name, exact=True).click()
        table = page.locator('.return-register:visible')
        table.locator('.el-loading-mask').wait_for(state='hidden')
        assert table.evaluate("""el => {
          const row = el.querySelector('.el-table__row')
          return el.getBoundingClientRect().right <= innerWidth &&
            (!row || (getComputedStyle(row).display === 'grid' &&
              row.scrollWidth <= row.clientWidth + 1 && row.lastElementChild.getBoundingClientRect().right <= innerWidth))
        }"""), name
    assert not errors, errors
    print('PASS dashboard links, trends, chart resizing at 1280/768/390, mobile navigation', flush=True)


def check_pending_work(page):
    daily = page.locator('.daily')
    assert daily.locator('button').all_inner_texts() == [
        '我要进货', '我要卖货', '查询库存', '登记收款', '登记付款', '更多业务']
    assert not page.locator('#business-catalog').count()
    pending = page.locator('.pending-work')
    pending.locator('h2 span').wait_for()
    total = int(pending.locator('h2 span').inner_text())
    assert pending.locator('li').count() == min(total, 4)
    assert pending.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    if total:
        row = pending.locator('li').first
        number = row.locator('.number').inner_text()
        if row.locator('strong').inner_text() == '采购订单':
            row.get_by_role('button').click()
            page.wait_for_url('**/purchase-booking-report?order=*')
            page.wait_for_function("""number => Array.from(document.querySelectorAll(
                '[role="dialog"] input, .el-drawer input')).some(el => el.value === number) ||
                Array.from(document.querySelectorAll('[role="dialog"], .el-drawer')).some(el =>
                  el.innerText.includes(number))""", arg=number)
            page.go_back()
            page.locator('.welcome').wait_for()
    pending.get_by_role('button', name='查看全部').click()
    page.wait_for_url('**/work-tasks?state=open')
    page.locator('.switch button[aria-pressed=true]').filter(has_text='待跟进').wait_for()
    page.locator('.switch span').filter(has_text='共 %s 项' % total).wait_for()
    page.get_by_role('button', name='返回工作台', exact=True).click()
    page.locator('.welcome').wait_for()
    print('PASS primary actions, latest pending records, filtered task list', flush=True)


def check_first_order(page):
    panel = page.locator('.document-shortcuts')
    options = panel.locator('.scenarios')
    for label, partner, cases in [
        ('我要进货', '添加供应商', [
            ('货还没到，先下单', '/purchase-booking'),
            ('有订单，按单收货', '/purchase-booking-report'),
            ('没有订单，直接收货', '/purchase-order')]),
        ('我要卖货', '添加客户', [
            ('客户先订货，稍后发货', '/sales-booking'),
            ('有订单，按单发货', '/sales-booking-report'),
            ('没有订单，直接卖货', '/sales-order')])
    ]:
        for text, path in cases:
            panel.get_by_role('button', name=label, exact=True).click()
            assert options.locator('.start-actions button').count() == 3
            assert options.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            options.locator('summary').click()
            options.get_by_role('button', name=partner, exact=True).wait_for()
            other = '添加客户' if partner == '添加供应商' else '添加供应商'
            assert not options.get_by_role('button', name=other, exact=True).count()
            options.locator('.start-actions button').filter(has_text=text).click()
            page.wait_for_url(ROOT + path)
            page.locator('.page-guide h1').wait_for()
            if path.endswith('-booking') or path.endswith('-order'):
                page.locator('.order-items-empty').get_by_role('button', name='添加商品').wait_for()
            page.get_by_role('button', name='返回工作台', exact=True).click()
            panel.wait_for()
    print('PASS purchase/sale setup, ordering, fulfillment and direct bills', flush=True)


def choose_area(panel, group):
    area = panel.get_by_role('button', name=group, exact=True)
    if not area.is_visible():
        panel.get_by_role('button', name='更多业务', exact=True).click()
    area.click()


def check_document_shortcuts(page):
    panel = page.locator('.document-shortcuts')
    panel.wait_for()
    for group, label, target in [('采购', '直接进货', '/purchase-order'), ('销售', '直接卖货', '/sales-order')]:
        choose_area(panel, group)
        panel.locator('.start-actions button').filter(has_text=label).click()
        page.wait_for_url(ROOT + target)
        page.locator('.page-guide .from-order').click()
        page.wait_for_url(ROOT + target.replace('-order', '-booking-report'))
        page.get_by_role('button', name='返回工作台', exact=True).click()
        panel.wait_for()
    for group, label in [('仓库', '调拨单'), ('资金', '收款单'), ('采购', '采购订单'), ('销售', '销售订单')]:
        choose_area(panel, group)
        panel.locator('.shortcuts button').filter(has_text=label).first.wait_for()
        assert panel.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    panel.locator('.shortcuts button').filter(has_text='销售订单').first.click()
    page.wait_for_url(ROOT + '/sales-booking-report')
    page.get_by_role('heading', name='销售订单 · 查单', exact=True).wait_for()
    assert '销售订单 · 查单' in page.locator('[id="tab-/sales-booking-report"]').inner_text()
    search = page.locator('.navigation-search input').first
    for query, name, target in [('货到了', '采购订单 · 查单', '/purchase-booking-report'),
                                ('收货', '采购订单 · 查单', '/purchase-booking-report'),
                                ('销售单报表', '销售单 · 查单', '/sales-order-report')]:
        search.click()
        search.fill(query)
        page.locator('.navigation-search__label:visible').filter(has_text=name).first.click()
        page.wait_for_url(ROOT + target)
        page.get_by_role('heading', name=name, exact=True).wait_for()
    guide = page.locator('.page-guide')
    guide.get_by_role('button', name='如何使用').click()
    assert '客户后续补款' in guide.locator('#page-operation-guide').inner_text()
    guide.get_by_role('button', name='更多业务', exact=True).click()
    guide.get_by_role('button', name='无订单卖货', exact=True).click()
    page.wait_for_url(ROOT + '/sales-order')
    assert not guide.locator('#page-operation-guide').count()
    guide.get_by_role('button', name='更多业务', exact=True).click()
    guide.get_by_role('button', name='查出库与收款', exact=True).click()
    page.wait_for_url(ROOT + '/sales-order-report')
    page.get_by_role('button', name='返回工作台', exact=True).click()
    page.locator('.welcome').wait_for()
    print('PASS task groups, order lookup, old labels, matching tabs and headings', flush=True)


def exercise(page, on_first_visit=None, before_build_reload=None):
    page.set_default_timeout(15000)
    errors, reloads = [], []
    page.on('pageerror', lambda error: errors.append((urlsplit(page.url).path, error.name)))
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.on('request', lambda req: reloads.append(urlsplit(req.url).path)
            if req.resource_type == 'document' else None)
    tree = sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()
    if BUILD:
        # Use the dev login session with a production build compiled against /api.
        # Only this Playwright page sees the compiled site. The user's server is unchanged.
        def local_site(request):
            url = request.request.url
            path = urlsplit(url).path
            if not url.startswith(ROOT + '/'):
                request.abort()
            elif path.startswith('/static/'):
                asset = (SITE / path.lstrip('/')).resolve()
                asset.relative_to(SITE.resolve())
                request.fulfill(path=asset)
            elif request.request.resource_type == 'document':
                request.fulfill(path=SITE / 'index.html')
            else:
                request.fallback()
        if before_build_reload:
            before_build_reload(page)
        page.route('**/*', local_site)
        assert not reloads
        page.reload(wait_until='domcontentloaded')
        page.locator('.dashboard-section-heading').first.wait_for()
        assert page.locator('script[src^="/static/"]').count()
        assert reloads == ['/dashboard']
        reloads.clear()
    page.locator('.chart-panel canvas').first.wait_for()
    menu = page.locator('.sidebar-menu')
    tabs = page.locator('.main > .el-tabs')
    content = page.locator('.routerPage .route-page-content')
    visited = set()

    def check(path):
        page.wait_for_url(ROOT + path, wait_until='commit')
        tabs.locator(f'[id="tab-{path}"].is-active').wait_for(state='attached')
        content.locator(':scope > *').first.wait_for(state='attached')
        assert content.count() == 1 and content.inner_text().strip(), path
        assert not page.locator('vite-error-overlay').count(), path
        assert not page.locator('.routerPage .el-result--error').count(), path
        assert not reloads, ('unexpected full reload', reloads)
        assert not errors, errors
        if on_first_visit and path not in visited:
            on_first_visit(page, content, path)
        visited.add(path)

    def open_group(parent, name):
        group = parent.locator('.el-sub-menu').filter(
            has=page.locator(':scope > .el-sub-menu__title').get_by_text(name, exact=True))
        if 'is-opened' not in group.get_attribute('class'):
            group.locator(':scope > .el-sub-menu__title').click()
        return group

    def walk(items, parent):
        for item in items:
            name = item['name']
            if name == '首页':
                continue
            if item.get('children'):
                walk(item['children'], open_group(parent, name))
                continue
            href = item.get('href') or item.get('resource')
            path = ALIASES.get(href, href)
            if name == '数据备份':
                path = '/system/backup'
            leaf = parent.locator('.el-menu-item').filter(has_text=name).first
            label = leaf.get_by_text(name, exact=True)
            if label.count():
                label.first.click()
            else:
                leaf.click()
            check(path)
            if leaf.locator('.report-btn').count():
                leaf.locator('.report-btn').click()
                check(item.get('reportHref') or path + '-report')
                if path == '/purchase-return':
                    assert content.locator('.el-tabs__item.is-active').inner_text() == '已保存退货单'
            print('OK', path, flush=True)

    check('/dashboard')
    # Hold a lazy module until after the user clicks back to the still active page.
    menu.get_by_text('采购管理', exact=True).click()
    menu.get_by_text('采购订单', exact=True).click()
    check('/purchase-booking')
    remark = content.locator('.purchase-entry').get_by_placeholder('采购备注（可选）', exact=True)
    remark.fill('QA-NAVIGATION')
    if not BUILD:
        module = '**/src/views/purchase/order/PurchaseOrder.vue*'
        pending = []
        page.route(module, lambda request: pending.append(request))
        with page.expect_request(module):
            menu.get_by_text('采购单', exact=True).click()
        page.locator('.navigation-progress').wait_for()
        menu.get_by_text('采购订单', exact=True).click()
        assert pending
        page.unroute(module)
        for request in pending:
            request.continue_()
        page.locator('.navigation-progress').wait_for(state='hidden')
        check('/purchase-booking')
        assert not tabs.locator('[id="tab-/purchase-order"]').count()
    menu.get_by_text('销售管理', exact=True).click()
    menu.get_by_text('销售订单', exact=True).click()
    check('/sales-booking')
    report = menu.locator('.el-menu-item').filter(has_text='销售订单').first.locator('.report-btn')
    assert report.inner_text().strip() == '查单'
    with page.expect_response('**/saleOrdersList*') as initial:
        report.click()
    check('/sales-booking-report')
    assert initial.value.json()['code'] == 10000
    field = content.locator('.quick-field input[placeholder="请输入单据编号"]').first
    field.fill('QA-NAV-CACHE')
    with page.expect_response(lambda response: 'saleOrdersList' in response.url and
                              'QA-NAV-CACHE' in (response.request.post_data or '')) as filtered:
        field.press('Enter')
    assert filtered.value.request.post_data_json['number'] == 'QA-NAV-CACHE'
    tabs.locator('[id="tab-/sales-booking"]').click()
    check('/sales-booking')
    sale_tab = tabs.locator('[id="tab-/sales-booking-report"]')
    with page.expect_response('**/saleOrdersList*') as refreshed:
        sale_tab.click()
    check('/sales-booking-report')
    assert refreshed.value.request.post_data_json['number'] == field.input_value() == 'QA-NAV-CACHE'
    assert refreshed.value.json()['code'] == 10000
    sale_tab.locator('.is-icon-close').click()
    check('/sales-booking')
    report.click()
    check('/sales-booking-report')
    assert not field.input_value()
    tabs.locator('[id="tab-/purchase-booking"]').click()
    check('/purchase-booking')
    assert remark.input_value() == 'QA-NAVIGATION'
    remark.fill('')
    walk(tree, menu)
    for query, label, action, destination in [
        ('采购订单跟踪表', '采购订单跟踪表', '查订单与收货', '/purchase-booking-report'),
        ('销售订单跟踪表', '销售订单跟踪表', '查订单与发货', '/sales-booking-report'),
        ('库存查询', '库存查询', '查收发明细', '/report/warehouse/receipt-detail'),
        ('销售收款表', '销售收款表', '办理收款', '/receipt-order'),
    ]:
        search = page.locator('.navigation-search input').first
        search.click()
        search.fill(query)
        page.locator('.navigation-search__label:visible').filter(has_text=label).first.click()
        page.locator('.page-guide').get_by_role('button', name=action, exact=True).click()
        check(destination)
    print('PASS follow-up to document lists, stock movements and receipt workspace', flush=True)
    menu.get_by_text('工作台', exact=True).click()
    check('/dashboard')
    open_group(menu, '仓库管理')
    serial_url = '**/api/j2-store/serial/**'
    pending = []
    page.route(serial_url, lambda request: pending.append(request))
    with page.expect_request(serial_url):
        menu.get_by_text('序列查询', exact=True).click()
    check('/serial-query')
    assert not page.locator('.el-loading-mask.is-fullscreen:visible').count()
    field = content.get_by_placeholder('序列号', exact=True)
    field.fill('QA-NAVIGATION')
    menu.get_by_text('库存查询', exact=True).click()
    check('/inventory-query')
    assert pending
    page.unroute(serial_url)
    for request in pending:
        request.continue_()
    tabs.locator('[id="tab-/serial-query"]').click()
    check('/serial-query')
    assert field.input_value() == 'QA-NAVIGATION'
    serial_tab = tabs.locator('[id="tab-/serial-query"]')
    previous = serial_tab.locator('xpath=preceding-sibling::*[@role="tab"][1]').get_attribute('id')
    serial_tab.locator('.is-icon-close').click()
    serial_tab.wait_for(state='detached')
    # Closing the active tab selects its left neighbour, which can open another menu group.
    check(previous.removeprefix('tab-'))
    open_group(menu, '仓库管理')
    menu.get_by_text('序列查询', exact=True).click()
    check('/serial-query')
    assert not field.input_value()
    assert len(visited) >= 80, 'Use an account with the complete navigation tree'
    print(f'PASS {len(visited)} distinct destinations, tab restore and eviction, no full reloads')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            with browser.new_context() as context:
                page = context.new_page()
                verify_workspace_modules(page)
                recovery(page)
                workspace_recovery(page)
            if not BUILD:
                verify_workspace_layout(browser.new_page(viewport={'width': 390, 'height': 844}))
            exercise(browser.new_page(viewport={'width': 1440, 'height': 900}))
        finally:
            browser.close()
