"""Dashboard and sales profit browser acceptance, using dedicated QA query endpoints.

Run with python qa/profit_dashboard_browser_acceptance.py after the local frontend
and the QA services are ready. The browser signs into the local UI normally.
All tested business queries go to isolated services under a disposable QA identity.
Requires at least two pages of audited sales and one multi-line document in QA.
No normal writes, persisted exports, business data in output, or shared result file.
"""
import io
import json
import os
import sys
import uuid
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request

QA = Path(__file__).resolve().parent
sys.path.insert(0, str(QA / 'runtime/template-python'))

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright

from acceptance import Suite, literal, read_state, sql
from navigation_browser_acceptance import ROOT, sign_in

PROFIT = '/j5-reportmanagement/sales-profit'
EXPORT = PROFIT + '/export'
STATS = '/homepage/query-data-statistics'
PURCHASE = '/homepage/query-overview-purchase'
SALES = '/homepage/query-overview-sales'
STOCK = '/homepage/data-overview-room'
ASSETS = '/homepage/query-balance/sum'
FUNDS = '/homepage/query-balance/account'
CUSTOMERS = '/basic_information/customer/query-all'
DIRECTORY = '/basic_information/customer/ownership-options'
INITIAL = (STATS, PURCHASE, '/homepage/query-common-menus', '/homepage/query-summary-info')
SUMMARY = '隐藏明细'
DETAIL = '显示明细'
STATUS = {'0': '未核销', '1': '部分核销', '2': '已核销'}
ROWS = ('.profit-report > .el-table > .el-table__inner-wrapper > .el-table__body-wrapper '
        '> .el-scrollbar > .el-scrollbar__wrap > .el-scrollbar__view > table > tbody > tr.el-table__row')
STAGE = 'setup'


def stage(name):
    global STAGE
    STAGE = name
    print('CHECK', name, flush=True)


def amount(value):
    return Decimal(str(value))


def path_of(request):
    return urlsplit(request.url).path.removeprefix('/api')


def response_for(page, path, action):
    with page.expect_response(lambda response: path_of(response) == path) as incoming:
        action()
    return incoming.value


def query_of(response):
    return {key: values[0] for key, values in parse_qs(urlsplit(response.url).query).items()}


class IsolatedReads:
    """Keep the frontend login separate. Do not forward any of its headers to QA."""
    def __init__(self):
        state = read_state()
        ports = {'oauth': 18002, 'c1': 18091, 'basic': 18021, 'homepage': 18025, 'report': 18029}
        if any(state.get(key + '_port') != port for key, port in ports.items()):
            raise RuntimeError('Dedicated QA services are not available')
        self.suite = Suite(state)
        self.calls = Counter()
        self.results = {}
        self.fail_once = set()
        self.hold_once = set()
        self.pending = {}
        self.errors = []
        self.chart_modules = 0

    def release(self, path):
        route, payload = self.pending.pop(path)
        route.fulfill(**payload)

    def handle(self, route):
        req = route.request
        path = path_of(req)
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        if req.method == 'POST' and path == '/login/auth-login':
            return route.continue_()
        if req.method not in ('GET', 'HEAD'):
            self.errors.append('unexpected mutation')
            return route.abort()
        if not req.url.startswith(ROOT + '/api/'):
            if path.endswith('/chartRenderer.ts'):
                self.chart_modules += 1
            return route.continue_()

        if path.startswith('/homepage/'):
            port = 18025
        elif path in (PROFIT, EXPORT):
            port = 18029
        elif path in (CUSTOMERS, DIRECTORY) or path.startswith('/basic_information/tasks'):
            port = 18021
        elif path == '/c1-systemparameters/sys/get-msg':
            port = 18091
        elif path.startswith('/login/'):
            return route.continue_()
        else:
            self.errors.append('unexpected API')
            return route.abort()

        self.calls[path] += 1
        if path in self.fail_once:
            self.fail_once.remove(path)
            return route.abort('connectionfailed')
        try:
            prefix = '/api/c1-systemparameters' if port == 18091 else '/api'
            request = Request('http://127.0.0.1:' + str(port) + req.url[len(ROOT + prefix):],
                              headers={'Authorization': 'Bearer ' + self.suite.token})
            with self.suite.opener.open(request, timeout=20) as response:
                payload = dict(body=response.read(), status=response.status,
                               content_type=response.headers['Content-Type'])
            if path != EXPORT:
                result = json.loads(payload['body'])
                if result.get('code') != 10000:
                    raise ValueError('unsuccessful business response')
                self.results[path] = result['data']
            if path in self.hold_once:
                self.hold_once.remove(path)
                self.pending[path] = (route, payload)
                return
            route.fulfill(**payload)
        except Exception as error:
            self.errors.append(type(error).__name__)
            route.abort()


