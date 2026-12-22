"""Real organization writes only via the isolated C1 service. Run with --browser for UI."""
import argparse
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlsplit

from acceptance import Suite, literal, read_state, sql

BASE = '/organization/'


def payload(name, parent, sort=0, remark=""):
    return dict(name=name, pid=parent, sort=sort, remark=remark)


def flatten(tree):
    for row in tree:
        yield row
        yield from flatten(row.get('children') or [])


def exercise(suite):
    tag = 'QA' + uuid.uuid4().hex[:10]
    parent = suite.state['frame_id']
    path = lambda identifier: BASE + 'update?id=' + quote(identifier)
    remove = lambda identifier: BASE + 'delete?id=' + quote(identifier)
    def deny(method, endpoint, data=None):
        result = suite.request(method, endpoint, data)
        assert result.get('code') != 10000, 'unexpected write at ' + endpoint
        return result['message']
    def current(identifier):
        return suite.success('GET', BASE + 'detail?id=' + quote(identifier))
    def assert_name(identifier, value):
        assert sql(suite.state, 'SELECT name FROM frame WHERE id=' + literal(identifier)) == value

    name = tag + "业务部"
    org = suite.success('POST', BASE + 'add', payload('　' + name + '  ', parent, remark="O'Brien"))
    assert_name(org, name)
    assert current(org)['name'] == name
    assert current(org)['remark'] == "O'Brien"
    child = suite.success('POST', BASE + 'add', payload(tag + '分组', org))
    for other in [name, name.lower(), name + ' ', tag + '业　务部', tag + '业 务部']:
        assert '重复' in deny('POST', BASE + 'add', payload(other, child))
    for invalid in ['', '   ', '　', '长' * 33]:
        deny('POST', BASE + 'add', payload(invalid, parent))
    deny('POST', BASE + 'add', payload(tag + '孤立', 'missing-' + tag))
    deny('POST', BASE + 'add', payload(tag + '额外根', ''))
    deny('POST', BASE + 'add', payload(tag + '额外根', '0'))
    deny('POST', BASE + 'add', payload(tag + '排序', parent, -1))
    deny('PUT', path(child), payload(name, parent))
    deny('PUT', path(org), payload(name, org))
    deny('PUT', path(org), payload(name, child))
    deny('DELETE', remove(org))
    assert current(child)['pid'] == org and current(org)['pid'] == parent
    assert_name(child, tag + '分组')
    print('PASS global duplicates, whitespace, quotes, invalid names and parents, cycle and child deletion guards')

    edited = payload(tag + "O'Brien", parent)
    for _ in range(2):
        assert suite.success('PUT', path(org), edited) == org
    assert_name(org, edited['name'])
    assert current(child)['pid'] == org
    for endpoint in ('query-by-list', 'tree'):
        tree = suite.success('GET', BASE + endpoint)
        ids = [item['id'] for item in flatten(tree)]
        assert len(set(ids)) == len(ids) == int(sql(suite.state, 'SELECT COUNT(*) FROM frame'))
        assert any(row['id'] == org and row['name'] == edited['name'] and
                   child in [r['id'] for r in row['children']] for row in flatten(tree))
    print('PASS rename keeps ID, nested structure and both user and organization trees consistent')

    concurrent = tag + '并发'
    def add(i):
        return suite.request('POST', BASE + 'add', payload(concurrent, org if i % 2 else parent))
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(add, range(4)))
    winners = [r['data'] for r in responses if r['code'] == 10000]
    assert len(winners) == 1
    assert sql(suite.state, 'SELECT COUNT(*) FROM frame WHERE name=' + literal(concurrent)) == '1'
    print('PASS four competing creates under different parents persist exactly once')
    for identifier in [winners[0], child, org]:
        assert suite.success('DELETE', remove(identifier))
        assert sql(suite.state, 'SELECT COUNT(*) FROM frame WHERE id=' + literal(identifier)) == '0'
    print('PASS delete unreferenced leaves and verify persistence')
    bound = suite.success('POST', BASE + 'add', payload(tag + '账号归属', parent))
    uid, _, before = suite.new_user(frame=bound)
    deny('DELETE', remove(bound))
    assert suite.success('PUT', path(bound), payload(tag + '账号改名', parent)) == bound
    assert before['frame'] == bound and before == suite.user_row(uid)
    assert_name(bound, tag + '账号改名')
    print('PASS account blocks deletion and retains ID, role and organization after rename')


