"""Exercise the actual QA gateway with a loopback fault-injection upstream.

Requires the normal isolated login gateway (18001), OAuth, Login and QA Redis.
Start a second QA gateway on 18901 with all routes pointing to 127.0.0.1:18902,
using StripPrefix=1 for /j3-purchase/** and /j2-store/** before the catch-all.
Run this script on its own. Only disposable QA identities use the database.
"""
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import socket
import threading
import time
from urllib.parse import urlsplit

from acceptance import authenticate_isolated, literal, read_state, sql


HOST = '127.0.0.1'
GATEWAY = 18901
UPSTREAM = 18902
PURCHASE = '/purchase-order/audit'
SALE = '/sale/form/examine'
PAYMENT = '/payment-order/settle'
STOCK = '/j2-store/transfer/documents/audit'
REPORT = '/j5-reportmanagement/sales-profit'


class FaultHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def handle_request(self):
        length = int(self.headers.get('Content-Length', '0'))
        body = self.rfile.read(length)
        status = self.server.outcome
        self.server.requests.append((self.command, urlsplit(self.path).path, body))
        if status == 'hold':
            self.server.release.wait(timeout=10)
            status = 200
        if status == 'drop':
            # Simulate a service going away after receiving the entire POST body.
            self.close_connection = True
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        code = 10000 if status == 200 else 9995 if status == 'validation' else status
        payload = json.dumps(dict(code=code, message='isolated upstream', data=None)).encode()
        self.send_response(200 if status == 'validation' else status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        try:
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Deadline tests deliberately cancel the in-flight upstream request.
            self.close_connection = True

    do_GET = do_POST = do_PUT = handle_request


@contextmanager
def isolated_actor(state):
    _, token, claims = authenticate_isolated(state, registered=True)
    identifier = claims['id']
    if not re.fullmatch('[a-f0-9]{32}', identifier):
        raise RuntimeError('Unexpected isolated test identity')
    try:
        yield token
    finally:
        login = HTTPConnection(HOST, 18001, timeout=10)
        try:
            login.request('GET', '/login/logout', headers={'Authorization': 'Bearer ' + token})
            reply = login.getresponse()
            assert reply.status == 200 and json.load(reply)['code'] == 10000, 'QA logout failed'
        finally:
            login.close()
            # Match the exact actor and random login from authenticate_isolated.
            sql(state, 'DELETE FROM `user` WHERE id=' + literal(identifier) +
                ' AND `user`=' + literal('qa_admin_' + identifier[:16]) +
                ' AND data=' + literal('Explicit isolated administrator fixture'))


def verify_routes(client):
    client.request('GET', '/actuator/gateway/routes')
    response = client.getresponse()
    if response.status != 200:
        raise RuntimeError('Cannot verify the isolated gateway routes')
    routes = json.load(response)
    target = f'http://{HOST}:{UPSTREAM}'
    if not routes or any(route.get('uri') != target for route in routes):
        raise RuntimeError('Every test gateway route must use only the loopback test server')


class Checks:
    def __init__(self, client, upstream, actor, other):
        self.client = client
        self.upstream = upstream
        self.actor = actor
        self.other = other

    def request(self, method, path, expected=200, *, outcome=200, forwarded=True, actor=None):
        self.upstream.outcome = outcome
        before = len(self.upstream.requests)
        headers = {'Authorization': 'Bearer ' + (actor or self.actor)}
        body = b'{}' if method in ('POST', 'PUT') else b''
        if body:
            headers.update({'Content-Type': 'application/json', 'Content-Length': str(len(body))})
        self.client.request(method, path, body=body, headers=headers)
        response = self.client.getresponse()
        raw = response.read()
        actual = self.upstream.requests[before:]
        if outcome == 'drop':
            self.client.close()
        assert response.status == expected, (method, path, 'expected', expected, 'got', response.status)
        normalized = re.sub('^/(j3-purchase|j2-store)/', '/', path)
        assert actual == ([(method, normalized, body)] if forwarded else []), (
            path, 'expected forwarded calls', int(forwarded), 'got', len(actual))
        assert 'application/json' in response.getheader('Content-Type', ''), (path, 'not JSON')
        result = json.loads(raw)
        if expected in (429, 503):
            assert result['code'] == expected and result.get('message') and result.get('data') is None
            if expected == 429:
                assert int(response.getheader('Retry-After', '0')) > 0
        else:
            code = 9995 if outcome == 'validation' else 10000 if expected == 200 else expected
            assert result['code'] == code and result['message'] == 'isolated upstream'

    def limits(self):
        # Warm up the client, JWT handling and upstream before measuring short bursts.
        self.request('PUT', PURCHASE)
        for method, path, limit in [('PUT', PURCHASE, 4), ('POST', SALE, 4),
                                    ('POST', PAYMENT, 4), ('POST', STOCK, 4),
                                    ('GET', REPORT + '/export', 2), ('POST', '/goods/import', 2)]:
            # Let prior rate windows expire and leave ample room in a wall-clock second.
            time.sleep(1.2)
            offset = time.time() % 1
            if offset > .5:
                time.sleep(1.05 - offset)
            for index in range(limit):
                alias = '/j3-purchase' + path if path == PURCHASE and index % 2 else path
                self.request(method, alias)
            self.request(method, path, 429, forwarded=False)
            self.request(method, path, actor=self.other)
            if path == STOCK:
                self.request('POST', '/transfer/report-documents/swap/other/audit', 429, forwarded=False)
                self.request('POST', '/verify/documents/other/audit')
                self.request('POST', '/transfer/report-documents/entry/other/audit')
            if path == PURCHASE:
                for independent in ('/purchase-order/receive', '/purchase-note/verification',
                                    '/purchase-note/audit', SALE, PAYMENT, STOCK):
                    self.request('POST', independent)
            print('PASS', method, path, limit, 'per actor, 429 before forwarding, other actor allowed', flush=True)

        for _ in range(3):
            self.request('POST', '/payment-order/import-preview')
        self.request('POST', '/payment-order/addmore')
        print('PASS payment preview leaves import confirmation available', flush=True)

    def breaker(self):
        time.sleep(1.2)
        for _ in range(6):
            self.request('GET', REPORT, 500, outcome=500)
        self.request('GET', REPORT, 503, forwarded=False)
        self.request('POST', PAYMENT)
        self.request('GET', REPORT, 503, forwarded=False, actor=self.other)
        print('PASS six upstream failures open the report circuit, payment still available', flush=True)
        time.sleep(10.3)
        self.request('GET', REPORT)
        self.request('GET', REPORT)
        for outcome in (400, 'validation'):
            time.sleep(1.2)
            for _ in range(6):
                self.request('GET', REPORT, 400 if outcome == 400 else 200, outcome=outcome)
            self.request('GET', REPORT)
        print('PASS recovery, HTTP 400 and business validation are not dependency failures', flush=True)

    def dashboard(self):
        panel = '/homepage/query-data-statistics'
        before = len(self.upstream.requests)
        self.upstream.outcome = 'hold'
        self.upstream.release.clear()
        clients = []
        try:
            # Admit requests one by one so the check measures pending work, not a race at the threshold.
            for i in range(12):
                client = HTTPConnection(HOST, GATEWAY, timeout=8)
                clients.append(client)
                client.request('GET', panel, headers={'Authorization': 'Bearer ' + self.actor})
                deadline = time.monotonic() + 2
                while len(self.upstream.requests) < before + i + 1:
                    if time.monotonic() > deadline:
                        raise AssertionError('Panel did not reach isolated upstream')
                    time.sleep(.005)
            self.request('GET', panel, 429, forwarded=False, actor=self.other)
            self.request('GET', '/homepage/query-overview-sales')
            self.upstream.release.set()
            for client in clients:
                response = client.getresponse()
                assert response.status == 200 and json.load(response)['code'] == 10000
        finally:
            self.upstream.release.set()
            for client in clients:
                client.close()
        self.request('GET', panel)
        print('PASS 12 pending KPI calls, 13th limited across accounts, trends and recovery OK', flush=True)
        self.upstream.release.clear()
        try:
            started = time.monotonic()
            self.request('GET', panel, 503, outcome='hold')
            assert 5.8 <= time.monotonic() - started < 9, 'Dashboard deadline not applied'
        finally:
            self.upstream.release.set()
        self.request('GET', panel)
        print('PASS missing KPI returns 503 after six seconds, next request succeeds', flush=True)

    def dropped_write(self):
        time.sleep(1.2)
        before = len(self.upstream.requests)
        self.request('POST', PAYMENT, 503, outcome='drop')
        time.sleep(.5)
        assert len(self.upstream.requests) == before + 1, 'Write replay after a lost response'
        print('PASS upstream lost after accepting a POST, one attempt, explicit 503', flush=True)


def run():
    state = read_state()
    if (state.get('gateway_port'), state.get('login_port'), state.get('oauth_port')) != (18001, 18003, 18002):
        raise RuntimeError('Dedicated QA authentication services required')
    client = HTTPConnection(HOST, GATEWAY, timeout=12)
    with ThreadingHTTPServer((HOST, UPSTREAM), FaultHandler) as upstream:
        upstream.requests = []
        upstream.release = threading.Event()
        worker = threading.Thread(target=upstream.serve_forever, daemon=True)
        worker.start()
        try:
            verify_routes(client)
            with isolated_actor(state) as actor, isolated_actor(state) as other:
                checks = Checks(client, upstream, actor, other)
                checks.limits()
                checks.breaker()
                checks.dropped_write()
                checks.dashboard()
        finally:
            client.close()
            upstream.shutdown()
            worker.join(timeout=5)


if __name__ == '__main__':
    run()
