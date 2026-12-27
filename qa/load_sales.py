"""One-line sales load scenario. Only the caller's isolated QA gateway handles documents.

Use a fresh context per independent measurement and verify the cumulative set of
acknowledged saves and postings for that context after all workers have finished.
"""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
import re
import uuid

from acceptance import literal, sql


def _values(rows):
    return ','.join('(' + ','.join(map(literal, row)) + ')' for row in rows)


def _uid():
    return uuid.uuid4().hex


def _stock(state, ctx):
    rows = sql(state, 'SELECT goods,nums FROM room WHERE warehouse=' + literal(ctx['warehouse']))
    pairs = [row.split('\t') for row in rows.splitlines()]
    assert len(pairs) == len(ctx['goods']), 'Missing or duplicate stock rows'
    return {goods: Decimal(qty) for goods, qty in pairs}


def setup(state, run, actors, call_for):
    if (not re.fullmatch(r'psi_qa_[0-9a-f]{12}', state['database'])
            or (state['gateway_port'], state['store_port'], state['sale_port']) != (18001, 18020, 18022)):
        raise RuntimeError('Sales load requires isolated QA services')
    if not re.fullmatch(r'[0-9a-fA-F]{10}', run) or not actors or len(set(actors)) != len(actors):
        raise ValueError('Expected a fresh run key and distinct QA actors')
    frame = state['frame_id']
    warehouse = _uid()
    goods = [_uid() for _ in range(32)]
    customers = {actor: _uid() for actor in actors}
    account = _uid()
    prefix = 'QLS' + run + _uid()[:4]
    initial = 10000
    inbound_day = (date.today() - timedelta(days=1)).isoformat()
    ctx = dict(prefix=prefix, warehouse=warehouse, frame=frame, goods=goods,
               customers=customers, account=account, initial=initial, day=date.today().isoformat())
    # Only master records are fixtures. Establish physical stock via a real posted inbound.
    statements = [
        'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES ' +
        _values((g, 'Load ' + g[:12], 'qa', 'QG' + g[:18], '0', 'unit', 2, 100, 0, 0, '{}') for g in goods),
        'INSERT INTO warehouse(id,name,number,frame) VALUES ' +
        _values([(warehouse, 'Load ' + warehouse[:12], 'QW' + warehouse[:18], frame)]),
        'INSERT INTO customer(id,name,py,number,frame,`user`,category,grade) VALUES ' +
        _values((c, 'Load ' + c[:12], 'qa', 'QC' + c[:18], frame, a, '0', '0') for a, c in customers.items()),
        'INSERT INTO account(id,name,number,frame,time,initial,balance) VALUES ' +
        _values([(account, 'Load ' + account[:12], 'QA' + account[:18], frame, inbound_day, 100, 100)])
    ]
    sql(state, 'START TRANSACTION;\n' + ';\n'.join(statements) + ';\nCOMMIT;')
    call = call_for(actors[0])
    lines = [dict(goods=g, attr='', unit='unit', warehouse=warehouse, price=2,
                  nums=initial, total=2 * initial, data='') for g in goods]
    body = dict(supplier='', frame=frame, time=inbound_day + ' 10:00:00',
                number='QLI' + _uid()[:24], type=0, total=2 * initial * len(goods), cost=0,
                examine=0, cse=3, check=0, user=actors[0], data='QA sales load stock',
                file=[], more={}, costDTOList=[], otherInListDetailInfoDTOList=lines)
    identifier = call('POST', '/j2-store/otherin/add', body)
    assert isinstance(identifier, str) and re.fullmatch('[0-9a-f]{32}', identifier)
    path = '/j2-store/transfer/report-documents/entry/' + identifier
    version = call('GET', path)['version']
    call('POST', path + '/audit', dict(target=1, version=version))
    assert _stock(state, ctx) == dict.fromkeys(goods, initial), 'Inbound inventory mismatch'
    return ctx


def read(ctx, actor, call):
    page = call('GET', '/sale/form/getSaleList?pageIndex=1&pageSize=20')
    assert isinstance(page['rows'], list) and len(page['rows']) <= 20
    assert int(page['total']) >= len(page['rows'])
    return len(page['rows'])


def save(ctx, actor, seq, call):
    # Vary stock keys while keeping the same shared cash account for all operators.
    product = ctx['goods'][(seq + int(actor[:8], 16)) % len(ctx['goods'])]
    line = dict(goods=product, warehouse=ctx['warehouse'], unit='unit', price=100,
                nums=1, tax=.13, discount=1, attr='', serial='[]', retreat=0)
    body = dict(frame=ctx['frame'], customer=ctx['customers'][actor], time=ctx['day'],
                number=ctx['prefix'] + _uid()[:15], total=100, actual=113, money=50, cost=0,
                account=ctx['account'], people='', logistics='', file='', data='QA load sale',
                more='{}', user=actor, examine=False, check=False, nucleus=0, cse=3,
                invoice=3, items=[line])
    identifier = call('POST', '/sale/form/addSale', body)['id']
    assert re.fullmatch('[0-9a-f]{32}', identifier), 'Missing sales document ID'
    return identifier