def check_dashboard(page, reads):
    stage('dashboard first screen without blocking on trends')
    reads.hold_once.add(PURCHASE)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.locator('.login-button').wait_for()
    sign_in(page)
    expect(page.locator('.kpi-card')).to_have_count(4, timeout=16000)
    for index, field in enumerate(('dailySales', 'dailyGross', 'dailyCount', 'dailyIncome')):
        value = reads.results[STATS][field]['amount']
        label = page.evaluate("""([v,i]) => Number(v).toLocaleString('zh-CN',
            { minimumFractionDigits: i===2 ? 0 : 2, maximumFractionDigits: 4 })""", [value, index])
        expect(page.locator('.kpi-card .amount').nth(index)).to_contain_text(label)
    assert all(reads.calls[path] == 1 for path in INITIAL)
    assert reads.calls[ASSETS] == reads.calls[FUNDS] == reads.chart_modules == 0
    expect(page.locator('.chart canvas')).to_have_count(0)
    response_for(page, PURCHASE, lambda: reads.release(PURCHASE))
    expect(page.locator('.chart canvas')).to_be_visible(timeout=15000)
    assert reads.calls[ASSETS] == reads.calls[FUNDS] == 0

    def choose(label):
        page.locator('.trend-select').click()
        page.get_by_role('option', name=label, exact=True).click()

    stage('trend request failure, independent retry and out-of-order responses')
    reads.fail_once.add(SALES)
    choose('销售单')
    retry = page.locator('.chart-panel').filter(has_text='趋势数据加载失败').get_by_text('重新加载')
    expect(retry).to_be_visible()
    expect(page.locator('.kpi-card')).to_have_count(4)
    response_for(page, SALES, retry.click)
    expect(page.locator('.chart canvas')).to_be_visible()
    reads.hold_once.add(PURCHASE)
    with page.expect_request(lambda request: path_of(request) == PURCHASE):
        choose('采购单')
    response_for(page, STOCK, lambda: choose('库存数据'))
    expect(page.locator('.chart canvas')).to_be_visible()
    response_for(page, PURCHASE, lambda: reads.release(PURCHASE))
    expect(page.locator('.chart[aria-label="库存数据统计图"] canvas')).to_be_visible()
    expect(page.locator('.trend-period')).to_have_count(0)
    assert reads.calls[STATS] == 1 and reads.calls[SALES] == 2

    stage('lazy balance and account panels requested only once')
    page.locator('.section.bottom').scroll_into_view_if_needed()
    expect(page.locator('.asset-item').first).to_be_visible()
    expected = next(item['value'] for item in reads.results[ASSETS]['list'] if item['label'] == '库存成本')
    expect(page.locator('.asset-item').filter(has_text='库存成本')).to_contain_text(str(expected))
    expect(page.locator('.funds-chart canvas')).to_be_visible()
    page.locator('.kpi-card').first.scroll_into_view_if_needed()
    page.locator('.section.bottom').scroll_into_view_if_needed()
    assert reads.calls[ASSETS] == reads.calls[FUNDS] == 1
    expect(page.locator('.home [role="alert"]')).to_have_count(0)

