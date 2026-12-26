"""Check statements against real posting, payment and reversal in the QA database."""
import io
import json
import re
import uuid
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request

import openpyxl

from acceptance import read_state, sql, literal
from payment_settlement_posting_acceptance import PaymentPostingSuite
from trade_summary_acceptance import query


def remaining(suite, fixture, party, expected):
    path = party + '-statement'
    partner = fixture[party]
    name = sql(suite.state, 'SELECT name FROM ' + party + ' WHERE id=' + literal(partner))
    params = dict(pageIndex=1, pageSize=10, name=partner, hideOrShowDetail='true')
    data = query(suite, path, params)
    rows = data['rows']
    assert len(rows) == data['total'] == (3 if party == 'supplier' else 2), (path, data['total'])
    assert all(row['details'] and row['details'][0]['goods'] != fixture['goods'] for row in rows)
    balance = sum(Decimal(str(row['actual2'])) for row in rows)
    assert balance == expected, (party, balance, expected)
    if sql(suite.state, 'SELECT COUNT(*) FROM ' + party + ' WHERE name=' + literal(name)) == '1':
        by_name = query(suite, path, dict(params, name=name))
        assert [r['number'] for r in rows] == [r['number'] for r in by_name['rows']]
    else:
        ambiguous = suite.request('GET', '/j5-reportmanagement/' + path + '?' +
                                  urlencode(dict(params, name=name)), service='report')
        assert ambiguous['code'] != 10000 and '同名' in ambiguous['message']
    first = query(suite, path, dict(params, pageSize=1, pageIndex=2))
    assert first['total'] == len(rows) and first['rows'] == rows[1:2]
    assert not query(suite, path, dict(params, endTime='2000-01-01'))['rows']
    exported = query(suite, path, params, True)
    assert len(exported) == len(rows) + 1
    assert '未核销余额' in exported[0]
    if party == 'supplier':
        p = dict(pageIndex=1, pageSize=1, supplier=partner)
        report = query(suite, 'procurement-payment-form', p)
        assert report['total'] == 3 and len(report['rows']) == 1
        sheet = query(suite, 'procurement-payment-form', p, True)
        assert len(sheet) == 4 and '应付款余额' in sheet[0]
        assert sum(Decimal(str(row[sheet[0].index('应付款余额')])) for row in sheet[1:]) == expected
    print(party, 'verified', len(rows), 'documents, outstanding', balance)


def inventory(suite, fixture):
    assert suite.state['stockreport_port'] == 18031
    for endpoint in ('summary', 'detail'):
        for date, opening in [(None, 0), ('2026-11-16', 10)]:
            params = dict(pageIndex=1, pageSize=25, warehouse=fixture['warehouse'])
            if date:
                params['startTime'] = date
            url = 'http://127.0.0.1:18031/report/' + endpoint + '/list?' + urlencode(params)
            headers = {'Authorization': 'Bearer ' + suite.token}
            with suite.opener.open(Request(url, headers=headers), timeout=30) as response:
                data = json.load(response)
            assert data['code'] == 10000
            row = data['data']['rows'][0]
            if endpoint == 'summary':
                assert row['roomNums'] == opening and row['sumNums'] == 6
            else:
                assert row['balUns'] == opening
    for report in ['balance', 'detail', 'summary']:
        for key in [fixture['warehouse'], 'missing-qa-warehouse']:
            params = {'warehouseId' if report == 'balance' else 'warehouse': key,
                      'pageIndex': 1, 'pageSize': 10}
            url = 'http://127.0.0.1:18031/report/' + report + '/export?' + urlencode(params)
            with suite.opener.open(Request(url, headers={'Authorization': 'Bearer ' + suite.token}), timeout=40) as r:
                workbook = openpyxl.load_workbook(io.BytesIO(r.read()), read_only=True)
            assert workbook.sheetnames, report
            rows = list(workbook.active.values)
            workbook.close()
            assert rows, report
            if report == 'summary' and key == fixture['warehouse']:
                assert len(rows) == 3
                assert float(rows[1][6]) == 0 and float(rows[1][-2]) == 6, rows[1]
            if report == 'detail' and key == fixture['warehouse']:
                assert len(rows) >= 7
                assert all(row[1] for row in rows[2:]), 'missing document organization'
                numbers = {str(value) for row in rows for value in row}
                for table, entry in [('buy', 'receipts'), ('bre', 'purchase_return'), ('sell', 'sale'), ('sre', 'sales_return')]:
                    sources = fixture[entry] if table == 'buy' else [fixture[entry]]
                    for source in sources:
                        assert sql(suite.state, 'SELECT number FROM ' + table + ' WHERE id=' + literal(source)) in numbers, table
            print(report, 'known' if key == fixture['warehouse'] else 'empty', len(rows))


