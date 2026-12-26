"""Run only against a prepared psi_qa_ database and isolated service ports."""
import json
import re
from uuid import uuid4
from booking_receive_acceptance import ReceiveSuite
from urllib.request import Request
from urllib.parse import quote
from acceptance import read_state, sql, literal
from purchase_ui_acceptance import PurchaseUiSuite
from backup_acceptance import BackupSuite


def run():
    state = read_state()
    assert re.fullmatch(r'psi_qa_[a-f0-9]{12}', state['database'])
    assert all(18000 <= int(v) <= 19999 for k, v in state.items() if k.endswith('_port'))
    suite = BackupSuite(state)
    frames = suite.request('GET', '/purchase-order/supply/frames', service='purchase')
    assert frames['code'] == 10000 and frames['data']['rows']
    choices = frames['data']
    assert len(choices['rows']) >= 2
    frame = next(r for r in choices['rows'] if r['id'] != choices['current'] and r['customers'] + r['suppliers'] > 0)

    def scoped(port, path, selected, token=suite.token, body=None, method=None):
        assert port in (18022, 18023, 18025) and path.startswith('/')
        request = Request('http://127.0.0.1:%d' % port + path,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={'Authorization': 'Bearer ' + token, 'X-PSI-Frame': quote(selected), 'Content-Type': 'application/json'})
        with suite.opener.open(request, timeout=25) as res:
            return json.load(res)

    sale = '/sale/order/choices?kind=order'
    buy = '/purchase-order/supply/warehouses?booking=true'
    options = scoped(18022, sale, frame['id'])
    assert options['code'] == 10000 and options['data']['frame'] == frame['id']
    assert len(options['data']['customers']) == frame['customers']
    warehouses = scoped(18023, buy, frame['id'])
    assert warehouses['code'] == 10000
    assert {r['id'] for r in warehouses['data']} == {r['id'] for r in options['data']['warehouses']}
    suppliers = scoped(18023, '/purchase-order/supply/eligible', frame['id'], body={})
    assert suppliers['code'] == 10000 and len(suppliers['data']) == frame['suppliers']
    assert suite.request('GET', sale, service='sale')['data']['frame'] == choices['current']
    # Seed a dedicated product in another QA organization. Exercise it using the original admin.
    selected = frame['id']
    local = ReceiveSuite(dict(state, frame_id=selected))
    local.fixture()
    purchase = local.order_body()
    assert suite.request('POST','/purchase-order/add',purchase,service='purchase')['code'] != 10000
    result = scoped(18023, '/purchase-order/add', selected, body=purchase)
    assert result['code'] == 10000, result.get('message')
    assert sql(state, 'SELECT frame FROM bor WHERE id='+literal(result['data'])) == selected

    def purchase_request(method, path, body=None, service=None):
        assert service == 'purchase'
        return scoped(18023, path, selected, body=body, method=method)

    local.request = purchase_request
    local.source = result['data']
    local.lines = sql(state, 'SELECT id FROM bor_info WHERE pid='+literal(local.source)).splitlines()
    assert len(local.lines) == 1
    assert local.audit([local.source])['code'] == 10000
    receipt = local.create_receipt(local.receive_body(2))
    assert sql(state, 'SELECT frame FROM buy WHERE id='+literal(receipt)) == selected
    assert local.check([receipt])['code'] == 10000 and local.inventory() == 0
    assert local.post([receipt])['code'] == 10000 and local.inventory() == 2
    plan = '/sale/order/stock-plan'
    request = [dict(goods=local.goods, unit='unit', nums=3)]
    allocation, = scoped(18022, plan, selected, body=request)['data']
    assert allocation['available'] == 2 and allocation['shortage'] == 1
    assert allocation['picks'][0]['warehouse'] == local.warehouse
    original, = suite.request('POST', plan, request, service='sale')['data']
    assert original['available'] == 0 and not original['picks']
    print('PASS switched order approval, receiving, posting, sale allocation and scope isolation')
    customer = uuid4().hex
    sql(state, 'INSERT INTO customer(id,name,py,number,frame,`user`,category,grade) VALUES (' +
        ','.join(literal(x) for x in [customer, 'QA scoped customer','qa','QS'+customer[:16],selected,local.actor,'0','0'])+')')
    order = dict(frame=selected,customer=customer,time='2026-11-15T00:00:00',number='QAS'+uuid4().hex[:24],
        examine=0,people='',logistics='',file='',data='QA scoped order',
        items=[dict(goods=local.goods,unit='unit',warehouse=local.warehouse,price=100,nums=2,tax=13,discount=0,attr='')])
    assert suite.request('POST','/sale/order/draft',order,service='sale')['code'] != 10000
    result = scoped(18022,'/sale/order/draft',selected,body=order)
    assert result['code'] == 10000, result.get('message')
    assert sql(state,'SELECT frame FROM sor WHERE id='+literal(result['data'])) == selected
    print('PASS switched purchase/sale saves, persisted frame and mismatched frame rejection')
    _, user, _ = suite.new_user()
    ordinary = PurchaseUiSuite.login(suite, user)
    for port, path in [(18022, sale), (18023, buy)]:
        assert scoped(port, path, frame['id'], ordinary)['code'] != 10000
        assert scoped(port, path, 'no-such-qa-frame')['code'] != 10000
    print('PASS restricted frame selection, purchase and sales scope, unchanged default')
    review = '/homepage/system/reconciliation?kind='
    assert scoped(18025, review+'stock', frame['id'], ordinary)['code'] == 403
    for kind in ['stock', 'cash', 'roles', 'supply', 'lines', 'proof', 'numbers']:
        data = suite.request('GET', review+kind, service='homepage')
        assert data['code'] == 10000, (kind, data.get('message'))
        d = data['data']
        assert len(d['rows']) == min(25, d['total'])
        if d['rows']:
            assert {'subject', 'recordId', 'reason'} <= set(d['rows'][0])
        print('PASS',kind,'count and page')
    assert suite.request('GET', review + 'unknown', service='homepage')['code'] != 10000


if __name__ == '__main__':
    run()
