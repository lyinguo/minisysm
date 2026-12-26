"""Verify posted sales, payments and reversals against details and exported rows."""
import re,uuid,os
from acceptance import read_state,sql,literal
from payment_settlement_posting_acceptance import PaymentPostingSuite
from receipt_settlement_acceptance import ReceiptSettlementSuite
from trade_summary_acceptance import query
from reconciliation_acceptance import remaining


def run():
    state=read_state()
    assert re.fullmatch(r'psi_qa_[a-f0-9]{12}',state['database']) and state['report_port']==18029 and all(18000<=int(v)<=19999 for k,v in state.items() if k.endswith('_port'))
    s=PaymentPostingSuite(state)
    f=s.prepare_chain()
    assert f['database']==state['database']
    partner='QAtest'+uuid.uuid4().hex[:16]
    sql(state,'UPDATE supplier SET name='+literal(partner)+' WHERE id='+literal(f['supplier'])+';')
    assert sql(state,'SELECT count(*) FROM supplier WHERE name='+literal(partner))=='1'
    payno=sql(state,'SELECT number FROM omy WHERE id='+literal(f['payment']))
    remaining(s,f,'customer',151)
    params=dict(pageIndex=1,pageSize=50,customer=f['customer'])
    rec=query(s,'detailed-account-receivable-statement',params)
    assert rec['total']==2 and float(rec['rows'][0]['balance'])==151, 'Sales and returns must leave 151'
    assert query(s,'detailed-account-receivable-statement',dict(params,category='1'))['total']==2
    assert len(query(s,'detailed-account-receivable-statement',dict(params,category='0'),True))==3
    print('PASS 151 receivable, return, balance and export')
    def check(stage,amt):
        remaining(s,f,'supplier',amt)
        flag=sql(state,'SELECT examine FROM omy WHERE id='+literal(f['payment']))
        params=dict(pageIndex=1,pageSize=50,supplier=partner)
        rows=query(s,'detailed-account-payable-statement/query',params)['rows']
        sheet=query(s,'detailed-account-payable-statement',params,True)
        match=[row for row in rows if row.get('documentNumber')==payno]
        assert flag==('1' if stage=='posted' else '0')
        assert len(rows)==3+int(flag) and len(match)==int(flag)
        assert len(sheet)==len(rows)+1 and sum(any(str(v)==payno for v in row) for row in sheet)==int(flag)
        assert float(rows[0]['accountsPayableBalance'])==amt
        assert query(s,'detailed-account-payable-statement/query',dict(params,supplierType='1'))['total']==(3 if amt else 0)
        assert query(s,'detailed-account-payable-statement/query',dict(params,supplierType='0',pageSize=1))['total']==len(rows)
        print(stage,'approved',flag,'supplier unpaid',amt,'rows',len(rows),'matching payment',len(match),'payment in excel',sum(any(str(v)==payno for v in row) for row in sheet),'types',[r.get('documentType','') for r in rows])
        if len(match):print('payment amount shown',[r.get('advancePaymentIncrease') for r in match])
    check('draft',954)
    assert s.post_payment(s.command(f['payment']))['data']==1
    check('posted',0)
    assert s.post_payment(dict(id=f['payment'],status=0,version=s.document(f['payment'])['version']))['data']==1
    check('reversed',954)
    check_customer_receipt(state)


def check_customer_receipt(state):
    suite = ReceiptSettlementSuite(state)
    f = suite.prepare_trade()
    path = 'detailed-account-receivable-statement'
    params = dict(pageIndex=1, pageSize=50, customer=f['customer'])
    identifier = f['receipt']

    def verify(stage, posted):
        unpaid = 0 if posted else 151
        suite.balances(f, 1322 if posted else 1171, unpaid)
        remaining(suite, f, 'customer', unpaid)
        data = query(suite, path, dict(params, category='0'))
        sheet = query(suite, path, params, True)
        assert len(data['rows']) == data['total'] == 2 + int(posted)
        assert float(data['rows'][0]['balance']) == unpaid
        assert sum(row['number'] == f['receipt_number'] for row in data['rows']) == int(posted)
        assert len(sheet) == data['total'] + 1
        assert sum(f['receipt_number'] in row for row in sheet) == int(posted)
        assert query(suite, path, dict(params, category='1'))['total'] == (0 if posted else 2)
        assert query(suite, path, dict(params, endTime='2000-01-01'))['total'] == 0
        print('PASS receipt', stage, 'cash, stock, statement, details, outstanding filter and export')

    verify('draft', False)
    assert suite.post_receipt(suite.command(identifier))['data'] == 1
    verify('posted', True)
    current = suite.receipt_document(identifier)
    assert suite.post_receipt(dict(id=identifier, status=0, version=current['version']))['data'] == 1
    verify('reversed', False)


if __name__ == '__main__':
    os.environ['PSI_QA_BATCH']='1'
    run()
