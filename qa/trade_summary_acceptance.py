"""Exercise authenticated report queries and actual spreadsheets on an isolated fixture."""
import io
import re
import uuid
from urllib.parse import urlencode
from urllib.request import Request

import openpyxl

from acceptance import Suite, read_state, sql


def query(suite, path, params, export=False):
    uri = '/j5-reportmanagement/' + path + ('/export' if export else '') + '?' + urlencode(params)
    if export:
        assert suite.state['report_port'] == 18029
        request = Request('http://127.0.0.1:18029' + uri,
                          headers={'Authorization': 'Bearer ' + suite.token})
        with suite.opener.open(request, timeout=35) as response:
            book = openpyxl.load_workbook(io.BytesIO(response.read()), read_only=True, data_only=True)
        assert book.sheetnames
        rows = list(book.active.values)
        book.close()
        return rows
    result = suite.request('GET', uri, service='report')
    assert result['code'] == 10000, result.get('message')
    return result['data']


def check_ranking(suite, sale, tag):
    path = 'sales-ranking-table' if sale else 'purchase-ranking-form'
    begin, end, key, qty, amount, discount = (
        ('begintime', 'endtime', 'productNumber', 'quantity', 'totalAmountWithTax', 'discountAmount')
        if sale else ('beginTime', 'endTime', 'goodsNumber', 'nums', 'tpt', 'dsc'))
    params = {begin: '2024-05-10', end: '2024-05-10', key: tag, 'pageSize': 10, 'pageIndex': 1}
    first = query(suite, path, params)
    second = query(suite, path, dict(params, pageIndex=2))
    assert first['total'] == second['total'] == 12
    assert len(first['rows']) == 10 and len(second['rows']) == 2
    rows = first['rows'] + second['rows']
    assert {r[key] for r in rows} == {f'{tag}g{n:02}' for n in range(12)}
    assert all((r[qty], r[amount], r[discount]) == (2.5, 25, 0) for r in rows)
    full = dict(params, pageSize=100)
    assert query(suite, path, full)['rows'] == rows
    exported = query(suite, path, full, True)
    assert [r[2] for r in exported[1:]] == [r[key] for r in rows]
    assert all((float(row[5]), float(row[6]), float(row[8])) == (2.5, 0, 25) for row in exported[1:])
    assert query(suite, path, dict(full, **{begin: '2024-05-11', end: '2024-05-11'}))['total'] == 0
    print(path, 'passed: tied pages, last second, approval, decimal quantity and Excel discount amounts')


