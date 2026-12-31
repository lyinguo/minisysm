"""Bounded local capacity check using disposable accounts and a dedicated QA MySQL clone.

Run from the repository with --lab NAME under qa/runtime. The lab's state.json
and per-service application.yaml must describe a loopback-only QA deployment.
Use --users first to establish independent sessions. No credentials in reports.
"""
import argparse
import base64
import concurrent.futures
from collections import Counter, defaultdict
import ctypes
import http.client
import json
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time
import urllib.request
import uuid

import yaml

from acceptance import QA, authenticate_registered_login, literal, qa_identities, sql, verify_qa_gateway_routes
import load_booking
import load_purchase
import load_sales

SERVICES = {'gateway': 18001, 'oauth': 18002, 'login': 18003, 'purchase': 18023,
            'sale': 18022, 'store': 18020, 'payment': 18024, 'fund': 18026}
HOST = '127.0.0.1'
MODULES = {'purchase': load_purchase, 'sale': load_sales, 'booking': load_booking}
clock = time.perf_counter


def check_lab(root):
    state = json.loads((root / 'state.json').read_text(encoding='utf-8-sig'))
    container = state['container']
    if not re.fullmatch(r'psi-qa-bench-[a-zA-Z0-9-]+', container) or not re.fullmatch(
            r'psi_qa_[0-9a-f]{12}', state['database']):
        raise ValueError('Use a disposable QA MySQL clone')
    addr = subprocess.check_output(['docker', 'port', container, '3306/tcp'], text=True).strip()
    if addr != '127.0.0.1:18306':
        raise ValueError('Dedicated database must listen on loopback port 18306')
    for name, port in SERVICES.items():
        text = (root / name / 'application.yaml').read_text(encoding='utf-8')
        cfg = yaml.safe_load(text)
        urls = re.findall(r'jdbc:mysql://[^\s\'"]+', text)
        if (state[name + '_port'] != port or cfg['server']['port'] != port
                or cfg['server']['address'] != HOST or len(urls) < 2
                or not all(u.startswith('jdbc:mysql://127.0.0.1:18306/' + state['database'] + '?') for u in urls)
                or cfg['spring']['redis']['port'] != 18379):
            raise ValueError('Unsafe settings for ' + name)
    verify_qa_gateway_routes(urllib.request.build_opener(urllib.request.ProxyHandler({})), state)
    return state


def users(root, state, count):
    """Issue real JWTs before measurement so logins do not inflate document latency."""
    import bcrypt
    sessions = {}
    active = root / 'temporary-sessions.json'
    if active.exists():
        sessions = json.loads(active.read_text())
    if len(sessions) >= count:
        return sessions
    password = secrets.token_urlsafe(32)
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    # This random secret is shared only by these ephemeral test actors in this clone.
    identities = qa_identities(state, [uuid.uuid4().hex for _ in range(count - len(sessions))], 'qal_')
    rows = []
    for key, username, phone in identities:
        fields = [key, 'QA Load ' + key[:10], 'qa', phone, state['frame_id'], '0', username,
                  hashed, '', '', 0, 'Isolated load fixture', '{}']
        rows.append('(' + ','.join(map(literal, fields)) + ')')
    sql(state, 'INSERT INTO `user`(id,name,py,tel,frame,role,`user`,pwd,img,token,expire,data,more) VALUES '
        + ','.join(rows))

    def login(identity):
        key, username, _ = identity
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        token = authenticate_registered_login(state, username, password, opener)
        claims = json.loads(base64.urlsafe_b64decode(token.split('.')[1] + '==='))
        assert claims['id'] == key
        return key, token

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for i in range(0, len(identities), 8):
            start = clock()
            sessions.update(pool.map(login, identities[i:i+8]))
            active.write_text(json.dumps(sessions))
            print('QA identities ready', len(sessions), flush=True)
            time.sleep(max(0, 1.1 - (clock() - start)))
    return sessions


class Refused(Exception):
    pass


def percentile(samples, fraction):
    if not samples:
        return None
    return round(sorted(samples)[max(0, math.ceil(len(samples)*fraction)-1)] * 1000, 1)


