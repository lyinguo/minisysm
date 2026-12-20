"""Customer ownership via real isolated OAuth, basic information HTTP and MySQL."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
import re
from uuid import uuid4
from acceptance import Suite, literal, read_state, sql

BASE = '/basic_information/customer/'


def run():
    state = read_state()
    assert state['basic_port'] == 18021
    suite = Suite(state)

    def call(action, method='GET', payload=None, reject=False, **params):
        path = BASE + action + ('?' + urlencode(params) if params else '')
        reply = suite.request(method, path, payload, 'basic')
        if reject:
            assert reply.get('code') != 10000, action
        else:
            assert reply.get('code') == 10000, (action, reply.get('code'))
            return reply['data']

    with suite.opener.open('http://127.0.0.1:18021' + BASE + 'ownership-options') as response:
        import json
        guest = json.load(response)
        assert guest['code'] != 10000 and not guest.get('data')
    directory = call('ownership-options')
    organizations = {item['id'] for item in directory['organizations']}
    users = {item['id']: item for item in directory['users']}
    assert all(set(u) == {'id', 'name', 'frame', 'login'} for u in users.values())
    assert all({'id', 'name'} <= set(f) <= {'id', 'name', 'pid'} for f in directory['organizations'])
    first = users[directory['currentUserId']]
    assert first['frame'] in organizations
    second = next(u for u in users.values() if u['frame'] in organizations and u['frame'] != first['frame'])
    print('PASS authenticated minimal directory, current user and two real departments')

    prefix = 'QAC' + uuid4().hex[:14]
    def customer(index):
        number = prefix + str(index)
        return dict(name=number, py=number, number=number, frame=first['frame'], user=first['id'],
                    category='QA', grade='QA', data='QA note', bank='QA bank', account='001',
                    tax='002', contacts='[{"name":"QA contact","phone":"003"}]')

    def listed(**params):
        return call('query-all', name=prefix, pageSize=20, pageIndex=1, **params)

    def stored(number, owner):
        return sql(state, "SELECT COUNT(*) FROM customer WHERE number=" + literal(number) +
                   " AND frame=" + literal(owner['frame']) + " AND `user`=" + literal(owner['id']))

    original = customer(1)
    call('add-customer', 'POST', dict(original, user='missing'), reject=True)
    call('add-customer', 'POST', dict(original, user=second['id']), reject=True)
    assert listed()['total'] == 0
    identifier = call('add-customer', 'POST', original)
    generated = call('query-one', id=identifier)['number']
    assert generated != original['number'] and re.fullmatch(r'KH\d{8}-\d{6}', generated)
    original['number'] = generated
    assert stored(original['number'], first) == '1'
    assert listed(frame=first['frame'], user=first['id'])['rows'][0]['id'] == identifier
    assert listed(frame=second['frame'])['total'] == 0
    assert listed(user=second['id'])['total'] == 0
    assert listed(ownershipPending='true')['total'] == 0
    print('PASS create, cross-department rejection and server filtering')

    # Only seed legacy values on this run's newly created fixture.
    clause = ' WHERE id=' + literal(identifier) + ' AND number=' + literal(original['number'])
    sql(state, "UPDATE customer SET balance=123.4567, more='{\"qa\":1}', `user`=" + literal(second['id']) + clause)
    assert listed(ownershipPending='true')['total'] == 1
    detail = call('query-one', id=identifier)
    assert detail['user'] == second['id'] and detail['frame'] == first['frame']
    call('update-customer', 'PUT', dict(original, id=identifier, user=second['id']), reject=True)
    assert call('query-one', id=identifier)['frame'] == first['frame']
    moved = dict(original, id=identifier, user=second['id'], frame=second['frame'], balance=0, more='{}')
    call('update-customer', 'PUT', moved)
    assert stored(original['number'], second) == '1'
    assert sql(state, "SELECT COUNT(*) FROM customer" + clause +
               " AND balance=123.4567 AND JSON_EXTRACT(more, '$.qa')=1 AND account='001' AND bank='QA bank'") == '1'
    assert listed(ownershipPending='true')['total'] == 0
    assert listed(contactPerson='QA contact', contactPhone='003', data='QA note', user=second['id'])['total'] == 1
    assert listed(user=first['id'])['total'] == 0
    print('PASS reassign, preserve receivable and extensions, verify contact and new filters')

    call('import', 'POST', [customer(2), dict(customer(3), frame=second['frame'])], reject=True)
    assert listed()['total'] == 1
    assert call('import', 'POST', [customer(2), customer(3)]) == 2
    assert listed()['total'] == 3
    assert all(stored(customer(i)['number'], first) == '1' for i in [2, 3])
    print('PASS two-row import and invalid-batch rollback in isolated database')

    call('update-customer', 'PUT', dict(moved, number=customer(2)['number']), reject=True)
    assert call('query-one', id=identifier)['number'] == generated
    replacement = prefix + 'EDIT'
    call('update-customer', 'PUT', dict(moved, number=' ' + replacement + ' '))
    assert call('query-one', id=identifier)['number'] == replacement
    assert listed(number=replacement)['rows'][0]['id'] == identifier
    assert sql(state, "SELECT COUNT(*) FROM customer WHERE id=" + literal(identifier) +
               " AND balance=123.4567 AND JSON_EXTRACT(more, '$.qa')=1") == '1'
    print('PASS generated code, duplicate rejection, edit, same customer ID and receivable')

    def unnumbered(i):
        row = customer(i)
        del row['number']
        return row

    def counter():
        return sql(state, "SELECT last_issued FROM psi_customer_number_sequence WHERE sequence_key='customer'")

    before = counter()
    call('import', 'POST', [unnumbered(4), customer(2)], reject=True)
    assert listed()['total'] == 3 and counter() == before
    print('PASS late import failure rolls back new customer and allocated number')

    with ThreadPoolExecutor(max_workers=8) as pool:
        batch = pool.submit(call, 'import', 'POST', [unnumbered(4), unnumbered(5)])
        adds = [pool.submit(call, 'add-customer', 'POST', unnumbered(i)) for i in range(6, 18)]
        assert batch.result() == 2
        ids = {task.result() for task in adds}
    rows = listed()['rows']
    automatic = [row for row in rows if row['name'] not in {customer(i)['name'] for i in (1, 2, 3)}]
    assert len(ids) == 12 and ids <= {row['id'] for row in automatic}
    codes = {row['number'] for row in automatic}
    assert len(codes) == len(automatic) == 14 and min(codes) > generated
    assert all(re.fullmatch(r'KH\d{8}-\d{6}', code) for code in codes)
    assert max(codes).replace('-', '')[2:] == counter()
    print('PASS concurrent 12 creates plus 2-row import, unique increasing sequence in MySQL')


if __name__ == '__main__':
    run()
