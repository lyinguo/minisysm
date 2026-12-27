"""Committed role grants -> live login menu -> protected route. QA gateway only."""
import json
import uuid
from playwright.sync_api import sync_playwright
from acceptance import sql, literal
from work_tasks_acceptance import insert, state, call, makeUser
from work_tasks_browser_acceptance import login


def run():
    assert state['database'].startswith('psi_qa_') and state['gateway_port'] == 18001
    if sql(state, 'SELECT COUNT(*) FROM menu;') != '0':
        raise RuntimeError('Run with the dedicated empty menu fixture')
    group, category, allowed, denied, good, off, role = [uuid.uuid4().hex for _ in range(7)]
    try:
        for identifier, parent, path in [(group, '0', '/dashboard'), (category, group, '#group'),
                                         (allowed, category, '/customer-manage'), (denied, category, '/user-manage')]:
            insert('menu', id=identifier, pid=parent, name='QA ' + identifier[:6], key=identifier,
                   model=0, type=0, resource=path, sort=0)
        for identifier, mid, enabled in [(good, allowed, '1'), (off, denied, '0')]:
            insert('func_perm', id=identifier, mid=mid, name='QA menu check',
                   url='/qa/menu/' + identifier, sort=0, is_enable=enabled)
        # A forged parent ID or disabled function must not grant the settings page.
        root = json.dumps([dict(id=denied, children=[dict(id=denied, fun=[dict(id=good), dict(id=off)])])])
        insert('role', id=role, name='QA menu ' + role[:7], root=root, auth='{}', keyword='QA_' + role[:10])
        user, admin = makeUser(role), makeUser('0')

        def read(person, path):
            status, result = call(person[-1], '/login/' + path)
            assert status == 200 and result.get('code') == 10000, (status, result.get('code'))
            return result['data']

        assert 'ROLE_ADMIN' not in read(user, 'current-user')['roles']
        assert 'ROLE_ADMIN' in read(admin, 'current-user')['roles']
        assert '/user-manage' in json.dumps(read(admin, 'get-menus'))
        menus = json.dumps(read(user, 'get-menus'))
        assert '/customer-manage' in menus and '/user-manage' not in menus
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                errors = login(page, user)
                page.wait_for_url('http://localhost:3000/dashboard')
                page.locator('.sidebar-menu').get_by_text('QA ' + category[:6], exact=True).wait_for()
                page.goto('http://localhost:3000/user-manage', wait_until='domcontentloaded')
                page.wait_for_url('http://localhost:3000/forbidden')
                assert not errors, errors
            finally:
                page.unroute_all(behavior='wait')
                browser.close()
        sql(state, "UPDATE role SET root='[]' WHERE id=" + literal(role) + ';')
        assert read(user, 'get-menus') == []
        print('PASS admin, selected function, disabled function, direct URL denial, revocation')
    finally:
        for table, ids in [('func_perm', [good, off]), ('menu', [denied, allowed, category, group])]:
            for key in ids:
                sql(state, 'DELETE FROM ' + table + ' WHERE id=' + literal(key) + ';')


if __name__ == '__main__':
    run()
