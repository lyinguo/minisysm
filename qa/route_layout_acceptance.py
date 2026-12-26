"""Read-only navigation, JSON status and viewport checks on development or built pages.

For production assets set PSI_TEST_BUILD=1 and PSI_QA_BUILD to a build under qa/runtime.
The browser logs in normally on the local development site before switching to the build.
"""
import os
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

import navigation_browser_acceptance as navigation

READ_POSTS = {
    '/api/login/auth-login',
    '/api/sale/order/saleOrdersList',
    '/api/sale/order/stock-plan',
    '/api/j3-purchase/purchase-order/supply/eligible',
    '/api/j3-purchase/purchase-order/supply/catalog',
}


def run():
    if navigation.BUILD and os.environ.get('PSI_QA_BUILD'):
        site = Path(os.environ['PSI_QA_BUILD']).resolve()
        site.relative_to((Path(__file__).resolve().parent / 'runtime').resolve())
        assert (site / 'index.html').is_file()
        navigation.SITE = site
    responses, blocked, faults, overflows = [], [], [], []
    checked = Counter()
    visited = set()

    def guard(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(navigation.ROOT + '/'):
            blocked.append('external resource')
            return route.abort()
        if request.method not in ('GET', 'HEAD') and not (request.method == 'POST' and path in READ_POSTS):
            blocked.append(path)
            return route.abort()
        return route.continue_()

    def collect(response):
        if urlsplit(response.url).path.startswith('/api/'):
            responses.append(response)

    def drain(page):
        # The browser discards old response bodies on a document reload.
        page.wait_for_load_state('networkidle')
        while responses:
            response = responses.pop(0)
            path = urlsplit(response.url).path
            assert response.ok, (path, response.status)
            if 'json' in response.headers.get('content-type', ''):
                payload = response.json()
                if isinstance(payload, dict) and 'code' in payload:
                    assert str(payload['code']) in ('10000', '0', '200'), (path, payload['code'])
                checked['json'] += 1
            else:
                checked['other'] += 1

    def inspect(page, content, path):
        visited.add(path)
        for width in (390, 1280):
            page.set_viewport_size({'width': width, 'height': 845})
            page.wait_for_timeout(360)
            overflow = content.evaluate("""node => Math.max(
                document.documentElement.scrollWidth - innerWidth,
                node.scrollWidth - node.clientWidth)""")
            if overflow > 2:
                overflows.append((path, width, overflow))
        drain(page)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 900}, service_workers='block')
            page.route('**/*', guard)
            page.on('response', collect)
            page.on('console', lambda msg: faults.append('unresolved directive or component')
                    if 'Failed to resolve' in msg.text else None)
            navigation.exercise(page, on_first_visit=inspect, before_build_reload=drain)
            drain(page)
            assert not blocked and not faults and not overflows, (blocked, faults, overflows)
            assert checked['json'] > 0
            print('PASS', len(visited), 'routes at 390 and 1280 px, responses', dict(checked))
        finally:
            browser.close()


if __name__ == '__main__':
    run()
