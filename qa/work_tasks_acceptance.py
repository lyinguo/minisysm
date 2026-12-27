"""Real logins, task ownership and handoffs on the isolated gateway and database."""
import bcrypt, json, uuid, secrets, urllib.request, urllib.error
from acceptance import authenticate_isolated, read_state, authenticate_registered_login, sql, literal, verify_qa_gateway_routes
state=read_state()
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
verify_qa_gateway_routes(opener,state)
def insert(table,**values):
    sql(state,'INSERT INTO `'+table+'` ('+','.join('`'+k+'`' for k in values)+') VALUES ('+','.join(literal(v) for v in values.values())+');')
def makeRole():
    roles=sql(state,"SELECT id FROM role WHERE keyword='ROLE_PSI_FOLLOWUP' LIMIT 1;")
    if roles: return roles
    role=uuid.uuid4().hex
    insert("role",id=role,name='QA follow',root='[]',auth='{}',keyword='ROLE_PSI_FOLLOWUP')
    return role
def makeUser(role):
    key=uuid.uuid4().hex
    login='qa_follow_'+key[:9]
    credential=secrets.token_urlsafe(12)
    insert('user',id=key,name='QA '+key[:8],py='qa',tel='199'+str(int(key[:8],16)%100000000).zfill(8),frame=state['frame_id'],role=role,user=login,pwd=bcrypt.hashpw(credential.encode(),bcrypt.gensalt()).decode(),img='',token='',expire=0,data='',more='{}')
    token=authenticate_registered_login(state,login,credential,opener)
    return key,login,credential,token
def call(token,url,payload=None):
    request=urllib.request.Request("http://127.0.0.1:18001"+url,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},data=None if payload is None else json.dumps(payload).encode())
    try:
        with opener.open(request,timeout=12) as r:return r.status,json.load(r)
    except urllib.error.HTTPError as ex:return ex.code,{}

