"""Read-only checks against the configured local workspace. No settlement writes."""
from io import BytesIO
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from openpyxl import load_workbook
from playwright.sync_api import sync_playwright, expect
from navigation_browser_acceptance import ROOT, sign_in


def run():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1400,'height':930})
        page.set_default_timeout(16000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(e.name))

        def only_reads(route):
            req=route.request
            path=urlsplit(req.url).path
            if req.url.startswith(ROOT+'/') and (req.method in ('GET','HEAD')
                    or (req.method=='POST' and path=='/api/login/auth-login')):
                return route.continue_()
            if req.method not in ('GET','HEAD'):
                errors.append((req.method,path))
            return route.abort()

        page.route('**/*',only_reads)
        page.goto(ROOT+'/login',wait_until='domcontentloaded')
        sign_in(page)
        page.locator('.dashboard-section-heading').first.wait_for()
        desk=page.locator('.settlement-paths:visible')
        for action,destination,endpoint in [('去收款单','receipt-order','/fund/receipt/documents'),
                                            ('去付款单','payment-order','/payment-order/documents')]:
            page.goto(ROOT+'/writeoff-order',wait_until='domcontentloaded')
            with page.expect_response('**/api'+endpoint+'*') as result:
                desk.get_by_text(action,exact=True).click()
            assert result.value.json()['code']==10000 and page.url.endswith('/'+destination)
        print('PASS settlement links open actual receipt/payment lists without posting')
        endpoint='**/verification-sheet/list/bill-written*'
        page.goto(ROOT+'/writeoff-order',wait_until='domcontentloaded')
        with page.expect_response(endpoint) as first:
            desk.get_by_text('查核销记录',exact=True).click()
        assert page.url.endswith('/writeoff-order-report')
        assert set(parse_qs(urlsplit(first.value.url).query))=={'pageIndex','pageSize'}
        data=first.value.json()['data']
        rows=data['rows']
        report=page.locator('.writeoff-report:visible')
        table=report.locator('.el-table__row')
        expect(table).to_have_count(len(rows))
        assert not report.get_by_text('删除',exact=True).count()
        if rows:
            for i,row in enumerate(rows):
                expect(table.nth(i)).to_contain_text(row['number'])
            table.first.get_by_text(rows[0]['number'],exact=True).click()
            dialog=page.locator('.document-panel.writeoff-detail:visible')
            expect(dialog).to_be_visible()
            expect(report).to_be_hidden()
            expect(page.locator('.sidebar-menu')).to_be_visible()
            expect(dialog).to_contain_text('只读')
            expect(dialog).to_contain_text(rows[0]['number'])
            expect(dialog.locator('input,textarea')).to_have_count(0)
            dialog.get_by_role('button',name='关闭',exact=True).click()
            expect(report).to_be_visible()
            expect(table.first).to_contain_text(rows[0]['number'])
            assert page.url.endswith('/writeoff-order-report')
            with page.expect_download() as file:
                report.get_by_text('导出本页',exact=True).click()
            book=load_workbook(BytesIO(file.value.path().read_bytes()),read_only=True)
            lines=list(book.active.values)[1:]
            assert len(lines)==len(rows)
            for line,row in zip(lines,rows):
                assert line[0]==row['number'] and Decimal(str(line[5]))==Decimal(str(row['money']))
            book.close()
            file.value.delete()
            print('PASS read-only details and exported document numbers and amounts:',len(lines))
        keyword=report.locator('.quick-lookup input')
        keyword.fill('QA'+uuid4().hex[:18])
        with page.expect_response(endpoint) as blank:
            keyword.press('Enter')
        assert blank.value.json()['data']['total']==0
        expect(table).to_have_count(0)
        with page.expect_response(endpoint):
            report.get_by_text('重置',exact=True).click()
        expect(table).to_have_count(len(rows))
        report.get_by_text('更多筛选',exact=True).click()
        report.locator('.conditions .el-select').first.click()
        page.locator('.el-select-dropdown__item:visible').filter(has_text='未审核').first.click()
        with page.expect_response(endpoint) as statuses:
            report.get_by_text('应用筛选',exact=True).click()
        assert parse_qs(urlsplit(statuses.value.url).query)['examine']==['0']
        pending=statuses.value.json()['data']['rows']
        assert all(str(r['examine']) in ('未审核','0') for r in pending)
        page.set_viewport_size({'width':390,'height':844})
        with page.expect_response(endpoint) as reset:
            report.get_by_text('重置',exact=True).click()
        assert 'examine' not in parse_qs(urlsplit(reset.value.url).query)
        expect(table).to_have_count(len(rows))
        assert not errors,errors
        print('PASS empty result, unapproved flag, reset on phone and zero write requests')
        browser.close()


if __name__=='__main__':
    run()