def post(ctx, actor, identifier, call):
    for action in ('check', 'examine'):
        doc = call('GET', '/sale/form/document/' + identifier)
        assert doc['header']['id'] == identifier and len(doc['items']) == 1
        body = dict(ids=[identifier], versions={identifier: doc['version']})
        changed = call('POST', '/sale/form/' + action + '?' + action + '=true', body)
        assert changed == 1, 'Expected one sales document to change state'
    return identifier


def verify(state, ctx, saved, posted):
    # Each joined table should contribute exactly one row for a posted sale.
    # Include all drafts too: rejected attempts must never post a partial ledger.
    assert set(posted) <= saved.keys()
    query = """SELECT s.id,s.`user`,s.number,s.customer,i.goods,s.examine,s.`check`,
        (s.total=100 AND s.actual=113 AND s.money=50 AND i.nums=1 AND
         i.price=100 AND i.tax=0.13 AND i.total=100 AND i.tpt=113 AND i.warehouse={wh}
         AND s.account={account} AND s.frame={frame}),
        IF(s.examine=1,
           s.`check`=1 AND s.nucleus=1 AND p.sale_id IS NOT NULL AND
           r.nums=1 AND r.direction=0 AND r.info=i.id AND m.pid=r.id AND
           m.info=i.id AND m.goods=i.goods AND m.warehouse=i.warehouse AND
           m.nums=1 AND m.direction=0 AND m.bct=2 AND
           a.pid=s.account AND a.money=50 AND a.direction=1 AND b.source=s.id AND b.money=50,
           s.nucleus=0 AND p.sale_id IS NULL AND r.id IS NULL AND m.id IS NULL
           AND a.id IS NULL AND b.id IS NULL)
        FROM sell s LEFT JOIN sell_info i ON i.pid=s.id
        LEFT JOIN psi_sale_posting p ON p.sale_id=s.id
        LEFT JOIN room_info r ON r.`class`=s.id AND r.type='sell'
        LEFT JOIN summary m ON m.`class`=s.id AND m.type='sell'
        LEFT JOIN account_info a ON a.`class`=s.id AND a.type='sell'
        LEFT JOIN sell_bill b ON b.pid=s.id AND b.type='sell'
        WHERE s.number LIKE {prefix} OR s.account={account}""".format(
            wh=literal(ctx['warehouse']), account=literal(ctx['account']), frame=literal(ctx['frame']),
            prefix=literal(ctx['prefix'] + '%'))
    seen, numbers, sold, due = set(), set(), Counter(), Counter()
    checked = 0
    for row in sql(state, query).splitlines():
        doc, owner, number, customer, goods, audit, check, line_ok, books_ok = row.split('\t')
        assert doc not in seen and number not in numbers, 'Duplicate document, line or ledger'
        assert number.startswith(ctx['prefix']), 'Sales number changed after creation'
        assert saved.get(doc) == owner and ctx['customers'][owner] == customer, 'Unexpected sale or owner'
        assert goods in ctx['goods'] and line_ok == '1' and books_ok == '1', 'Sales ledger mismatch'
        assert int(audit) == int(doc in posted), 'Audit acknowledgment mismatch'
        seen.add(doc)
        numbers.add(number)
        checked += int(check)
        if doc in posted:
            sold[goods] += 1
            due[customer] += 63
    assert seen == saved.keys(), 'Acknowledged sale missing from database'
    assert _stock(state, ctx) == {g: ctx['initial'] - sold[g] for g in ctx['goods']}, 'Oversold or lost stock'
    customers = set(ctx['customers'].values())
    query = 'SELECT id,COALESCE(balance,0) FROM customer WHERE id IN (' + ','.join(map(literal, customers)) + ')'
    amounts = dict(row.split('\t') for row in sql(state, query).splitlines())
    assert set(amounts) == customers and all(Decimal(amounts[c]) == due[c] for c in customers), 'Receivables mismatch'
    cash = sql(state, 'SELECT balance FROM account WHERE id=' + literal(ctx['account']))
    assert Decimal(cash) == 100 + 50 * len(posted), 'Account balance mismatch'
    return dict(saved=len(seen), checked=checked, posted=len(posted), stock_out=sum(sold.values()),
                received=50 * len(posted), receivable=sum(due.values()))