def check(suite, sale, tag):
    doc, ret, party = ('sell', 'sre', 'customer') if sale else ('buy', 'bre', 'supplier')
    path = 'sales-summary' if sale else 'purchase-order-summary-form'
    group, wh, start, end = ('groupBy', 'warehouseId', 'startDate', 'endDate') if sale else (
        'summaryType', 'warehouse', 'startTime', 'endTime')
    params = {group: party, wh: tag, start: '2024-05-10', end: '2024-05-11', 'pageSize': 2, 'pageIndex': 1}
    state = suite.state
    grade = 'grade,' if sale else ''
    fixture = [
        f"INSERT INTO warehouse(id,name,number,frame) SELECT '{tag}','{tag} depot','{tag}',id FROM frame LIMIT 1",
        f"INSERT INTO {party}(id,name,number,py,category,{grade}frame,user) "
        f"SELECT '{tag}','{tag} partner','{tag}','qa',category,{grade}frame,user FROM {party} LIMIT 1"
    ]
    for idx in range(12):
        goods = tag + f'g{idx:02}'
        fixture.append(f"INSERT INTO goods(id,name,number,py,category,buy,sell,stock,type,unit,more) "
                       f"SELECT '{goods}','{goods}','{goods}','qa',category,10,10,0,0,'kg',more FROM goods LIMIT 1")
    for n, (table, day, qty, approved) in enumerate([
        (doc, 10, 2.5, 1), (ret, 11, 0.5, 1), (ret, 11, 0.25, 1),
        (doc, 11, 99, 0), (doc, 12, 99, 1)
    ]):
        key = tag + table + str(n)
        fixture.append(f"INSERT INTO {table} (id,{party},time,number,total,actual,money,examine,nucleus,cse,invoice,`check`,user) "
                       f"VALUES ('{key}','{tag}','2024-05-{day} 23:59:59','{key}',{qty*10},{qty*10},0,{approved},0,0,0,0,(SELECT user FROM {party} WHERE id='{tag}'))")
        for idx in range(12 if not n else 1):
            fixture.append(f"INSERT INTO {table}_info (id,pid,goods,warehouse,nums,unit,price,total,tpt,discount,dsc) "
                           f"VALUES ('{key}x{idx}','{key}','{tag}g{idx:02}','{tag}',{qty},'kg',10,{qty*10},{qty*10},1,0)")
    if not sale:
        # 采购排行跟踪已审核订单。入库单仍然是采购汇总的来源。
        fixture.extend([
            f"INSERT INTO bor(id,supplier,time,number,total,actual,examine,state,user) "
            f"SELECT id,supplier,time,number,total,actual,examine,0,user FROM buy WHERE supplier='{tag}'",
            f"INSERT INTO bor_info(id,pid,goods,warehouse,nums,unit,price,total,tpt,discount,dsc) "
            f"SELECT id,pid,goods,warehouse,nums,unit,price,total,tpt,discount,dsc FROM buy_info WHERE warehouse='{tag}'"
        ])
    try:
        sql(state, ';'.join(fixture))
        check_ranking(suite, sale, tag)
        statement = dict(name=tag + ' partner', pageIndex=1, pageSize=10,
                         beginTime='2024-05-10', endTime='2024-05-11')
        by_name = query(suite, party + '-statement', statement)
        assert by_name['total'] == 3
        assert query(suite, party + '-statement', dict(statement, name=tag)) == by_name
        data = query(suite, path, params)
        assert data['total'] == 12 and len(data['rows']) == 2, (path, data['total'])
        row = data['rows'][0]
        assert row['summary'] == ({'totalQuantity': 1.75, 'totalAmount': 17.5} if sale
                                  else {'nums': 1.75, 'money': 17.5}), row
        only_returns = query(suite, path, dict(params, **{start: '2024-05-11'}))
        assert only_returns['total'] == 1
        assert only_returns['rows'][0]['summary']['totalAmount' if sale else 'money'] == -7.5
        assert query(suite, path, dict(params, **{wh: tag + 'missing'}))['total'] == 0
        for dimension in ('user', 'people', 'product' if sale else 'goods'):
            assert query(suite, path, dict(params, **{group: dimension}))['total'] == 12
        sheet = query(suite, path, params, True)
        header_count = 1 if sale else 2
        assert len(sheet) == 12 + header_count, (path, len(sheet))
        assert [float(v) for v in sheet[header_count][-8:]] == [10, 2.5, 25, 10, 0.75, 7.5, 1.75, 17.5], sheet[header_count]
        print(path, 'passed: approval, multiple returns, last second, groups, decimals, 12-row export')
    finally:
        for table in ((ret, doc) if sale else (ret, doc, 'bor')):
            sql(state, f"DELETE FROM {table}_info WHERE warehouse='{tag}'; DELETE FROM {table} WHERE {party}='{tag}'")
        sql(state, f"DELETE FROM {party} WHERE id='{tag}'; DELETE FROM goods WHERE id LIKE '{tag}g%'; "
                   f"DELETE FROM warehouse WHERE id='{tag}'")


if __name__ == '__main__':
    state = read_state()
    assert re.fullmatch('psi_qa_[a-f0-9]{12}', state['database'])
    suite = Suite(state)
    for sale in (True, False):
        check(suite, sale, 'qt' + uuid.uuid4().hex[:16])