class Client:
    def __init__(self, sessions):
        self.sessions = sessions
        self.local = threading.local()
        self.traces = []
        self.connections = []
        self.codes = Counter()

    def call_for(self, actor):
        def call(method, path, body=None):
            if not path.startswith(('/j3-purchase/', '/sale/', '/j2-store/', '/payment-order/', '/fund/receipt/')):
                raise ValueError('Unexpected test endpoint')
            if not hasattr(self.local, 'conn'):
                self.local.conn = http.client.HTTPConnection(HOST, 18001, timeout=16)
                self.connections.append(self.local.conn)
            conn = self.local.conn
            key = re.sub(r'/[0-9a-f]{32}(?=/|$)', '/:id', path.split('?')[0])
            started = clock()
            code = 'network'
            try:
                conn.request(method, path, None if body is None else json.dumps(body).encode(),
                             {'Authorization': 'Bearer ' + self.sessions[actor], 'Content-Type': 'application/json'})
                res = conn.getresponse()
                raw = res.read()
                code = str(res.status)
                if res.status != 200:
                    raise Refused(code)
                data = json.loads(raw)
                if data.get('code') != 10000:
                    code = 'app-' + str(data.get('code'))
                    raise Refused(code)
                return data.get('data')
            except (OSError, http.client.HTTPException):
                conn.close()
                raise
            finally:
                self.traces.append((key, code, clock() - started))
        return call

    def close(self):
        for conn in self.connections:
            conn.close()


def workload(kind, i):
    if kind != 'mix':
        return kind
    return ('purchase-read', 'sale-read', 'stock-read', 'purchase', 'sale-read',
            'purchase-read', 'stock-read', 'sale', 'purchase-read', 'sale-read')[i % 10]

def sample_host():
    """Windows load guard. Keep free memory for normal desktop use."""
    if os.name != 'nt':
        return None
    idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        raise RuntimeError('No CPU metrics')
    mem = (ctypes.c_ulonglong * 8)()
    mem[0] = 64
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
        raise RuntimeError('No memory metrics')
    return idle.value, kernel.value + user.value, mem[2] / 1024 ** 3


def run_stage(kind, count, seconds, state, client, fixtures, totals, stage, period):
    mix = kind == 'mix'
    actors = list(client.sessions)
    barrier = threading.Barrier(count + 1, timeout=25)
    results, resources = [], []
    cancelled = threading.Event()
    client.traces.clear()

    def worker(index):
        barrier.wait()
        nth = 0
        if mix:
            # Stagger initial actions. Each active operator has exactly one signed identity.
            cancelled.wait(period * index / count)
        while clock() < finish and not cancelled.is_set():
            actor = actors[index if mix else (index + count * nth) % len(actors)]
            call = client.call_for(actor)
            task = workload(kind, index + nth)
            started = clock()
            status = 'ok'
            try:
                area = task.split('-')[0]
                if task == 'stock-read':
                    page = call('GET', '/j2-store/batch/list?pageIndex=1&pageSize=20')
                    assert page['total'] >= len(page['rows']) > 0
                elif task.endswith('-read'):
                    MODULES[area].read(fixtures[area], actor, call)
                else:
                    module, context = MODULES[area], fixtures[area]
                    seq = stage * 10000000 + nth * count + index
                    key = module.save(context, actor, seq, call)
                    saved, posted = totals[area]
                    assert key not in saved, 'Duplicate receipt'
                    saved[key] = actor
                    if not task.endswith('-save'):
                        module.post(context, actor, key, call)
                        posted.add(key)
            except Refused as e:
                status = str(e)
                if status != '429':
                    cancelled.set()
            except BaseException:
                cancelled.set()
                raise
            elapsed = clock() - started
            results.append((task, status, elapsed))
            nth += 1
            if mix:
                cancelled.wait(max(0, min(finish - clock(), period)))
            elif status == '429':
                # No hidden retry. Pace the next independent action after a rejected operation.
                cancelled.wait(min(.25, max(0, finish - clock())))

    with concurrent.futures.ThreadPoolExecutor(max_workers=count) as pool:
        jobs = [pool.submit(worker, i) for i in range(count)]
        prev = sample_host()
        start = clock()
        finish = start + seconds
        barrier.wait()
        while True:
            _, pending = concurrent.futures.wait(jobs, timeout=.75)
            now = sample_host()
            if prev and now:
                pct = round(100*(1-(now[0]-prev[0])/max(1,now[1]-prev[1])), 1)
                resources.append((pct, round(now[2], 1)))
                if now[2] < 5 or (len(resources) >= 4 and min(x[0] for x in resources[-4:]) > 85):
                    cancelled.set()
                prev = now
            if not pending:
                break
        duration = clock() - start
        for job in jobs:
            job.result()
    completed = [dt for _, code, dt in results if code == 'ok']
    failed = Counter(code for _, code, _ in results if code != 'ok')
    by_endpoint = defaultdict(list)
    for path, code, dt in client.traces:
        by_endpoint[path, code].append(dt)
    req = {path + ' ' + code: [len(samples), percentile(samples, .95)]
           for (path, code), samples in by_endpoint.items()}
    return dict(scenario=kind, concurrency=count, elapsed=round(duration, 3), stopped=cancelled.is_set(),
                attempted=len(results), ok=len(completed), rejected=dict(failed),
                rate=round(len(completed)/duration, 2), http_rate=round(len(client.traces)/duration, 2),
                p50=percentile(completed, .50), p95=percentile(completed, .95), p99=percentile(completed, .99),
                actions=dict(Counter(t for t,code,_ in results if code=='ok')),
                cpu_avg=round(sum(a for a,_ in resources)/len(resources), 1) if resources else None,
                free_gib=min((b for _,b in resources), default=None), endpoints=req)


