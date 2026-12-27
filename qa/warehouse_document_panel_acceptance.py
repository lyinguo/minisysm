"""Open real QA warehouse drafts in the current workspace and discard unsaved edits."""
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from acceptance import read_state
from movement_document_acceptance import MovementSuite
from navigation_browser_acceptance import ROOT
from work_tasks_acceptance import makeUser


def check_panel(page, suite, kind, path, identifier):
    api = '/transfer/report-documents/' + kind + '/' + identifier
    before = suite.store('GET', api)
    number = before['header']['number']
    address = ROOT + '/' + path
    page.goto(address, wait_until='domcontentloaded')
    report = page.locator('.warehouse-document-report:visible')
    search = report.get_by_placeholder('单据编号', exact=True)
    search.fill(number)
    with page.expect_response(lambda response: '/report-documents/' + kind + '?' in response.url
                              and number in response.url):
        search.press('Enter')
    rows = report.locator('tr.el-table__row:visible')
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text(number)
    menu = page.locator('.sidebar-menu')
    expect(menu).to_be_visible()
    original_menu = menu.element_handle()
    tabs = page.locator('.el-tabs__header .el-tabs__item')
    original_tabs = tabs.all_inner_texts()

    def same_workspace():
        expect(menu).to_be_visible()
        assert original_menu.evaluate('(el) => el.isConnected')
        assert page.url == address and len(page.context.pages) == 1
        assert tabs.all_inner_texts() == original_tabs

    with page.expect_response(lambda response: urlsplit(response.url).path.endswith(api)):
        rows.get_by_role('button', name='详情 / 编辑', exact=True).click()
    panel = report.locator('.warehouse-document-detail:visible')
    expect(panel.locator('.el-form input').first).to_have_value(number)
    expect(panel.locator('tr.el-table__row')).to_have_count(len(before['items']))
    expect(search).to_be_hidden()
    expect(page.locator('.el-dialog:visible')).to_have_count(0)
    same_workspace()
    back = panel.get_by_role('button', name='返回单据列表', exact=True)
    note = panel.locator('.el-form-item').filter(has_text='备注').locator('input')
    note.fill('QA unsaved note')
    back.click()
    prompt = page.locator('.el-message-box:visible')
    prompt.get_by_role('button', name='继续编辑').click()
    expect(prompt).to_be_hidden()
    expect(note).to_have_value('QA unsaved note')
    same_workspace()
    back.click()
    prompt.get_by_role('button', name='放弃修改').click()
    expect(panel).to_be_hidden()
    expect(search).to_be_visible()
    expect(search).to_have_value(number)
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text(number)
    same_workspace()
    assert suite.store('GET', api) == before, 'Discard changed the persisted draft'
    print('PASS', path, 'same sidebar, tabs, URL, draft, cancel, discard and filtered list')


def run():
    state = read_state()
    assert state['store_port'] == 18020 and state['basic_port'] == 18021
    assert state['gateway_port'] == 18001 and state['login_port'] == 18003
    suite = MovementSuite(state)
    admin = makeUser('0')
    suite.fixture()
    inbound, _ = suite.create_inbound()
    outbound, _ = suite.create_out()
    transfer = suite.save_doc('swap', suite.transfer_body())
    errors = []

    def isolated(route):
        req = route.request
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        path = urlsplit(req.url).path
        if path.startswith('/api/login/'):
            return route.fulfill(response=route.fetch(
                url='http://127.0.0.1:18001' + req.url[len(ROOT + '/api'):], max_redirects=0))
        if path.startswith('/api/'):
            if req.method != 'GET':
                errors.append('Unexpected write ' + path)
                return route.abort()
            endpoint = req.url[len(ROOT + '/api'):]
            if endpoint.startswith('/j2-store/'):
                endpoint = endpoint[len('/j2-store'):]
            if endpoint.startswith('/transfer/report-documents/'):
                return route.fulfill(json=suite.request('GET', endpoint, service='store'))
            if endpoint.startswith('/basic_information/warehouse/'):
                return route.fulfill(json=suite.request('GET', endpoint, service='basic'))
            return route.abort()
        if req.method in ('GET', 'HEAD'):
            return route.continue_()
        return route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1366, 'height': 800})
        page.set_default_timeout(18000)
        page.route('**/*', isolated)
        page.on('pageerror', lambda error: errors.append(error.name))
        page.goto(ROOT + '/login', wait_until='domcontentloaded')
        page.get_by_placeholder('请输入账号').fill(admin[1])
        page.get_by_placeholder('请输入密码').fill(admin[2])
        page.locator('.login-button').click()
        page.wait_for_url('**/dashboard')
        check_panel(page, suite, 'entry', 'other-inbound-report', inbound)
        check_panel(page, suite, 'extry', 'other-outbound-report', outbound)
        check_panel(page, suite, 'swap', 'transfer-order-report', transfer)
        browser.close()
    assert not errors, errors
    assert suite.inventory() == 10
    suite.untouched_money()


if __name__ == '__main__':
    run()
