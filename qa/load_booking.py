"""Isolated sales orders with two lines. Approval does not ship or collect money."""
from datetime import date, timedelta
from decimal import Decimal
import re
from uuid import uuid4

from acceptance import literal, sql


BASE = '/sale/order/'


def setup(state, run, actors, call_for):
    if not (re.fullmatch(r'psi_qa_[0-9a-f]{12}', state['database'])
            and state['gateway_port'] == 18001 and state['sale_port'] == 18022
            and re.fullmatch(r'[0-9a-f]{10}', run) and actors):
        raise ValueError('Dedicated QA sales order environment required')
    frame = state['frame_id']
    first, second = uuid4().hex, uuid4().hex
    customers = {actor: uuid4().hex for actor in actors}

    def values(*fields):
        return '(' + ','.join(map(literal, fields)) + ')'

    # All documents are created over HTTP. Only their new master records are fixtures.
    sql(state, 'START TRANSACTION;'
        'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES'
        + values(first, 'QA order A ' + run, 'qa', 'QBA' + run, '0', 'unit', 70, 100, 0, 0, '{}') + ','
        + values(second, 'QA order B ' + run, 'qa', 'QBB' + run, '0', 'unit', 50, 75, 0, 0, '{}') + ';'
        'INSERT INTO customer(id,name,py,number,frame,`user`,category,grade,balance) VALUES'
        + ','.join(values(c, 'QA buyer ' + c[:14], 'qa', 'QBC' + c[:16], frame, actor, '0', '0', 0)
                   for actor, c in customers.items()) + ';COMMIT;')
    today = date.today()
    return dict(prefix='QLB' + run, frame=frame, goods=(first, second), customers=customers,
                time=today.isoformat() + 'T00:00:00',
                arrival=(today + timedelta(days=2)).isoformat() + 'T00:00:00',
                users={a: i for i, a in enumerate(actors)}, versions={})


def save(ctx, actor, seq, call):
    # Actual shipping locations are chosen when the sales shipment is created.
    items = [dict(goods=goods, attr='', unit='unit', warehouse='', price=price, nums=qty,
                  tax=13, discount=0, data='')
             for goods, price, qty in zip(ctx['goods'], (100, 75), (2, 1))]
    number = ctx['prefix'] + '%04x%010x' % (ctx['users'][actor], seq)
    data = call('POST', BASE + 'draft?withVersion=true',
                dict(frame=ctx['frame'], customer=ctx['customers'][actor], time=ctx['time'],
                     arrival=ctx['arrival'], number=number, examine=0, state=0, people='',
                     logistics='', file='', data='QA sales order load', items=items))
    assert re.fullmatch('[0-9a-f]{32}', data['id'])
    assert re.fullmatch('[0-9a-f]{32}', data['version'])
    ctx['versions'][data['id']] = data['version']
    return data['id']


def post(ctx, actor, identifier, call):
    result = call('POST', BASE + 'saleOrdersVerify',
                  dict(ids=[identifier], num=1, versions={identifier: ctx['versions'][identifier]}))
    assert result is True, 'Order approval was not acknowledged'


def read(ctx, actor, call):
    data = call('POST', BASE + 'saleOrdersList', dict(pageIndex=1, pageSize=20))
    assert isinstance(data['rows'], list) and len(data['rows']) <= 20
    assert int(data['total']) >= len(data['rows'])


def verify(state, ctx, saved, posted):
    customers = ','.join(map(literal, ctx['customers'].values()))
    scope = f"(o.number LIKE {literal(ctx['prefix'] + '%')} OR o.customer IN ({customers}))"
    headers = sql(state, f"""
        SELECT o.id,o.number,o.`user`,o.customer,o.frame,o.total,o.actual,o.examine,o.state
        FROM sor o WHERE {scope}
    """)
    actual, numbers, approved = {}, set(), set()
    for row in headers.splitlines():
        key, number, owner, customer, frame, net, gross, audit, execution = row.split('\t')
        assert owner in ctx['customers'] and ctx['customers'][owner] == customer and frame == ctx['frame']
        assert number.startswith(ctx['prefix']) and number not in numbers and key not in actual
        assert Decimal(net) == 275 and Decimal(gross) == Decimal('310.75')
        assert audit in ('0', '1') and execution == '0', 'Sales order was shipped on approval'
        actual[key] = owner
        numbers.add(number)
        if audit == '1':
            approved.add(key)
    assert actual == saved, 'Sales order acknowledgments differ from persisted orders'
    assert approved == posted, 'Sales order approvals differ from persisted approvals'

    first, second = map(literal, ctx['goods'])
    rows = sql(state, f"""
        SELECT o.id,MIN(i.id),COUNT(*),SUM(i.handle=0 AND i.unit='unit' AND i.warehouse=''),
               SUM(i.goods={first} AND i.nums=2 AND i.price=100 AND i.tpt=226),
               SUM(i.goods={second} AND i.nums=1 AND i.price=75 AND i.tpt=84.75)
        FROM sor o JOIN sor_info i ON i.pid=o.id WHERE {scope} GROUP BY o.id
    """).splitlines()
    assert len(rows) == len(saved), 'Order missing all sale lines'
    for row in rows:
        key, version, *counts = row.split('\t')
        assert version == ctx['versions'][key] and counts == ['2', '2', '1', '1'], 'Sales order line mismatch'

    # An order is only a commitment. No shipment, stock movement, receipt, or receivable yet.
    effects = sql(state, f"""
        SELECT (SELECT COUNT(*) FROM sell WHERE customer IN ({customers})),
               (SELECT COUNT(*) FROM room WHERE goods IN ({first},{second})),
               (SELECT COUNT(*) FROM summary WHERE goods IN ({first},{second})),
               (SELECT COUNT(*) FROM customer WHERE id IN ({customers}) AND balance=0),
               (SELECT COUNT(*) FROM account_info a JOIN sor o ON a.`class`=o.id WHERE {scope})
    """)
    assert list(map(int, effects.split())) == [0, 0, 0, len(ctx['customers']), 0], 'Order moved stock or money'
    return dict(orders=len(actual), lines=2 * len(actual), approved=len(approved),
                pending=len(actual) - len(approved))
