"""Isolated multi-line sale, homepage/ledger reconciliation, profit pagination and reversal.

Run independently after starting the dedicated QA services. No shared report file is written.
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re
from urllib.parse import urlencode

from acceptance import literal, read_state, sql
from sale_posting_acceptance import SalePostingSuite


def amount(value):
    return Decimal(str(value))


def verify_state(state):
    ports = dict(oauth=18002, c1=18091, store=18020, sale=18022, homepage=18025, report=18029)
    if not re.fullmatch('psi_qa_[a-f0-9]{12}', state['database']) or any(
            state.get(key + '_port') != port for key, port in ports.items()):
        raise RuntimeError('Only the dedicated QA database and ports may be used')


class HomepageTotals(SalePostingSuite):
    def __init__(self, state):
        verify_state(state)
        super().__init__(state)
        self.today = date.today()
        self.day = self.today.isoformat()
        self.start = literal(self.day)
        self.end = literal((self.today + timedelta(days=1)).isoformat())

    def checked_request(self, service, method, endpoint, body=None):
        result = self.request(method, endpoint, body, service=service)
        assert result['code'] == 10000, (service, endpoint.split('?')[0], result.get('code'), result.get('message'))
        return result['data']

    # Do not let a failing run overwrite another suite's diagnostic files.
    def store(self, method, endpoint, body=None):
        return self.checked_request('store', method, endpoint, body)

    def sale(self, method, endpoint, body=None):
        return self.checked_request('sale', method, endpoint, body)

    def read(self, service, endpoint):
        return self.checked_request(service, 'GET', endpoint)

    def prepare(self):
        # WarehouseSuite and fixture create separate, run-specific products.
        second = self.goods
        self.fixture(stock=0)
        self.products = (self.goods, second)
        self.scope = '(' + ','.join(map(literal, self.products)) + ')'
        # Match the receipt prices even if the current QA valuation mode uses base prices.
        self.reference_prices()
        sql(self.state, 'UPDATE goods SET batch=1 WHERE id IN ' + self.scope)
        received_day = (self.today - timedelta(days=1)).isoformat()
        inbound = self.inbound(8)
        inbound.update(time=received_day + ' 09:10:00', total=50)
        lines = inbound['otherInListDetailInfoDTOList']
        lines.append(dict(lines[0], goods=second, price=4.25, total=34))
        sale = self.body()
        self.fee = Decimal('1.25')
        sale.update(time=self.day + ' 00:01:02', money=5.75, cost=float(self.fee), account=self.account)
        sale['items'][0].update(price=13.75, nums=2, tax=.13, discount=1)
        sale['items'].append(dict(sale['items'][0], goods=second, price=8.2, nums=3, tax=.1))
        for index, line in enumerate(lines):
            metadata = dict(batch='QAH' + self.products[index][:10],
                            mfd=(self.today - timedelta(days=12+index)).isoformat())
            line.update(metadata)
            sale['items'][index].update(metadata)
        entry = self.store('POST', '/otherin/add', inbound)
        self.audit(entry, 1)
        self.number = sale['number']
        self.id = self.create(sale)
        self.key = literal(self.id)
        self.sale('POST', '/sale/form/check?check=true', [self.id])
        header = self.scalar("SELECT DATE(time),actual,money,CAST(examine AS SIGNED) FROM sell WHERE id=" + self.key)
        day, actual, paid, audited = header.split('\t')
        assert day == self.day and audited == '0', 'The reviewed sale must be dated today and unposted'
        self.actual, self.paid = amount(actual), amount(paid)
        assert self.actual == Decimal('58.135') and self.paid == Decimal('5.75'), 'Unexpected sale/receipt totals'
        dates = self.scalar("SELECT DATE(mfd) FROM sell_info WHERE pid=" + self.key).splitlines()
        assert len(dates) == 2 and set(dates) == {line['mfd'] for line in lines}
        self.cost = Decimal('16.75')  # 2 x 2 + 3 x 4.25 at actual acquisition prices
        print('PASS prior-day inbound 8+8, two production dates, today checked sale gross amount 58.135')

    def reference_prices(self):
        sql(self.state, 'UPDATE goods SET buy=IF(id=' + literal(self.goods) + ',2,4.25) WHERE id IN ' + self.scope)

    def expected_daily(self):
        # Read independent header, line and ledger values. Do not sum the same header twice.
        rows = self.scalar(
            'SELECT s.id,s.actual,si.id,si.nums*g.buy,sc.bct FROM sell s '
            'LEFT JOIN sell_info si ON si.pid=s.id LEFT JOIN goods g ON g.id=si.goods '
            "LEFT JOIN summary sc ON sc.type='sell' AND sc.`class`=s.id AND sc.info=si.id "
            'WHERE s.examine=1 AND s.time>=' + self.start + ' AND s.time<' + self.end)
        headers, estimates, costs = {}, {}, {}
        for row in rows.splitlines():
            bill, actual, line, estimate, posted = row.split('\t')
            headers[bill] = amount(actual)
            key = bill, line
            estimates[key] = Decimal(0) if estimate == 'NULL' else amount(estimate)
            if posted != 'NULL':
                costs[key] = costs.get(key, Decimal(0)) + amount(posted)
        sales = sum(headers.values(), Decimal(0))
        total_cost = sum(costs.get(key, estimate) for key, estimate in estimates.items())
        income = self.scalar('SELECT COALESCE(SUM(money),0) FROM account_info WHERE direction=1 '
                             'AND time>=' + self.start + ' AND time<' + self.end)
        return sales, sales - total_cost, len(headers), amount(income)

    def expected_inventory(self, scoped=False):
        # Validate signed stock value from actual movements, including legacy non-sale movements.
        statement = (
            'SELECT COALESCE(SUM(IF(ri.direction=1,1,-1)*COALESCE(sc.bct,'
            "IF(ri.type IN ('buy','bre','entry','extry','swapEnter','swapOut'),ri.price*ri.nums,0))),0) "
            'FROM room r JOIN goods g ON g.id=r.goods JOIN room_info ri ON ri.pid=r.id '
            'LEFT JOIN summary sc ON sc.pid=ri.id')
        if scoped:
            statement += ' WHERE r.goods IN ' + self.scope
        return amount(self.scalar(statement)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)

    def read_daily(self):
        data = self.read('homepage', '/homepage/query-data-statistics')
        return tuple(amount(data[field]['amount']) for field in (
            'dailySales', 'dailyGross', 'dailyCount', 'dailyIncome'))

    def read_inventory(self):
        data = self.read('homepage', '/homepage/query-balance/sum')
        values = [item['value'] for item in data['list'] if item['label'] == '库存成本']
        assert len(values) == 1
        return amount(values[0].replace('元', '').replace(',', ''))

    @staticmethod
    def stable(expected, read):
        # Other suites may post unrelated transactions concurrently.
        for _ in range(4):
            before = expected()
            observed = read()
            if before == expected():
                assert observed == before, (read.__name__, 'observed', observed, 'expected', before)
                return observed
        raise AssertionError('Concurrent QA writes changed global totals repeatedly. Re-run independently.')

    def verify_export(self, mode, query):
        import io
        from openpyxl import load_workbook
        from urllib.request import Request

        url = 'http://127.0.0.1:18029/j5-reportmanagement/sales-profit/export?' + urlencode(query)
        req = Request(url, headers={'Authorization': 'Bearer ' + self.token})
        with self.opener.open(req, timeout=15) as res:
            workbook = load_workbook(io.BytesIO(res.read()), data_only=True, read_only=True)
        try:
            rows = iter(workbook.active.values)
            fields = next(rows)
            data = [dict(zip(fields, row)) for row in rows]
            assert len(data) == (3 if mode == '显示明细' else 1)
            head = data[0]
            assert head['单据编号'] == self.number and head['核销状态'] == '部分核销', mode
            for name, expected in [('实际金额', self.actual), ('成本', self.cost), ('单据费用', self.fee),
                                   ('毛利润', self.actual - self.cost), ('净利润', self.actual - self.cost - self.fee),
                                   ('核销金额', self.paid)]:
                assert amount(head[name]) == expected, (name, mode)
            if mode == '显示明细':
                assert sum(amount(item['税额']) for item in data[1:]) == Decimal('6.035')
                assert sum(amount(item['价税合计']) for item in data[1:]) == self.actual
            print('PASS export', mode, 'receipt status, net, costs and tax')
        finally:
            workbook.close()

    def profit(self, posted):
        for mode in ('隐藏明细', '显示明细'):
            query = dict(pageIndex=1, pageSize=1, number=self.number, customer=self.customer,
                         beginTime=self.day, leftTime=self.day, data=mode, type='销售单', user=self.actor)
            result = self.read('report', '/j5-reportmanagement/sales-profit?' + urlencode(query))
            assert int(result['total']) == int(posted), (mode, 'Count documents, not lines', result['total'])
            if not posted:
                assert not result['rows'], 'Unchecked or reversed sale in profit report'
                continue
            assert len(result['rows']) == 1
            row = result['rows'][0]
            assert amount(row['cost']) == self.fee and amount(row['netProfit']) == self.actual - self.cost - self.fee
            assert amount(row['money']) == self.paid and int(row['nucleus']) == 1
            self.verify_export(mode, query)
            assert row['number'] == self.number and amount(row['actual']) == self.actual
            assert amount(row['buy']) == self.cost and amount(row['grossProfit']) == self.actual - self.cost, mode
            if mode == '显示明细':
                assert len(row['list']) == 2, 'pageSize=1 truncated a single document'
                by_qty = {amount(line['nums']): line for line in row['list']}
                for qty, price, cost in [(2, '31.075', '4'), (3, '27.06', '12.75')]:
                    item = by_qty[qty]
                    assert amount(item['tax']) == amount(price) - amount(item['totalInfo'])
                    assert amount(item['tpt']) == amount(price)
                    assert amount(item['buy']) == amount(cost)
                    assert amount(item['grossProfit']) == amount(price) - amount(cost)
                assert sum(amount(item['grossProfit']) for item in row['list']) == amount(row['grossProfit'])
            query['pageIndex'] = 2
            next_page = self.read('report', '/j5-reportmanagement/sales-profit?' + urlencode(query))
            assert not next_page['rows'], 'The second line leaked to a second page'

    def verify(self, stage, posted):
        assert date.today() == self.today, 'Midnight during test, re-run it'
        assert self.balance('account', self.account) == Decimal(100) + (self.paid if posted else 0)
        assert self.balance('customer', self.customer) == (self.actual - self.paid if posted else 0)
        assert self.ledger_count('summary', self.id) == (2 if posted else 0)
        assert self.ledger_count('account_info', self.id) == int(posted)
        stock = self.expected_inventory(True)
        assert stock == Decimal(50) - (self.cost if posted else 0), (stage, 'Stock value', stock)
        for goods, movement in zip(self.products, (2, 3)):
            units = self.scalar('SELECT COALESCE(SUM(nums), 0) FROM room WHERE goods=' + literal(goods))
            assert amount(units) == 8 - (movement if posted else 0), 'Line stock mismatch'
        daily = self.stable(self.expected_daily, self.read_daily)
        inventory = self.stable(self.expected_inventory, self.read_inventory)
        print('PASS', stage, 'daily sales/gross/count/income and signed stock value match database')
        self.profit(posted)
        print('PASS', stage, 'summary and detailed profit, one document per page')
        return daily + (inventory,)

    def run(self):
        self.prepare()
        base = self.verify('checked', False)
        assert self.post([self.id])['code'] == 10000, 'Sale posting failed'
        try:
            posted = self.verify('posted', True)
            sql(self.state, 'UPDATE goods SET buy=99.75 WHERE id IN ' + self.scope)
            changed = self.verify('reference changed', True)
        finally:
            self.reference_prices()
            assert self.post([self.id], False)['code'] == 10000, 'Sale reversal failed'
        undone = self.verify('reversed', False)
        delta = tuple(current - old for current, old in zip(posted, base))
        expected = self.actual, self.actual-self.cost, 1, self.paid, -self.cost
        assert delta == expected and posted == changed and undone == base, (
            'Totals changed outside the isolated fixture or failed to reverse. Re-run independently.',
            delta, expected, changed == posted, undone == base)
        print('PASS deltas +58.135 sales, +41.385 gross, +1 bill, +5.75 income, -16.75 stock; reversal exact')


if __name__ == '__main__':
    HomepageTotals(read_state()).run()
