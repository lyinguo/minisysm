"""Run the workspace in two temporary Chromium tabs at localhost:3000.

Real operations are limited to login and reads. Both renewal outcomes, the
second identity and reordered replies are simulated by intercepting requests.
"""
import re
import time
from collections import Counter
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from navigation_browser_acceptance import ROOT, sign_in
from workspace_cache_acceptance import CUSTOMERS, OWNERS, SUPPLIERS

LOGIN = '/api/login/auth-login'
RENEW = '/api/login/refresh-token'
WHO = '/api/login/current-user'
TASKS = '/api/basic_information/tasks'


def run():
    reads, blocked, errors = Counter(), [], []
    modes, held, snapshots = {}, {}, {}

    def guard(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            return route.abort()
        if path == '/api/login/logout' or (
                req.method not in ('GET', 'HEAD') and not (req.method == 'POST' and path in (LOGIN, RENEW))):
            blocked.append(path)
            return route.abort()
        if not path.startswith('/api/'):
            return route.continue_()
        tab = 'left' if req.frame.page == left else 'right'
        key = (tab, path)
        reads[key] += 1
        mode = modes.pop(key, None)
        if mode == 'pause':
            held[key] = route
            return
        if mode == '401':
            return route.fulfill(status=401, json={'code': 401})
        if mode == 'expired':
            return route.fulfill(json={'code': 401, 'data': 'Jwt expired at QA'})
        if mode == 'reject':
            return route.fulfill(json={'code': 9999, 'message': 'expired (mock)'})
        if path == RENEW:
            blocked.append(path)
            return route.abort()
        if path == LOGIN and tab == 'right':
            return route.fulfill(json={'code': 10000, 'data': dict(token='qa.mock.second', refreshToken='qa.second.value')})
        auth = req.headers.get('authorization', '')
        if auth == 'Bearer qa.mock.second':
            user = dict(id='qa-2', username='QA-SECOND', roles=['ROLE_PSI_FOLLOWUP'])
            me = dict(id='qa-2', name='QA-SECOND', login='QA-SECOND', department='QA')
            task = dict(admin=False, me=me, total=0, rows=[])
            return route.fulfill(json={'code': 10000, 'data': {WHO: user, TASKS: task}.get(path, [])})
        if auth == 'Bearer qa.mock.renewed':
            return route.fulfill(json=snapshots.get(path, {'code': 10000, 'data': []}))
        return route.continue_()

    def success(page, path):
        return page.expect_response(lambda res: urlsplit(res.url).path == path and res.ok)

    def wait_held(page, key):
        deadline = time.monotonic() + 15
        while key not in held:
            assert time.monotonic() < deadline, key
            page.wait_for_timeout(70)
        return held.pop(key)

    def open_tab(page, label, target, path):
        box = page.locator('.navigation-search input').first
        box.click()
        box.fill(label)
        with success(page, path) as result:
            page.locator('.navigation-search__label:visible').filter(has_text=re.compile('^' + label + '$')).first.click()
        snapshots[path] = result.value.json()
        page.wait_for_url(ROOT + '/' + target)
        page.wait_for_load_state('networkidle')

    def refresh(page):
        page.get_by_role('button', name='刷新当前页面').click()
        page.get_by_role('button', name='重新加载', exact=True).click()

    def check_login(page):
        page.wait_for_url(ROOT + '/login')
        expect(page.locator('.login-button')).to_be_visible()
        expect(page.locator('.route-page-content')).to_have_count(0)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            context = browser.new_context(viewport={'width': 1366, 'height': 820}, service_workers='block')
            left, right = context.new_page(), context.new_page()
            context.route('**/*', guard)
            for page in (left, right):
                page.on('pageerror', lambda err: errors.append(err.name))
                page.set_default_timeout(22000)
            left.goto(ROOT + '/login', wait_until='domcontentloaded')
            sign_in(left)
            left.locator('.dashboard-section-heading').first.wait_for()
            assert left.evaluate("!!localStorage.getItem('psi.loginInstance')")
            with success(right, CUSTOMERS), success(right, OWNERS):
                right.goto(ROOT + '/customer-manage', wait_until='domcontentloaded')
            right.locator('.navigation-search').wait_for()
            right.wait_for_load_state('networkidle')
            print('PASS one real login, two independent workspaces')

            with success(left, OWNERS) as owners:
                open_tab(left, '客户管理', 'customer-manage', CUSTOMERS)
            snapshots[OWNERS] = owners.value.json()
            open_tab(left, '供应商管理', 'supplier-manage', SUPPLIERS)
            assert reads['left', OWNERS] == reads['right', OWNERS] == 1
            assert reads['left', SUPPLIERS] == reads['left', CUSTOMERS] == 1
            assert all(data.get('code') == 10000 for data in snapshots.values())
            with success(left, OWNERS), success(left, SUPPLIERS):
                refresh(left)
            left.wait_for_load_state('networkidle')
            assert reads['left', OWNERS] == reads['left', SUPPLIERS] == 2
            print('PASS shared metadata, fresh supplier list and explicit workspace refresh')

            modes['left', OWNERS] = 'pause'
            refresh(left)
            delayed = wait_held(left, ('left', OWNERS))
            right.evaluate("localStorage.setItem('psi.optionsChanged', 'qa-change')")
            with success(left, OWNERS), success(left, SUPPLIERS):
                refresh(left)
            assert reads['left', OWNERS] == 4
            delayed.fulfill(json={'code': 10000, 'data': dict(organizations=[], users=[])})
            left.wait_for_load_state('networkidle')
            assert reads['left', OWNERS] == 4
            assert not left.locator('.route-page-content .el-alert--error:visible').count()
            print('PASS late pre-refresh reply does not trigger an extra reload')

            # Both tabs start with an expired token. The right tab successfully renews
            # while the left tab still has a renewal and a supplier request in flight.
            for tab in ('left', 'right'):
                modes[tab, OWNERS] = 'expired'
                modes[tab, RENEW] = 'pause'
            modes['left', SUPPLIERS] = 'pause'
            modes['right', CUSTOMERS] = '401'
            refresh(left)
            slow = wait_held(left, ('left', RENEW))
            old = wait_held(left, ('left', SUPPLIERS))
            refresh(right)
            fast = wait_held(right, ('right', RENEW))
            assert reads['left', RENEW] == reads['right', RENEW] == 1
            with success(right, CUSTOMERS), success(right, OWNERS):
                fast.fulfill(json={'code': 10000, 'data': dict(token='qa.mock.renewed', refreshToken='qa.second.value')})
            right.wait_for_load_state('networkidle')
            with success(left, OWNERS):
                slow.fulfill(status=401, json={'code': 401})
            count = reads['left', SUPPLIERS]
            with success(left, SUPPLIERS):
                old.fulfill(json={'code': 401, 'message': 'expired (mock)'})
            left.wait_for_load_state('networkidle')
            for page in (left, right):
                assert page.evaluate("localStorage.getItem('token') === 'qa.mock.renewed'")
                expect(page.locator('.navigation-search')).to_be_visible()
            assert reads['left', RENEW] == reads['right', RENEW] == 1
            assert reads['left', SUPPLIERS] == count + 1
            print('PASS concurrent expiry, late renewal rejection and late business 401 retry')

            modes['left', SUPPLIERS] = '401'
            modes['left', RENEW] = 'reject'
            refresh(left)
            check_login(left)
            check_login(right)
            assert not left.evaluate("!!localStorage.getItem('token')")
            print('PASS failed renewal signs both disposable tabs out')

            sign_in(left)
            left.locator('.dashboard-section-heading').first.wait_for()
            right.get_by_placeholder('请输入账号').fill('QA-SECOND')
            right.get_by_placeholder('请输入密码').fill('qa-input')
            right.locator('.login-button').click()
            right.wait_for_url(ROOT + '/work-tasks')
            expect(right.locator('.user-name')).to_have_text('QA-SECOND')
            check_login(left)
            assert left.evaluate("localStorage.getItem('token') === 'qa.mock.second'")
            assert not blocked and not errors, (blocked, errors)
            print('PASS second login closes the previous workspace without erasing the new login')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
