"""Exercise the browser against the isolated gateway, with no writes to normal services."""
import uuid

from playwright.sync_api import expect, sync_playwright

from work_tasks_acceptance import call, makeRole, makeUser, state


def login(page, user):
    errors = []
    page.set_default_timeout(15000)
    page.on('pageerror', lambda e: errors.append(str(e)[:100]))

    def isolate(route):
        req = route.request
        if req.url.startswith('http://localhost:3000/api/'):
            url = req.url.split('/api/', 1)[1]
            customer_read = req.method == 'GET' and url.split('?', 1)[0] in {
                'basic_information/customer/query-all', 'basic_information/customer/query-one',
                'basic_information/customer/ownership-options',
            }
            if not (url.startswith('login/') or url.startswith('basic_information/tasks') or customer_read):
                return route.abort()
            return route.fulfill(response=route.fetch(url='http://127.0.0.1:18001/' + url, max_redirects=0))
        if req.url.startswith('http://localhost:3000/') and req.method == 'GET':
            return route.continue_()
        return route.abort()

    page.route('**/*', isolate)
    page.goto('http://localhost:3000/login', wait_until='domcontentloaded')
    page.get_by_placeholder('请输入账号').fill(user[1])
    page.get_by_placeholder('请输入密码').fill(user[2])
    page.locator('.login-button').click()
    return errors


def exercise(page, user, suffix):
    errors = login(page, user)
    page.locator('.task-row').first.wait_for()
    assert page.url.endswith('/work-tasks')
    expect(page.locator('.task-row')).to_have_count(1)
    expect(page.locator('.task-row')).to_contain_text(suffix)
    expect(page.get_by_text('转交', exact=True)).to_have_count(0)
    expect(page.get_by_text('系统配置', exact=True)).to_have_count(0)
    expect(page.get_by_text('当前用户暂无菜单权限', exact=False)).to_have_count(0)
    page.get_by_text('跟进', exact=True).click()
    page.get_by_placeholder('记录最近一次联系结果和下一步安排').fill('QA done')
    page.get_by_text('保存跟进', exact=True).click()
    expect(page.locator('.task-row .note')).to_have_text('QA done')
    page.get_by_text('待跟进', exact=True).click()
    expect(page.locator('.task-row')).to_have_count(0)
    page.set_viewport_size({'width': 390, 'height': 840})
    page.goto('http://localhost:3000/supplier-manage', wait_until='domcontentloaded')
    expect(page.locator('.task-row .note')).to_have_text('QA done')
    assert page.url.endswith('/work-tasks') and not errors
    print('PASS personal login, private list, persisted note, state filter, phone and direct URL redirect')


def transfer(page, admin, user, target, suffix, customer_id):
    errors = login(page, admin)
    page.wait_for_url('**/dashboard')
    queues = page.locator('nav[aria-label="按业务查看待办"] button')
    expect(queues).to_have_count(7,timeout=15000)
    queues.filter(has_text='待收货').click()
    page.wait_for_url('**/work-tasks?state=receive')
    expect(page.locator('.switch button[aria-pressed=true]')).to_have_text('待收货')
    page.goto('http://localhost:3000/work-tasks', wait_until='domcontentloaded')
    rows = page.locator('.task-row')
    rows.first.wait_for()
    search = page.get_by_placeholder('搜索名称或编号')
    search.fill(suffix)
    search.press('Enter')
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text(user[1])
    rows.get_by_text('转交', exact=True).click()
    recipient = page.locator('.editor .el-select')
    recipient.click()
    recipient.locator('input').fill(target[1])
    page.locator('.el-select-dropdown__item:visible').filter(has_text=target[1]).click()
    page.get_by_text('确认转交', exact=True).click()
    expect(rows).to_contain_text(target[1])
    for person, total in [(user, 0), (target, 1)]:
        status, result = call(person[3], '/basic_information/tasks?keyword=' + suffix)
        assert status == 200 and result['data']['total'] == total
    rows.get_by_text('查看来源').click()
    source = page.locator('.el-table__row')
    expect(source).to_have_count(1)
    expect(source).to_contain_text(target[1])
    with page.expect_response('**/customer/query-one*') as detail:
        source.get_by_text('编辑', exact=True).click()
    assert detail.value.json()['data']['id'] == customer_id and not errors
    print('PASS admin transfer, independent owner lists and opening the exact reassigned customer')


def run():
    role = makeRole()
    user, target = makeUser(role), makeUser(role)
    admin = makeUser('0')  # disposable administrator in the isolated database
    suffix = 'QAB' + uuid.uuid4().hex[:10]
    payload = dict(name=suffix, py='qa', frame=state['frame_id'], user=user[0], category='QA',
                   grade='QA', data='', bank='', account='', tax='', contacts='[]')
    status, result = call(admin[3], '/basic_information/customer/add-customer', payload)
    assert status == 200 and result['code'] == 10000
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(), user, suffix)
            transfer(browser.new_page(), admin, user, target, suffix, result['data'])
        finally:
            browser.close()


if __name__ == '__main__':
    run()
