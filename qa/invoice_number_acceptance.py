"""Exercise the real invoice service, including duplicate submissions, on the QA gateway only."""
from concurrent.futures import ThreadPoolExecutor
import datetime
import re
import uuid

from acceptance import Suite, literal, read_state, sql


class Invoices(Suite):
    through_gateway = True
    root = '/finance/trade-invoice/'

    def __init__(self):
        state = read_state()
        assert state['finance_port'] == 18028
        super().__init__(state)
        self.frame = state['frame_id']
        self.party = self.new_party()

    def insert(self, table, **fields):
        sql(self.state, 'INSERT INTO `' + table + '` (' +
            ','.join('`' + k + '`' for k in fields) + ') VALUES (' +
            ','.join(literal(v) for v in fields.values()) + ');')

    def new_party(self):
        key = uuid.uuid4().hex
        self.insert('supplier', id=key, frame=self.frame, user=self.state['actor_id'],
                    category='QA', name='QA ' + key[:12], py='QA', number='GS' + key[:16])
        return key

    def source(self, party=None, examined=1):
        key = uuid.uuid4().hex
        self.insert('buy', id=key, frame=self.frame, supplier=party or self.party,
                    user=self.state['actor_id'], number='IV' + key[:16], time='2026-01-01',
                    examine=examined, total=100, actual=100, money=0, invoice=0, nucleus=0, cse=0, check=0)
        return key

    def issue(self, keys, amount=100, kind='buy', **extra):
        payload = dict(infos=[dict(id=k, type=kind, amount=amount) for k in keys],
                       time='2026-01-01 00:00:00', title='QA invoice', **extra)
        return self.request('POST', self.root + 'add', payload, service='gateway')

    def rows(self, path):
        result = self.request('GET', self.root + 'list/' + path, service='gateway')
        assert result['code'] == 10000
        return result['data']['rows']

    def check(self):
        a, b, draft = self.source(), self.source(), self.source(examined=0)
        day = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d')
        prefix = 'FP' + day + '-'
        counter = "SELECT COALESCE(MAX(last_issued),0) FROM psi_invoice_number_sequence WHERE issue_day=" + literal(day)
        previous = int(sql(self.state, counter))
        assert self.issue([a], number='MANUAL')['code'] != 10000
        assert self.issue([draft])['code'] != 10000
        assert self.issue([a, self.source(self.new_party())])['code'] != 10000
        assert self.issue([a], 101)['code'] != 10000
        assert int(sql(self.state, counter)) == previous
        assert not self.rows('invoice?pageIndex=1&pageSize=10&number=IV' + draft[:16])
        print('PASS supplied number, draft, mixed partners and excess amount rejected without reserving numbers')

        # Fail only the second line of this isolated test batch, after allocating a number.
        trigger = 'qa_invoice_' + uuid.uuid4().hex[:14]
        sql(self.state, "CREATE TRIGGER " + trigger + " BEFORE INSERT ON invoice FOR EACH ROW " +
            "SET NEW.money = IF(NEW.`class`=" + literal(b) + ",NULL,NEW.money);")
        try:
            try:
                result = self.issue([a, b], 20)
            except AssertionError as error:
                assert 'HTTP 500' in str(error), str(error)
            else:
                assert result['code'] != 10000
        finally:
            sql(self.state, 'DROP TRIGGER ' + trigger)
        assert sql(self.state, "SELECT COUNT(*) FROM invoice WHERE `class` IN (" + literal(a) + "," + literal(b) + ")") == '0'
        assert int(sql(self.state, counter)) == previous
        print('PASS second insert failure rolls back first line and sequence')

        first = self.issue([a, b], 20)
        assert first['code'] == 10000, str(first)[:170]
        number = first['data']
        assert re.fullmatch(prefix + r'[0-9]{6,}', number)
        report = self.rows('report?pageIndex=1&pageSize=20&inr=' + number)
        assert len(report) == 2 and all(row['invNumber'] == number and row['invMoney'] == 20 for row in report)
        source = self.rows('invoice?pageIndex=1&pageSize=10&status=1&number=IV' + a[:16])
        assert len(source) == 1 and source[0]['invoiceTotal'] == 80 and source[0]['status'] == '部分开票'
        second = self.issue([a], 80)
        assert second['code'] == 10000 and int(second['data'].split('-')[1]) == int(number.split('-')[1]) + 1
        assert self.issue([a], 1)['code'] != 10000
        print('PASS one number per batch, report lookup, partial and final registration, already invoiced rejected')

        customer = uuid.uuid4().hex
        self.insert('customer', id=customer, frame=self.frame, user=self.state['actor_id'],
                    category='QA', grade='QA', name='QA ' + customer[:12], py='QA', number='KH' + customer[:16])
        numbers = {number, second['data']}
        for kind in ('sell', 'bre', 'sre'):
            key = uuid.uuid4().hex
            source = {'supplier': self.party} if kind == 'bre' else {'customer': customer}
            self.insert(kind, id=key, frame=self.frame, **source,
                        user=self.state['actor_id'], number='IV' + key[:16], time='2026-01-01',
                        examine=1, total=100, actual=100, money=0, invoice=0, nucleus=0, cse=0, check=0)
            saved = self.issue([key], kind=kind)
            assert saved['code'] == 10000 and saved['data'] not in numbers, (kind, saved['code'])
            numbers.add(saved['data'])
            items = self.rows('report?pageIndex=1&pageSize=10&inr=' + saved['data'])
            assert len(items) == 1 and items[0]['type'] == kind and items[0]['number'] == 'IV' + key[:16]
        print('PASS sales and both return document types share the sequence, report links match')

        keys = [self.source() for _ in range(6)]
        with ThreadPoolExecutor(max_workers=6) as workers:
            results = list(workers.map(lambda key: self.issue([key]), keys))
            same = list(workers.map(lambda _: self.issue([b], 80), range(3)))
        assert all(item['code'] == 10000 for item in results)
        assert len({item['data'] for item in results}) == len(keys)
        assert sum(item['code'] == 10000 for item in same) == 1
        assert float(sql(self.state, 'SELECT SUM(money) FROM invoice WHERE `class`=' + literal(b))) == 100
        print('PASS six parallel unique numbers and only one full balance consumed on concurrent resubmission')


if __name__ == '__main__':
    Invoices().check()