def check_amounts(page, rows, mode):
    displayed = page.locator(ROWS)
    expect(displayed).to_have_count(len(rows))
    if not rows:
        return
    expect(displayed.first).to_contain_text(rows[0]['number'])
    fields = ('actual', 'buy', 'grossProfit', 'grossProfitMargin', 'cost', 'netProfit',
              'netProfitMargin', 'total', 'discount', 'money')
    formatted = page.evaluate("""source => {
      const [rows, fields] = JSON.parse(source)
      const format = new Intl.NumberFormat('zh-CN',{maximumFractionDigits:4})
      return rows.map(row => fields.map(key => row[key] == null ? '—' :
        format.format(row[key]) + (key.endsWith('Margin') ? '%' : '')))
    }""", json.dumps([rows, fields]))
    cells = displayed.evaluate_all("""rows => rows.map(row =>
        Array.from(row.cells, cell => cell.textContent.trim()))""")
    offset = 1 if mode == DETAIL else 0
    for row, expected, line in zip(rows, formatted, cells):
        assert row['number'] in line[:offset+1]
        assert line[offset+2:offset+2+len(fields)] == expected
        assert line[offset+2+len(fields)] == STATUS[str(row['nucleus'])]
        assert amount(row['grossProfit']) == amount(row['actual']) - amount(row['buy'])
        assert amount(row['netProfit']) == amount(row['grossProfit']) - amount(row['cost'])
    if mode == DETAIL:
        lines = [item for row in rows for item in row.get('list', [])]
        expect(page.locator('.profit-report .el-table__expanded-cell tr.el-table__row')).to_have_count(len(lines))
        for line in lines:
            assert amount(line['grossProfit']) == amount(line['tpt']) - amount(line['buy'])
    else:
        expect(page.locator('.profit-report .el-table__expanded-cell')).to_have_count(0)


def report(page, action, mode=SUMMARY, index=1, size=10, **filters):
    response = response_for(page, PROFIT, action)
    assert query_of(response) == dict(pageIndex=str(index), pageSize=str(size), data=mode, **filters)
    result = response.json()
    assert result['code'] == 10000
    rows, total = result['data']['rows'], int(result['data']['total'])
    assert len(rows) == min(max(0, total - (index - 1) * size), size)
    expect(page.locator('.profit-actions .el-button.is-loading')).to_have_count(0)
    check_amounts(page, rows, mode)
    return rows, total


def export(page, mode, rows, **filters):
    with page.expect_download():
        response = response_for(page, EXPORT, page.locator('.profit-actions .el-button--primary').click)
    assert query_of(response) == dict(pageIndex='1', pageSize=str(len(rows)), data=mode, **filters)
    workbook = load_workbook(io.BytesIO(response.body()), read_only=True, data_only=True)
    try:
        content = iter(workbook.active.values)
        fields = next(content)
        for row in rows:
            header = dict(zip(fields, next(content)))
            assert header['单据编号'] == row['number']
            assert header['核销状态'] == STATUS[str(row['nucleus'])]
            for label, key in [('实际金额', 'actual'), ('成本', 'buy'), ('核销金额', 'money'),
                               ('毛利润', 'grossProfit'), ('净利润', 'netProfit'), ('单据费用', 'cost')]:
                assert amount(header[label]) == amount(row[key])
            if mode == DETAIL:
                for item in row['list']:
                    data = dict(zip(fields, next(content)))
                    for label, key in [('税额', 'tax'), ('价税合计', 'tpt'), ('成本', 'buy'), ('毛利润', 'grossProfit')]:
                        assert amount(data[label]) == amount(item[key])
        assert next(content, None) is None
    finally:
        workbook.close()


