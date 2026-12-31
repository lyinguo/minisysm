"""Exercise warehouse resolution, selected stock and XLSX against the isolated store."""
import io
import uuid
import warnings
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request

from openpyxl import load_workbook

from acceptance import read_state, sql, literal
from warehouse_acceptance import WarehouseSuite


def main():
    state = read_state()
    suite = WarehouseSuite(state)
    prefix = 'IQ' + uuid.uuid4().hex[:12]
    missing = 'W' + uuid.uuid4().hex[:20]
    sql(state, 'UPDATE goods SET name=' + literal(prefix + 'A') + ' WHERE id=' + literal(suite.goods))
    for suffix in 'BCD':
        key = prefix + suffix
        values = [key, key, 'qa', key, '0', 'unit', 2, 3, 0, 0, '{}']
        sql(state, 'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES(' +
            ','.join(map(literal, values)) + ')')

    def query(**params):
        args = dict(goodsName=prefix, pageIndex=1, pageSize=20)
        args.update(params)
        return suite.store('GET', '/inventory/query/list/select?' + urlencode(args))

    def download(endpoint, args):
        request = Request('http://127.0.0.1:18020/inventory/' + endpoint + '?' + urlencode(args),
                          headers={'Authorization': 'Bearer ' + suite.token})
        with suite.opener.open(request, timeout=30) as response:
            content = response.read()
        with warnings.catch_warnings():
            warnings.filterwarnings('error', message='Workbook contains no (default style|stylesheet)')
            book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            assert 'Normal' in book.named_styles, 'Missing XLSX Normal style: ' + endpoint
            return list(book.active.values)
        finally:
            book.close()

    def export(**params):
        rows = download('export', dict(goodsName=prefix, **params))
        return [(row[2], Decimal(str(row[3]))) for row in rows if str(row[0]).startswith(prefix)]

    document, draft = suite.create_inbound(4)
    assert not query(warehouseId=suite.warehouse)['rows']
    suite.audit(document, 1)
    assert suite.inventory() == 4
    assert query(warehouseId=suite.warehouse)['rows'][0]['totalStock'] == 4

    # Keep referential integrity enforced and simulate a warehouse whose name is unavailable.
    sql(state, 'INSERT INTO warehouse(id,name,number,frame) VALUES(' +
        ','.join(map(literal, [missing, ' ', 'QA' + missing, state['frame_id']])) + ')')
    for goods, warehouse, qty in [(suite.goods, missing, 6), ((prefix + 'B').lower(), missing, 3),
                                  (prefix + 'C', suite.warehouse, 0)]:
        values = [uuid.uuid4().hex, warehouse, goods, '', qty]
        sql(state, 'INSERT INTO room(id,warehouse,goods,attr,nums) VALUES(' + ','.join(map(literal, values)) + ')')
    snapshot = 'SELECT * FROM room WHERE warehouse IN (' + literal(suite.warehouse) + ',' + literal(missing) + ') ORDER BY id'
    before = sql(state, snapshot)
    result = query()
    rows = {row['name'][-1]: row for row in result['rows']}
    assert result['total'] == 4 and len(rows) == 4
    assert [rows[key]['totalStock'] for key in 'ABCD'] == [10, 3, 0, 0]
    assert not rows['D'].get('goodsWarehouses')
    virtual = '虚拟仓 · ' + missing
    for row in rows.values():
        locations = row.get('goodsWarehouses') or []
        assert all(item['warehouseName'] for item in locations)
        assert sum(item['stockNum'] for item in locations) == row['totalStock']
    assert rows['B']['goodsWarehouses'][0]['warehouseName'] == virtual
    selected = dict(warehouseId=suite.warehouse)
    first, second = [query(**selected, pageIndex=n, pageSize=1) for n in (1, 2)]
    assert first['total'] == second['total'] == 2
    assert sorted([page['rows'][0]['totalStock'] for page in (first, second)]) == [0, 4]
    assert query(**selected, stockState=1)['total'] == 1
    assert query(**selected, stockState=2)['total'] == 1
    actual = 'QA Stock Warehouse'
    expected = [(actual, 4), (actual, 0), (virtual, 6), (virtual, 3), ('虚拟待入库仓', 0)]
    assert sorted(export()) == sorted(expected)
    assert sorted(export(**selected)) == sorted(expected[:2])
    for warehouse, matches in [(suite.warehouse, 1), (missing, 0)]:
        page = suite.store('GET', '/inventory/query/list/select/detail?' + urlencode(dict(
            goodsId=suite.goods, warehouseIds=warehouse, pageIndex=1, pageSize=10)))
        assert page['total'] == matches and len(page['rows']) == matches
        detail = download('exportDetail', dict(id=suite.goods, warehouseIds=warehouse))
        assert sum(draft['number'] in row for row in detail) == matches
    assert sql(state, "SELECT COUNT(*) FROM log WHERE info IN ('导出库存列表','导出库存详情') AND user=" +
               literal(suite.actor)) == '4'
    assert sql(state, snapshot) == before
    assert sql(state, 'SELECT COUNT(*) FROM warehouse WHERE id=' + literal(missing)) == '1'
    suite.audit(document, 0)
    assert suite.inventory() == 0
    assert query(goodsName=prefix + 'A')['rows'][0]['totalStock'] == 6
    print('PASS isolated inbound, reversal, unnamed and mixed stock, warehouse paging, filters and XLSX Normal style')


if __name__ == '__main__':
    main()
