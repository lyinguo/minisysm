"""Read-only pagination regression on local Vite. Needs at least 41 suppliers."""
import os
import re
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import expect, sync_playwright

ROOT = 'http://localhost:3000'
PATH = '/api/basic_information/supplier/querySupplierList'


def exercise(page):
    errors = []
    page.on('pageerror', lambda error: errors.append(error.name))
    page.set_default_timeout(15000)

    def readonly(route):
        req = route.request
        if req.url.startswith(ROOT + '/') and (req.method in ('GET', 'HEAD') or
                                                 req.url == ROOT + '/api/login/auth-login'):
            route.continue_()
        else:
            route.abort()

    page.route('**/*', readonly)
    page.goto(ROOT + '/login', wait_until='domcontentloaded')
    page.get_by_placeholder('请输入账号').fill(os.environ['PSI_USERNAME'])
    page.get_by_placeholder('请输入密码').fill(os.environ['PSI_PASSWORD'])
    page.locator('.login-button').click()
    page.locator('.dashboard-section-heading').first.wait_for()
    grid = page.locator('.supplier-page')
    pager = grid.locator('.supplier-pager')
    jump = pager.locator('.page-jump input')
    rows = grid.locator('.el-table__body .el-table__row')
    scroll = grid.locator('.el-table__body-wrapper .el-scrollbar__wrap').first

    def number(n):
        return pager.locator('li.number').filter(has_text=re.compile('^' + str(n) + '$'))

    def verify(index, size, action):
        def matches(response):
            url = urlsplit(response.url)
            args = parse_qs(url.query)
            return (url.path == PATH and args.get('pageIndex') == [str(index)]
                    and args.get('pageSize') == [str(size)])
        with page.expect_response(matches) as result:
            action()
        body = result.value.json()
        assert body['code'] == 10000
        data = body['data']
        assert int(data['pageIndex']) == index and int(data['pageSize']) == size
        expect(pager.locator('.el-pager .is-active')).to_have_text(str(index))
        expect(jump).to_have_value(str(index))
        expect(pager.locator('.page-summary')).to_contain_text('共 ' + str(data['total']) + ' 条')
        expect(rows).to_have_count(len(data['rows']))
        if data['rows']:
            assert rows.locator('td:nth-child(3) .cell').all_text_contents() == [item['number'] for item in data['rows']]
        assert scroll.evaluate('el => el.scrollTop') == 0
        return data

    first = verify(1, 20, lambda: page.goto(ROOT + '/supplier-manage', wait_until='domcontentloaded'))
    assert int(first['total']) > 40, 'Need at least 41 suppliers to verify three pages'
    for width, height in [(1024, 700), (1366, 660), (1912, 950)]:
        page.set_viewport_size({'width': width, 'height': height})
        expect(number(2)).to_be_in_viewport(ratio=1)
    scroll.evaluate('el => el.scrollTop = el.scrollHeight')
    verify(2, 20, number(2).click)
    verify(3, 20, number(3).click)
    verify(2, 20, pager.locator('.btn-prev').click)
    verify(3, 20, pager.locator('.btn-next').click)
    jump.fill('1')
    verify(1, 20, pager.locator('.page-jump button').click)
    jump.fill('3')
    verify(3, 20, lambda: jump.press('Enter'))
    jump.fill('1')
    verify(2, 20, number(2).click)
    print('PASS page numbers, arrows, jump button, Enter, blur and scroll reset')

    pager.locator('.page-size').click()
    verify(1, 30, page.locator('.el-select-dropdown__item:visible').filter(has_text='30 条/页').first.click)
    verify(2, 30, number(2).click)
    search = grid.get_by_placeholder('供应商编号', exact=True)
    search.fill(first['rows'][0]['number'])
    filtered = verify(1, 30, lambda: search.press('Enter'))
    assert filtered['rows'] and int(filtered['total']) <= int(first['total'])
    jump.fill('0')
    pager.locator('.page-jump button').click()
    expect(jump).to_have_value('1')
    expect(page.locator('.el-message--warning').last).to_contain_text('整数页码')
    verify(1, 30, grid.get_by_role('button', name='重置', exact=True).click)
    assert not errors, errors
    print('PASS page size, filtered page 1, invalid jump and reset with API row comparison')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(viewport={'width': 1440, 'height': 900}))
        finally:
            browser.close()