def check_profit(page, reads):
    stage('sales gross KPI link, pagination by document, resized page and total export')
    jump = page.locator('.kpi-card').filter(has_text='销售毛利')
    expect(jump).to_be_enabled()
    heads, total = report(page, jump.click)
    page.wait_for_url('**/report/sales/profit')
    # Keep comparisons stable while unrelated suites may be posting new sales today.
    form = page.locator('.profit-report > .report-search')
    search = form.get_by_role('button', name='搜索', exact=True)
    reset = form.get_by_role('button', name='重置', exact=True)
    cutoff = (date.today() - timedelta(days=2)).isoformat()
    date_field = form.get_by_placeholder('单据结束日期')
    date_field.fill(cutoff)
    date_field.press('Enter')
    heads, total = report(page, search.click, leftTime=cutoff)
    assert total > 10
    next_page, second_total = report(page, page.locator('.profit-pages .btn-next').click, index=2, leftTime=cutoff)
    assert second_total == total
    assert not {row['number'] for row in heads}.intersection(row['number'] for row in next_page)
    page.locator('.profit-pages .el-select').click()
    large, large_total = report(page, page.locator('.el-select-dropdown__item:visible').filter(has_text='20').click,
                                size=20, leftTime=cutoff)
    assert large_total == total and large == heads + next_page
    if total <= 20:
        export(page, SUMMARY, large, leftTime=cutoff)
    page.locator('.profit-pages .el-select').click()
    report(page, page.locator('.el-select-dropdown__item:visible').filter(has_text='10').click, leftTime=cutoff)
    stage('complete lines, one selected document and matching detailed workbook')
    details = page.locator('.profit-actions .el-switch')
    item_rows, item_total = report(page, details.click, DETAIL, leftTime=cutoff)
    assert item_total == total
    assert [row['number'] for row in item_rows] == [row['number'] for row in heads]
    chosen = next(row for row in item_rows if len(row.get('list', [])) >= 2 and row.get('customer'))
    number = chosen['number']
    number_field = form.get_by_placeholder('请输入单据编号')
    number_field.fill(number)
    selected, hits = report(page, search.click, DETAIL, leftTime=cutoff, number=number)
    assert hits == 1 and selected == [chosen]
    missing = 'QA-NO-' + uuid.uuid4().hex
    number_field.fill(missing)
    export(page, DETAIL, selected, leftTime=cutoff, number=number)

    stage('empty result, overlapping requests and recovery after network failure')
    empty, count = report(page, search.click, DETAIL, leftTime=cutoff, number=missing)
    assert not empty and not count
    expect(page.locator('.profit-actions .el-button--primary')).to_be_disabled()
    expect(page.get_by_text('没有符合条件的已审核销售单')).to_be_visible()
    reads.hold_once.add(PROFIT)
    with page.expect_request(lambda request: path_of(request) == PROFIT):
        details.click()
    number_field.fill(number)
    report(page, search.click, leftTime=cutoff, number=number)
    response_for(page, PROFIT, lambda: reads.release(PROFIT))
    page.evaluate('() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))')
    expect(page.locator(ROWS)).to_have_count(1)
    expect(page.locator(ROWS)).to_contain_text(number)
    reads.fail_once.add(PROFIT)
    refresh = page.locator('.profit-actions .el-button:not(.el-button--primary)')
    refresh.click()
    expect(page.locator('.profit-report > .el-alert')).to_be_visible()
    expect(page.locator(ROWS)).to_have_count(0)
    expect(page.locator('.profit-actions .el-button--primary')).to_be_disabled()
    restored, _ = report(page, refresh.click, leftTime=cutoff, number=number)
    export(page, SUMMARY, restored, leftTime=cutoff, number=number)
    expect(page.locator('.profit-report > .el-alert')).to_have_count(0)
    report(page, reset.click)
    expect(number_field).to_have_value('')

    stage('customer picker sends its ID and clearing removes it')
    form.get_by_placeholder('请选择客户').click()
    picker = page.locator('.customer-search-container')
    # Multiple isolated fixtures can share a display name. Locate the actual account by its code.
    reference = sql(reads.suite.state,
                    'SELECT c.id,c.number FROM sell s JOIN customer c ON c.id=s.customer '
                    'WHERE s.number=' + literal(number)).strip().split('\t')
    assert len(reference) == 2
    picker.get_by_placeholder('请输入客户编号').fill(reference[1])
    response_for(page, CUSTOMERS, picker.get_by_role('button', name='搜索', exact=True).click)
    choice = next(c for c in reads.results[CUSTOMERS]['rows'] if str(c['id']) == reference[0])
    picker.locator('.el-table__row').filter(has_text=reference[1]).first.click()
    customer_rows, _ = report(page, search.click, customer=str(choice['id']))
    assert customer_rows and all(row['customer'] == chosen['customer'] for row in customer_rows)
    report(page, form.get_by_role('button', name='清除客户').click)

    stage('directory unavailable, explicit author name search without privileged endpoints')
    author = form.get_by_placeholder('请选择制单人')
    if not author.is_visible():
        form.locator('button[aria-expanded]').click()
    users = page.locator('.user-search-container')
    page.route('**/customer/ownership-options*', lambda route: route.fulfill(json={'code': 403}), times=1)
    author.click()
    users.get_by_label('完整姓名').fill(chosen['user'])
    users.get_by_text('按姓名筛选', exact=True).click()
    number_field.fill(number)
    named, _ = report(page, search.click, user=chosen['user'], number=number)
    assert len(named) == 1 and named[0]['number'] == number
    report(page, reset.click)
    stage('same-name user picker, cancel, ID filter and clearing')
    response_for(page, DIRECTORY, author.click)
    directory = reads.results[DIRECTORY]
    user = next(u for u in directory['users'] if u['id'] == directory['currentUserId'])
    users.get_by_label('查找用户').fill(user['login'])
    expect(users.locator('.el-table__row')).to_have_count(1)
    users.get_by_text('选择', exact=True).click()
    expect(author).to_have_value(user['name'] + '（' + user['login'] + '）')
    author.click()
    expect(users).to_be_visible()
    page.locator('.el-dialog:visible .el-dialog__footer').get_by_text('关闭', exact=True).click()
    report(page, search.click, user=str(user['id']))
    report(page, form.get_by_role('button', name='清除制单人').click)
    expect(author).to_have_value('')
    stage('dashboard revisit fetches current KPIs')
    initial = reads.calls[STATS]
    response_for(page, STATS, page.go_back)
    expect(page.locator('.kpi-card')).to_have_count(4)
    assert reads.calls[STATS] == initial + 1