def execute(args):
    if not re.fullmatch('[A-Za-z0-9_-]+', args.lab) or not re.fullmatch('[A-Za-z0-9_-]+', args.label):
        raise ValueError('Invalid name')
    root = QA / 'runtime' / args.lab
    state = check_lab(root)
    sessions = users(root, state, args.users)
    scenarios = []
    for item in args.stages:
        name, n, secs = item.split(':')
        if name not in ('purchase', 'sale', 'purchase-save', 'sale-save', 'purchase-read', 'sale-read', 'booking', 'booking-save', 'booking-read', 'mix'):
            raise ValueError('Unexpected scenario')
        if not 1 <= int(n) <= min(len(sessions), 256) or not 1 <= int(secs) <= 180:
            raise ValueError('Exceeds local safety bounds or available sessions')
        scenarios.append((name, int(n), int(secs)))
    if not scenarios:
        return
    out = root / (args.label + '.json')
    if out.exists():
        raise FileExistsError('Choose an unused result label')
    client = Client(sessions)
    metrics, contexts, totals, verified = [], {}, {}, {}
    wanted = {k for k in MODULES if any(n.startswith(k) or (n == 'mix' and k != 'booking') for n, _, _ in scenarios)}
    try:
        for k in sorted(wanted):
            contexts[k] = MODULES[k].setup(state, uuid.uuid4().hex[:10], list(sessions), client.call_for)
            totals[k] = ({}, set())
        for stage, (name, n, seconds) in enumerate(scenarios):
            time.sleep(1.15)
            row = run_stage(name, n, seconds, state, client, contexts, totals, stage, args.think)
            print(name, n, 'ok', row['ok'], 'rate', row['rate'], 'p95', row['p95'],
                  'errors', row['rejected'], 'cpu', row['cpu_avg'], 'stopped', row['stopped'], flush=True)
            metrics.append(row)
            out.write_text(json.dumps(dict(think=args.think, stages=metrics), indent=2))
            if row['stopped']:
                break
    finally:
        client.close()
        for k, ctx in contexts.items():
            verified[k] = MODULES[k].verify(state, ctx, *totals[k])
        print('Reconciled', verified, flush=True)
    out.write_text(json.dumps(dict(think=args.think, stages=metrics, verified=verified), indent=2))
    if len(metrics) != len(scenarios) or any(r['stopped'] for r in metrics):
        raise SystemExit('Stopped early. Check service logs and resource use before continuing.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab', required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--users', type=int, choices=range(1,257), default=1, metavar='1-256')
    parser.add_argument('--think', type=float, default=3.0)
    parser.add_argument('stages', nargs='*', help='Example: mix:25:60 sale:4:15')
    args = parser.parse_args()
    if not 1 <= args.think <= 30:
        parser.error('Mixed-user think time must be between 1 and 30 seconds')
    execute(args)