def missing_warehouse(suite):
    state = suite.state
    assert state['stockreport_port'] == 18031
    tag = 'qt' + uuid.uuid4().hex[:16]
    try:
        sql(state, f"INSERT INTO goods(id,name,number,py,category,buy,sell,stock,type,unit,more) "
                   f"SELECT '{tag}','{tag}','{tag}','qa',category,10,10,0,0,'kg',more FROM goods LIMIT 1; "
                   f"INSERT INTO room(id,warehouse,goods,nums) VALUES ('{tag}','','{tag}',2); "
                   f"INSERT INTO room_info(id,pid,time,direction,nums,price,type,class,info) "
                   f"VALUES ('{tag}','{tag}','2024-10-01',1,2,5,'buy','{tag}','{tag}')")
        url = 'http://127.0.0.1:18031/report/balance/export?productName=' + tag + '&pageIndex=1&pageSize=10'
        request = Request(url, headers={'Authorization': 'Bearer ' + suite.token})
        with suite.opener.open(request, timeout=25) as response:
            workbook = openpyxl.load_workbook(io.BytesIO(response.read()), read_only=True)
        rows = list(workbook.active.values)
        workbook.close()
        assert len(rows) == 2 and any('未记录仓库' in str(cell) for cell in rows[0])
        assert float(rows[1][-3]) == 2
        print('missing warehouse: preserved 2 units, marked unknown')
    finally:
        sql(state, f"DELETE FROM room_info WHERE id='{tag}'; DELETE FROM room WHERE id='{tag}'; "
                   f"DELETE FROM goods WHERE id='{tag}'")


def run():
    state = read_state()
    assert re.fullmatch('psi_qa_[a-f0-9]{12}', state['database'])
    suite = PaymentPostingSuite(state)
    fixture = suite.prepare_chain()
    remaining(suite, fixture, 'customer', 151)
    remaining(suite, fixture, 'supplier', 954)
    partial = suite.create_payment(dict(
        supplier=fixture['supplier'], time='2026-11-16', number='QAPART' + uuid.uuid4().hex[:23],
        people='', file='[]', data='QA statement',
        infoList=[dict(account=fixture['account'], money=500, settle='', data1='QA partial')]))
    assert suite.post_payment(suite.command(partial))['data'] == 1
    remaining(suite, fixture, 'supplier', 454)
    undo = dict(id=partial, status=0, version=suite.document(partial)['version'])
    assert suite.post_payment(undo)['data'] == 1
    command = suite.command(fixture['payment'])
    assert suite.post_payment(command)['data'] == 1
    remaining(suite, fixture, 'supplier', 0)
    undo = dict(id=fixture['payment'], status=0, version=suite.document(fixture['payment'])['version'])
    assert suite.post_payment(undo)['data'] == 1
    remaining(suite, fixture, 'supplier', 954)
    for party, key in [('payable', 'supplier'), ('receivable', 'customer')]:
        empty = query(suite, 'detailed-account-' + party + '-statement',
                      {key: 'missing-qa-partner', 'pageIndex': 1, 'pageSize': 10}, True)
        assert empty and any(empty[0]), party
        print(party, 'empty sheet with headers')
    inventory(suite, fixture)
    missing_warehouse(suite)


if __name__ == '__main__':
    run()
