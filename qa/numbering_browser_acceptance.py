"""Browser acceptance for document numbers. All number reads and writes use isolated C1."""
from urllib.parse import urlsplit
import uuid

from playwright.sync_api import expect, sync_playwright

from acceptance import Suite, literal, read_state, sql
from navigation_browser_acceptance import ROOT, sign_in


PREFIX = '/api/c1-systemparameters/number-type/'


def check_service(state, suite):
    # Confirm the running C1 service can read a unique row in this particular QA schema.
    marker = 'QA' + uuid.uuid4().hex[:16]
    sql(state, f"INSERT INTO number(number_type, number, create_time) VALUES({literal(marker)},17,'20241011')")
    try:
        data = suite.success('GET', '/number-type/query-all?NumberType=' + marker + '&pageIndex=1&pageSize=10')
        if data['total'] != 1 or data['rows'][0]['numberType'] != marker or data['rows'][0]['number'] != 17:
            raise RuntimeError('Unable to verify isolated number service')
    finally:
        sql(state, f'DELETE FROM number WHERE number_type={literal(marker)}')


def exercise(page, state, suite):
    writes = []
    errors = []

    def intercept(route):
        req = route.request
        url = urlsplit(req.url)
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        if url.path.startswith(PREFIX):
            action = url.path[len(PREFIX):]
            if (req.method, action) not in {('GET', 'query-all'), ('POST', 'get-number'), ('DELETE', 'remove-number')}:
                return route.abort()
            body = req.post_data_json if req.post_data else None
            if req.method != 'GET':
                writes.append((req.method, body))
            path = '/number-type/' + action + ('?' + url.query if url.query else '')
            return route.fulfill(json=suite.request(req.method, path, body))
        if req.method in ('GET', 'HEAD') or (req.method == 'POST' and url.path == '/api/login/auth-login'):
            return route.continue_()
        return route.abort()

    page.route('**/*', intercept)
    page.on('pageerror', lambda error: errors.append(error.name))
    page.set_default_timeout(15000)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    sign_in(page)
    page.locator('.dashboard-section-heading').first.wait_for()
    page.goto(ROOT + '/doc-numbering', wait_until='domcontentloaded')
    # Capture the copy action inside this test tab only, without changing the user's clipboard.
    page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {
        value: {writeText: async text => {window.copiedNumber = text}}
    }) && true""")
    panel = page.locator('.number-center')
    table = panel.locator('.el-table__body')
    rows = table.locator('tr.el-table__row')
    expect(rows).to_have_count(10)
    expect(panel.locator('.count')).to_have_text('共 10 条')
    expect(panel).not_to_contain_text('CGDD-0')
    assert not writes
    panel.get_by_role('button', name='生成编号').click()
    issued = panel.locator('.issued .code')
    expect(issued).to_be_visible()
    code = issued.inner_text()
    panel.get_by_text('复制编号', exact=True).click()
    assert page.evaluate('window.copiedNumber') == code
    assert writes == [('POST', {'NumberType': 'CGDD'})]
    persisted = sql(state, "SELECT create_time FROM number WHERE number_type='CGDD' AND number=11").splitlines()[-1]
    assert len(persisted) == 8 and code == 'CGDD' + persisted + '11'
    expect(rows.first.locator('.code')).to_have_text(code)
    expect(rows.first).to_contain_text(persisted[:4] + '-' + persisted[4:6] + '-' + persisted[6:])
    panel.locator('.el-pager li').get_by_text('2', exact=True).click()
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text('CGDD202410111')
    search = panel.get_by_placeholder('搜索编号或流水号')
    search.fill(code.lower())
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text(code)
    search.fill('does-not-exist')
    panel.get_by_text('清空搜索', exact=True).click()
    expect(rows).to_have_count(10)
    panel.get_by_text('刷新', exact=True).click()
    expect(panel.locator('.count')).to_have_text('共 11 条')
    rows.first.get_by_text('删除', exact=True).click()
    page.locator('.el-message-box').get_by_text('取消', exact=True).click()
    assert len(writes) == 1
    rows.first.get_by_text('删除', exact=True).click()
    page.locator('.el-message-box').get_by_text('确认删除', exact=True).click()
    expect(panel.locator('.count')).to_have_text('共 10 条')
    expect(issued).to_have_count(0)
    assert writes[-1] == ('DELETE', {'numberType': 'CGDD', 'number': 11, 'create_time': persisted})
    assert sql(state, "SELECT COUNT(*) FROM number WHERE number_type='CGDD' AND number=11").splitlines()[-1] == '0'
    panel.locator('.el-select').first.click()
    page.locator('.el-select-dropdown__item:visible').filter(has_text='销售订单').click()
    expect(panel.get_by_text('暂无销售订单编号')).to_be_visible()
    expect(panel).not_to_contain_text(code)
    assert len(writes) == 2 and not errors, errors
    print('PASS generation, database and history match, paging, filtering, cancel, deletion and type switch')


def main():
    state = read_state()
    if state['c1_port'] != 18091 or state['oauth_port'] != 18002:
        raise RuntimeError('Expected isolated OAuth and number service')
    suite = Suite(state)
    check_service(state, suite)
    if sql(state, "SELECT COUNT(*) FROM number WHERE number_type IN ('CGDD','XSDD')").splitlines()[-1] != '0':
        raise RuntimeError('Test requires unused QA sequences for CGDD and XSDD')
    seeds = ["('CGDD',0,'0000')"] + [f"('CGDD',{n},'20241011')" for n in range(1, 11)]
    sql(state, 'INSERT INTO number(number_type, number, create_time) VALUES' + ','.join(seeds))
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                exercise(browser.new_page(viewport={'width': 1280, 'height': 860}), state, suite)
            finally:
                browser.close()
    finally:
        sql(state, "DELETE FROM number WHERE number_type='CGDD' AND ((number=0 AND create_time='0000') "
                   "OR (number BETWEEN 1 AND 10 AND create_time='20241011'))")


if __name__ == '__main__':
    main()
