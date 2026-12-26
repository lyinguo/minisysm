"""Verify actual receipts, issues, returns and reversal on both J5 detail pages and Excel exports."""
from collections import Counter
from decimal import Decimal
from io import BytesIO
import json
from uuid import uuid4
from urllib.parse import urlencode
from urllib.request import Request
from zipfile import ZipFile
from xml.etree import ElementTree

from acceptance import QA, read_state, sql, literal
from booking_receive_acceptance import ReceiveSuite
from purchase_ui_acceptance import PurchaseUiSuite
from report_sheet import read_report_rows


class PostedDetail(ReceiveSuite):
    def endpoint(self, kind, action='query', **filters):
        params = {'pageIndex': 1, 'pageSize': 20, **filters}
        return '/j5-reportmanagement/' + kind + '-detail-form/' + action + '?' + urlencode(params)

    def rows(self, kind='procurement', **filters):
        result = self.request('GET', self.endpoint(kind, **filters), service='report')
        assert result.get('code') == 10000, result.get('message')
        data = result['data']
        assert data['total'] == len(data.get('rows', [])), (kind, data['total'], len(data.get('rows', [])))
        return data.get('rows', [])

    def field(self, table, key, column='name'):
        return sql(self.state, 'SELECT ' + column + ' FROM ' + table + ' WHERE id=' + literal(key))

    def export(self, kind, filters, expected, captions, query_rows=()):
        assert self.state['report_port'] == 18029
        req = Request('http://127.0.0.1:18029' + self.endpoint(kind, 'export', **filters),
                      headers={'Authorization': 'Bearer ' + self.token})
        with self.opener.open(req, timeout=25) as response:
            with ZipFile(BytesIO(response.read())) as book:
                sheet = ElementTree.fromstring(book.read('xl/worksheets/sheet1.xml'))
                assert len(sheet.findall('.//{*}row')) == len(expected) + 1
                text = ''.join(''.join(ElementTree.fromstring(book.read(entry)).itertext())
                               for entry in ['xl/worksheets/sheet1.xml', 'xl/sharedStrings.xml']
                               if entry in book.namelist())
                for word in [*expected, *captions, '单据类型', '所属组织']:
                    assert word in text, 'Missing exported column or value: ' + word
                columns, rows = read_report_rows(book)
                fields = {'数量': 'nums', '折扣额': 'dsc', '金额': 'total', '税额': 'tat', '价税合计': 'tpt'}
                assert fields.keys() <= columns.keys()
                for row in rows:
                    assert all(row.get(columns[k]) for k in fields), (kind, 'blank numeric cell')
                actual = Counter((row[columns['单据编号']], *(Decimal(row[columns[k]]) for k in fields))
                                 for row in rows)
                target = Counter((row['number'], *(Decimal(str(row[k])) for k in fields.values()))
                                 for row in query_rows)
                assert actual == target, (kind, 'Excel quantities or amounts differ from query')

    def run(self):
        f = json.loads((QA / 'runtime/trade-flow-fixture.json').read_text(encoding='utf-8'))
        assert f['database'] == self.state['database']
        for kind, party, main, refund, title in [
                ('procurement', 'supplier', 'buy', 'bre', '采购'),
                ('sales', 'customer', 'sell', 'sre', '销售')]:
            def details():
                ids = f['receipts'] if main == 'buy' else [f['sale']]
                reverse = f['purchase_return' if main == 'buy' else 'sales_return']
                expected = {self.field(main, i, 'number') for i in ids}
                ret = self.field(refund, reverse, 'number')
                partner = self.field(party, f[party])
                location = self.field('warehouse', f['warehouse'])
                filters = {party: f[party], 'warehouse': f['warehouse'], 'name': self.field('goods', f['goods'])}
                rows = self.rows(kind, **filters)
                assert len(rows) == len(ids) + 1, (kind, len(rows))
                assert {r['number'] for r in rows if r['type'] == 1} == expected
                assert {r['number'] for r in rows if r['type'] == 0} == {ret}
                assert all(r.get('frame') and r[party] == partner and r['warehouse'] == location for r in rows)
                for flag, amount in enumerate([226, 1130] if main == 'buy' else [113, 339]):
                    assert sum(Decimal(str(r['tpt'])) for r in rows if r['type'] == flag) == amount
                by_name = self.rows(kind, number=ret, warehouse=location, **{party: partner})
                assert [r['number'] for r in by_name] == [ret]
                returns = self.rows(kind, type=0, **filters)
                assert [r['number'] for r in returns] == [ret]
                date = rows[0]['time'][:10]
                dated = self.rows(kind, startTime=date, endTime=date, **filters)
                assert dated == [r for r in rows if r['time'].startswith(date)]
                self.export(kind, filters, expected | {ret}, [title + '单', title + '退货单', partner, location], rows)
                return ['Real posted documents only, partner and warehouse names, day boundary, tax totals, return filter and XLSX contents']
            self.case('detail.' + kind + '_query_and_export', details)

        def scope():
            admin = self.token
            account, user, _ = self.new_user()
            org = self.state['frame_id']
            other = uuid4().hex
            sql(self.state, "INSERT INTO frame(id,pid,name,sort) VALUES(" + literal(other) + ",'0','QA Report Scope',0)")
            examples = [('procurement', self.field('buy', f['receipts'][0], 'number')),
                        ('sales', self.field('sell', f['sale'], 'number'))]
            try:
                self.token = PurchaseUiSuite.login(self, user)
                for kind, number in examples:
                    assert len(self.rows(kind, number=number)) == 1, kind + ' own organization'
                sql(self.state, 'UPDATE `user` SET frame=' + literal(other) + ' WHERE id=' + literal(account))
                for kind, number in examples:
                    assert not self.rows(kind, number=number), kind + ' other organization'
                    self.export(kind, {'number': number}, set(), [])
            finally:
                self.token = admin
                sql(self.state, 'UPDATE `user` SET frame=' + literal(org) + ' WHERE id=' + literal(account))
            return ['Current organization is evaluated on each query and XLSX export with the same token']
        self.case('detail.live_organization_read_and_export', scope)

        def lifecycle():
            self.setup()
            order = self.field('bor', self.source, 'number')
            assert not self.rows(number=order)
            receipt = self.create_receipt(self.receive_body(1))
            number = self.field('buy', receipt, 'number')
            assert not self.rows(number=number)
            assert self.check([receipt])['code'] == 10000 and not self.rows(number=number)
            assert self.post([receipt])['code'] == 10000
            rows = self.rows(number=number)
            assert len(rows) == 1 and rows[0]['nums'] == 1 and self.inventory() == 1
            assert self.post([receipt], 0)['code'] == 10000
            assert not self.rows(number=number) and self.inventory() == 0
            return ['Order excluded, partial receipt excluded in draft and review, only posted quantity appears, reversal removes it and reverses inventory']
        self.case('detail.partial_receipt_and_reversal', lifecycle)
        self.write_report()


if __name__ == '__main__':
    PostedDetail(read_state()).run()