def browser_check(suite):
    from playwright.sync_api import sync_playwright, expect
    from navigation_browser_acceptance import sign_in
    root = 'http://127.0.0.1:3000'
    tag = 'QA' + uuid.uuid4().hex[:10]
    parent = suite.success('POST', BASE + 'add', payload(tag + '上级', suite.state['frame_id']))
    requests, errors, blocked = [], [], []
    def intercept(route):
        request = route.request
        url = urlsplit(request.url)
        if not request.url.startswith(root + '/'):
            return route.abort()
        if url.path.startswith('/api/c1-systemparameters/organization/'):
            path = url.path[len('/api/c1-systemparameters'):] + ('?' + url.query if url.query else '')
            data = request.post_data_json if request.post_data else None
            result = suite.request(request.method, path, data)
            requests.append((request.method, url.path, result.get('code')))
            return route.fulfill(json=result)
        if request.method in ('GET', 'HEAD') or (url.path == '/api/login/auth-login' and request.method == 'POST'):
            return route.continue_()
        blocked.append(url.path)
        return route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1366, 'height': 900})
        page.set_default_timeout(22000)
        page.on('pageerror', lambda error: errors.append(error.name))
        page.route('**/*', intercept)
        page.goto(root + '/login', wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        page.goto(root + '/org-structure', wait_until='domcontentloaded')
        search = page.get_by_placeholder('搜索组织名称、上级或标识')
        search.fill(parent)
        rows = page.locator('.org-row')
        expect(rows).to_have_count(1, timeout=20000)
        expect(rows.first.locator('code')).to_have_text(parent)
        rows.first.get_by_text('加下级', exact=True).click()
        form = page.get_by_role('dialog')
        field = form.get_by_placeholder('例如 华东采购部')
        field.fill(tag.lower() + ' 上级')
        form.get_by_text('保存', exact=True).click()
        expect(form.get_by_text('重复', exact=False).first).to_be_visible()
        assert not any(method == 'POST' for method, _, _ in requests)
        child = tag + '运营'
        field.fill(child)
        form.get_by_text('保存', exact=True).click()
        expect(form).not_to_be_visible(timeout=20000)
        search.fill(child)
        expect(rows).to_have_count(1, timeout=20000)
        child_id = rows.first.locator('code').inner_text()
        assert sql(suite.state, 'SELECT pid FROM frame WHERE id=' + literal(child_id)) == parent
        rows.first.get_by_text('编辑', exact=True).click()
        expect(form.locator('code')).to_have_text(child_id)
        field.fill(tag + '华北运营')
        form.get_by_text('保存', exact=True).click()
        expect(form).not_to_be_visible(timeout=20000)
        search.fill(child_id)
        expect(rows).to_have_count(1, timeout=20000)
        expect(rows.first.locator('b')).to_have_text(tag + '华北运营', timeout=20000)
        for width in (1366, 390):
            page.set_viewport_size({'width': width, 'height': 850})
            assert rows.first.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        rows.first.get_by_text('删除', exact=True).click()
        page.locator('.el-message-box').get_by_role('button', name='删除', exact=True).click()
        expect(rows).to_have_count(0, timeout=20000)
        assert sql(suite.state, 'SELECT COUNT(*) FROM frame WHERE id=' + literal(child_id)) == '0'
        assert [m for m, _, _ in requests if m != 'GET'] == ['POST', 'PUT', 'DELETE']
        assert not errors and not blocked, (errors, blocked)
        browser.close()
    assert suite.success('DELETE', BASE + 'delete?id=' + quote(parent))
    print('PASS UI search, duplicate blocked before submit, child creation/rename/delete, desktop and mobile widths')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    state = read_state()
    assert state['c1_port'] == 18091 and state['oauth_port'] == 18002
    suite = Suite(state)
    exercise(suite)
    if args.browser:
        browser_check(suite)
