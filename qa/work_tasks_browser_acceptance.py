"""Exercise the browser against the isolated gateway, with no writes to normal services."""
import uuid

from playwright.sync_api import expect, sync_playwright

from acceptance import authenticate_isolated
from work_tasks_acceptance import call, makeRole, makeUser, state


def exercise(page, user, suffix):
    errors = []
    page.set_default_timeout(15000)
    page.on('pageerror', lambda e: errors.append(str(e)[:100]))

    def isolate(route):
        req = route.request
        if req.url.startswith('http://localhost:3000/api/'):
            url = req.url.split('/api/', 1)[1]
            if not (url.startswith('login/') or url.startswith('basic_information/tasks')):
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


def run():
    user = makeUser(makeRole())
    _, admin, _ = authenticate_isolated(state, registered=True)
    suffix = 'QAB' + uuid.uuid4().hex[:10]
    payload = dict(name=suffix, py='qa', frame=state['frame_id'], user=user[0], category='QA',
                   grade='QA', data='', bank='', account='', tax='', contacts='[]')
    status, result = call(admin, '/basic_information/customer/add-customer', payload)
    assert status == 200 and result['code'] == 10000
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(), user, suffix)
        finally:
            browser.close()


if __name__ == '__main__':
    run()
