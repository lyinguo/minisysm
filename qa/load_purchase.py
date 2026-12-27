"""One real procurement order with two items per save, submitted for approval.

Only the fixture and final reconciliation use SQL. The driver supplies a
user-bound QA gateway call which returns JsonVO.data or raises on failure.
"""
from datetime import date, timedelta
from decimal import Decimal
import re
from uuid import uuid4

from acceptance import literal, sql


BASE = '/j3-purchase/purchase-order/'


def setup(state, run, actors, call_for):
    if not (re.fullmatch(r'psi_qa_[0-9a-f]{12}', state['database'])
            and state['gateway_port'] == 18001 and state['purchase_port'] == 18023
            and re.fullmatch(r'[0-9a-f]{10}', run) and actors):
        raise ValueError('Dedicated QA purchase environment required')

    supplier, warehouse, first, second = (uuid4().hex for _ in range(4))
    frame = state['frame_id']
    prefix = 'QAP' + run

    def values(*fields):
        return '(' + ','.join(map(literal, fields)) + ')'

    sql(state, 'START TRANSACTION;'
        'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES'
        + values(first, 'QA product A ' + run, 'qa', 'QPA' + run, '0', 'unit', 100, 120, 0, 0, '{}') + ','
        + values(second, 'QA product B ' + run, 'qa', 'QPB' + run, '0', 'unit', 75, 90, 0, 0, '{}') + ';'
        'INSERT INTO warehouse(id,name,number,frame) VALUES'
        + values(warehouse, 'QA warehouse ' + run, 'QPW' + run, frame) + ';'
        'INSERT INTO supplier(id,name,py,number,frame,`user`,category,rate,balance,more) VALUES'
        + values(supplier, 'QA supplier ' + run, 'qa', 'QPS' + run, frame, actors[0], '0', 0, 0, '{}')
        + ';COMMIT;')
    call_for(actors[0])('POST', BASE + 'supply/link-batch',
                        dict(supplier=supplier, goods=[first, second], disabled=[]))
    today = date.today()
    return dict(prefix=prefix, supplier=supplier, warehouse=warehouse, goods=(first, second),
                time=today.isoformat(), arrival=(today + timedelta(days=2)).isoformat(),
                users={actor: i for i, actor in enumerate(actors)}, versions={})


def save(ctx, actor, seq, call):
    number = ctx['prefix'] + '%04x%010x' % (ctx['users'][actor], seq)
    rows = [dict(supplier=ctx['supplier'], goods=goods, warehouse=ctx['warehouse'],
                 unit='unit', attr='', price=price, nums=qty, tax=13, discount=0, data='')
            for goods, price, qty in zip(ctx['goods'], (100, 75), (2, 1))]
    result = call('POST', BASE + 'split', dict(number=number, time=ctx['time'],
                  arrival=ctx['arrival'], submit=True, rows=rows))
    order, = result
    assert order['number'] == number and order['supplier'] == ctx['supplier']
    assert order['submitted'] and order['lineCount'] == 2 and order['id']
    assert re.fullmatch(r'[0-9a-f]{64}', order['version'])
    ctx['versions'][order['id']] = order['version']
    return order['id']


def post(ctx, actor, identifier, call):
    version = ctx['versions'].pop(identifier)
    result = call('PUT', BASE + 'audit', dict(ids=[identifier], type=1, versions={identifier: version}))
    assert result == [identifier]


def read(ctx, actor, call):
    data = call('GET', BASE + 'list?pageIndex=1&pageSize=20')
    assert isinstance(data['rows'], list) and len(data['rows']) <= 20
    assert int(data['total']) >= len(data['rows'])


def verify(state, ctx, saved, posted):
    """Include rejected attempts in the SQL scope to detect unacknowledged commits."""
    prefix = literal(ctx['prefix'] + '%')
    supplier = literal(ctx['supplier'])
    first, second = map(literal, ctx['goods'])
    warehouse = literal(ctx['warehouse'])
    scope = f'(b.number LIKE {prefix} OR b.supplier={supplier})'
    headers = sql(state, f"""
        SELECT b.id,b.number,b.`user`,CAST(b.examine AS SIGNED),CAST(b.state AS SIGNED),
               b.total,b.actual,b.supplier,b.frame,COALESCE(p.submitted_by,'-')
        FROM bor b LEFT JOIN psi_purchase_submission p ON p.order_id=b.id WHERE {scope}
    """)
    actual, approved, numbers = {}, set(), set()
    for line in headers.splitlines():
        key, number, owner, audit, execution, total, gross, party, frame, pending = line.split('\t')
        assert owner in ctx['users'] and frame == state['frame_id'] and party == ctx['supplier']
        assert number.startswith(ctx['prefix']) and number not in numbers
        assert audit in ('0', '1') and execution == '0'
        assert Decimal(total) == 275 and Decimal(gross) == Decimal('310.75')
        assert pending == (owner if audit == '0' else '-')
        actual[key] = owner
        numbers.add(number)
        if audit == '1':
            approved.add(key)
    assert actual == saved and len(numbers) == len(saved), 'Purchase create acknowledgments differ from storage'
    assert approved == posted, 'Purchase approval acknowledgments differ from storage'

    correct = sql(state, f"""
        SELECT COUNT(*) FROM (
          SELECT b.id FROM bor b JOIN bor_info i ON i.pid=b.id WHERE {scope}
          GROUP BY b.id
          HAVING COUNT(*)=2 AND SUM(i.warehouse={warehouse} AND i.handle=0 AND i.unit='unit')=2
            AND SUM(i.goods={first} AND i.nums=2 AND i.price=100 AND i.tpt=226)=1
            AND SUM(i.goods={second} AND i.nums=1 AND i.price=75 AND i.tpt=84.75)=1
        ) checked_lines
    """)
    assert int(correct) == len(saved), 'Missing, duplicated or altered purchase lines'
    histories = sql(state, f"""
        SELECT COUNT(*) FROM (
          SELECT b.id FROM bor b JOIN record r ON r.type='bor' AND r.source=b.id WHERE {scope}
          GROUP BY b.id, b.examine
          HAVING COUNT(*)=2+CAST(b.examine AS SIGNED) AND SUM(r.`user`=b.`user`)=COUNT(*)
        ) checked_histories
    """)
    assert int(histories) == len(saved), 'Purchase history does not match submission/approval'
    assert sql(state, f'SELECT COUNT(*) FROM room WHERE goods IN ({first},{second})') == '0'
    assert sql(state, f'SELECT COUNT(*) FROM buy WHERE supplier={supplier}') == '0'
    assert Decimal(sql(state, f'SELECT balance FROM supplier WHERE id={supplier}')) == 0
    return dict(orders=len(actual), lines=2 * len(actual), approved=len(approved),
                pending=len(actual) - len(approved))