base='/basic_information/tasks'
def run():
    _,admin,_=authenticate_isolated(state,registered=True)
    rid=makeRole()
    first=makeUser(rid)
    second=makeUser(rid)
    for actor in [first,second]:
        assert call(actor[-1],'/login/current-user')[1]['data']['id']==actor[0]
        assert call(actor[-1],'/login/get-menus')[0]==403
        assert call(actor[-1],'/basic_information/customer/query-all?pageIndex=1&pageSize=10')[0]==403
    print('PASS separate logins with restricted gateway scope')
    unique='T'+uuid.uuid4().hex[:14]
    def check(token,endpoint,payload=None):
        status,result=call(token,endpoint,payload)
        if status!=200 or result.get('code')!=10000:
            raise AssertionError((status,result.get('code'),str(result.get('data',''))[:205]))
        return result.get('data')
    def find(actor):
        return check(actor,base+'?keyword='+unique)
    customer=check(admin,'/basic_information/customer/add-customer',
                   dict(name=unique,py='qa',frame=state['frame_id'],user=first[0],category='QA',grade='QA',
                        data='',bank='',account='',tax='',contacts='[]'))
    personal=find(first[-1])
    assert personal['total']==1 and 'owners' not in personal and not personal['admin']
    row=personal['rows'][0]
    assert row['id']==customer and row['ownerId']==first[0]
    assert find(second[-1])['total']==0
    assert call(second[-1],base+'?owner='+first[0])[1].get('code')==403
    assert find(admin)['admin'] and find(admin)['total']==1
    def change(row):
        return {k:row[k] for k in ['kind','id','ownerId','stage','revision']}
    cmd=dict(change(row),note='QA follow up')
    assert call(second[-1],base+'/follow',cmd)[1].get('code')==403
    assert call(first[-1],base+'/assign',dict(cmd,target=second[0]))[0]==403
    check(first[-1],base+'/follow',cmd)
    assert call(first[-1],base+'/follow',cmd)[1].get('code')!=10000
    recorded=find(admin)['rows'][0]
    assert recorded['note']==cmd['note'] and recorded['followed']
    assert check(first[-1],base+'?state=open&keyword='+unique)['total']==0
    assert call(admin,base+'/assign',dict(change(recorded),target='unknown-account'))[1].get('code')!=10000
    assert find(first[-1])['rows'][0]['revision']==recorded['revision']
    check(admin,base+'/assign',dict(change(recorded),target=second[0]))
    assert not find(first[-1])['rows'] and find(second[-1])['total']==1
    assert call(first[-1],base+'/follow',cmd)[1].get('code')==403
    assert sql(state,'SELECT user FROM customer WHERE id='+literal(customer))==second[0]
    print('PASS admin overview, own rows, cross-user denial, follow-up, stale revision, handoff and persistence')

    supplier, order = uuid.uuid4().hex, uuid.uuid4().hex
    insert('supplier', id=supplier, name='QA '+unique, py='qa', number='S'+unique,
           frame=state['frame_id'], user=first[0], category='0')
    insert('bor', id=order, frame=state['frame_id'], supplier=supplier, time='2026-12-20', number='P'+unique,
           total=100, actual=100, arrival='2026-12-21', examine=1, state=0, user=second[0])
    lookup=base+'?kind=bor&keyword='+unique
    row=check(first[-1],lookup)['rows'][0]
    assert row['stage']=='待收货' and check(second[-1],lookup)['total']==0
    today=sql(state,'SELECT CURRENT_DATE')
    assert call(first[-1],base+'/follow',dict(change(row),note='invalid',nextDate='2001-01-01'))[1]['code']!=10000
    check(first[-1],base+'/follow',dict(change(row),note='Call tomorrow',nextDate=today,urgent='1'))
    open_rows=check(first[-1],lookup+'&state=open')
    row=open_rows['rows'][0]
    assert row['followed'] and row['nextDate']==today and row['urgent'] and row['dueToday']
    assert open_rows['queues']['today']==open_rows['queues']['receive']==1
    assert check(first[-1],lookup+'&state=receive')['total']==1
    assert check(second[-1],lookup+'&state=open')['queues']['receive']==0
    sql(state, "UPDATE psi_task_reminder SET due_on=CURRENT_DATE-INTERVAL 1 DAY WHERE kind='bor' AND source_id="+literal(order))
    assert check(first[-1],lookup+'&state=overdue')['rows'][0]['overdue']==1
    check(admin,base+'/assign',dict(change(row),target=second[0]))
    assigned=check(second[-1],lookup)['rows'][0]
    assert not assigned.get('nextDate') and not assigned['urgent'] and not assigned.get('note')
    print('PASS active work survives follow-up, scoped counters, date validation, overdue and handoff')
    assert check(first[-1],lookup)['total']==0 and check(second[-1],lookup)['total']==1
    assert sql(state,'SELECT user FROM supplier WHERE id='+literal(supplier))==first[0]
    check(admin,base+'/assign',dict(change(check(admin,lookup)['rows'][0]),target=first[0]))
    assert sql(state,'SELECT user FROM bor WHERE id='+literal(order))==second[0]
    sql(state,'UPDATE bor SET state=2 WHERE id='+literal(order))
    assert check(first[-1],lookup+'&state=open')['total']==0
    assert check(first[-1],lookup)['rows'][0]['stage']=='已收货'
    assert check(first[-1],lookup+'&state=closed')['total']==1
    sale=uuid.uuid4().hex
    insert('sell',id=sale,frame=state['frame_id'],customer=customer,time=today,number='SN'+unique,
           total=100,actual=100,money=0,nucleus=0,examine=1,cse=0,check=1,invoice=0,user=first[0])
    debt=base+'?kind=sell&keyword='+unique
    debtor=check(second[-1],debt)['rows'][0]
    assert debtor['stage']=='待收款'
    check(second[-1],base+'/follow',dict(change(debtor),note='Promised payment'))
    assert check(second[-1],debt+'&state=collect')['total']==1
    assert check(second[-1],debt+'&state=open')['rows'][0]['followed']==1
    sql(state,'UPDATE sell SET money=100,nucleus=2 WHERE id='+literal(sale))
    assert check(second[-1],debt+'&state=open')['total']==0
    assert check(second[-1],debt+'&state=closed')['rows'][0]['stage']=='已结清'
    print('PASS recording a promise does not settle the receivable')
    print('PASS inherited purchase owner, separate order handoff, unchanged creator and live receipt state')

if __name__=='__main__':
    run()