def run():
    if not (os.getenv('PSI_USERNAME') and os.getenv('PSI_PASSWORD')):
        credentials = json.loads((QA / 'runtime/credentials.json').read_text(encoding='utf-8-sig'))
        os.environ['PSI_USERNAME'] = credentials['username']
        os.environ['PSI_PASSWORD'] = credentials['password']
    reads = IsolatedReads()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(accept_downloads=False, service_workers='block',
                                viewport={'width': 1366, 'height': 768})
        page.set_default_timeout(16000)
        page.on('pageerror', lambda error: reads.errors.append('browser error'))
        page.route('**/*', reads.handle)
        try:
            check_dashboard(page, reads)
            check_profit(page, reads)
            if reads.errors:
                print('Unexpected isolated reads or browser errors:', sorted(set(reads.errors)))
            assert not reads.pending and not reads.errors and not reads.fail_once
        finally:
            page.unroute_all(behavior='ignoreErrors')
            browser.close()
    print('PASS isolated sales profit and asynchronous dashboard browser acceptance')


if __name__ == '__main__':
    try:
        run()
    except Exception as exc:
        # Browser assertions and backend errors may contain values, URLs or authentication data.
        import traceback
        lines = [str(frame.lineno) for frame in traceback.extract_tb(exc.__traceback__) if frame.filename == __file__]
        print('FAIL', STAGE, type(exc).__name__, 'lines', '/'.join(lines))
        sys.exit(1)
