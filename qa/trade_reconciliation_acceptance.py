"""Run after trade_flow_acceptance.py against a dedicated QA database only."""
import json
from decimal import Decimal
from acceptance import QA, literal, read_state, sql
from homepage_totals_acceptance import HomepageTotals, verify_state


def main():
    state = read_state()
    verify_state(state)
    fixture = json.loads((QA / 'runtime/trade-flow-fixture.json').read_text(encoding='utf-8'))
    assert state['database'] == fixture['database']
    suite = HomepageTotals(state)

    def check(kind, page=1):
        data = suite.read('homepage', f'/homepage/system/reconciliation?kind={kind}&page={page}')
        assert data['total'] >= len(data['rows']) and len(data['rows']) <= 25
        return data

    def contains(kind, key):
        page = 1
        while True:
            data = check(kind, page)
            if any(str(row['recordId']) == str(key) for row in data['rows']):
                return True
            if page * 25 >= data['total']:
                return False
            page += 1

    for kind in ('stock', 'lines', 'proof', 'cash', 'roles', 'numbers', 'supply'):
        check(kind)
    order = literal(fixture['order'])
    receipt = literal(fixture['receipts'][0])
    stock = 'goods=' + literal(fixture['goods']) + ' AND warehouse=' + literal(fixture['warehouse'])
    room = sql(state, 'SELECT id FROM room WHERE ' + stock + ';')
    assert room and len(room.splitlines()) == 1
    tests = [
        ('execution', fixture['order'], 'bor_info', 'handle', 'pid=' + order, 10, 9),
        ('settlements', fixture['receipts'][0], 'buy', 'nucleus', 'id=' + receipt, 2, 0),
        ('movements', room, 'room', 'nums', stock, 6, 7)
    ]
    for kind, key, table, field, where, original, wrong in tests:
        select = f'SELECT {field} FROM {table} WHERE {where};'
        assert Decimal(sql(state, select)) == original, kind
        assert not contains(kind, key), kind + ' false positive on complete flow'
        try:
            sql(state, f'UPDATE {table} SET {field}={wrong} WHERE {where} AND {field}={original};')
            assert contains(kind, key), kind + ' failed to identify inconsistent source'
        finally:
            sql(state, f'UPDATE {table} SET {field}={original} WHERE {where} AND {field}={wrong};')
        assert Decimal(sql(state, select)) == original and not contains(kind, key), kind
        print('PASS', kind, 'clean, discrepancy located, fixture restored')
    print('PASS ten checks')


if __name__ == '__main__':
    main()
