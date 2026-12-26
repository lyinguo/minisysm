"""Check the compiled login dialog on localhost. Only the challenge image request is allowed."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

from navigation_browser_acceptance import ROOT


def run():
    site = Path(os.environ['PSI_QA_BUILD']).resolve()
    site.relative_to((Path(__file__).resolve().parent / 'runtime').resolve())
    assert (site / 'index.html').is_file()
    errors, blocked = [], []
    opens = 0

    def route_local(route):
        nonlocal opens
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ROOT + '/'):
            blocked.append('non-local request')
            return route.abort()
        if req.method == 'GET' and path.startswith('/static/'):
            target = (site / path.lstrip('/')).resolve()
            target.relative_to(site)
            return route.fulfill(path=target)
        if req.resource_type == 'document' and path == '/login':
            return route.fulfill(path=site / 'index.html')
        if req.method == 'POST' and path == '/api/captcha/get':
            opens += 1
            if opens == 1:
                return route.fulfill(status=503, json={'message': 'Unavailable'})
            return route.continue_()
        if req.method not in ('GET', 'HEAD'):
            blocked.append('unexpected write')
            return route.abort()
        return route.continue_()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(service_workers='block')
            page.on('pageerror', lambda error: errors.append(error.name))
            page.route('**/*', route_local)
            page.set_default_timeout(12000)
            page.goto(ROOT + '/login', wait_until='domcontentloaded')
            assert page.locator('script[src^="/static/"]').count()
            page.get_by_placeholder('请输入账号').fill('qa-form')
            page.get_by_placeholder('请输入密码').fill('qa-placeholder')
            login = page.locator('.login-button')
            login.click()
            retry = page.get_by_role('button', name='重新加载验证码')
            expect(retry).to_be_visible()
            assert opens == 1
            print('PASS failed image shows a retry button and never submits login')
            for trigger in (retry, login):
                with page.expect_response(ROOT + '/api/captcha/get') as response:
                    trigger.click()
                assert response.value.ok and response.value.json()['repCode'] == '0000'
                page.wait_for_function("() => document.querySelector('.verify-img-panel img')?.naturalWidth > 0")
                expect(page.locator('.verify-msg')).to_contain_text('请依次点击')
                page.locator('.verifybox-close').click()
                expect(page.locator('.verify-img-panel')).to_have_count(0)
            assert opens == 3 and not errors and not blocked, (opens, errors, blocked)
            print('PASS local verification image, close and reopen. No login or verification submitted.')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
