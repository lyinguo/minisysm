"""Exercise personnel numbers through C1, MySQL and the staff management form."""
import re
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from openpyxl import load_workbook
from acceptance import Suite, read_state, sql, literal
from master_number_acceptance import login, ROOT


def concurrent(suite):
    frame = sql(suite.state, 'SELECT id FROM frame LIMIT 1')
    def create(index, **overrides):
        payload = dict(name='QA' + uuid4().hex[:10], frame=frame, sex='男')
        return suite.request('POST', '/personnel/add', dict(payload, **overrides))
    with ThreadPoolExecutor(max_workers=4) as workers:
        results = list(workers.map(create, range(4)))
    assert all(row['code'] == 10000 and row['data'] for row in results), results
    ids = ','.join(literal(row['data']) for row in results)
    codes = sql(suite.state, f'SELECT number FROM people WHERE id IN ({ids}) ORDER BY number').splitlines()
    assert len(set(codes)) == 4 and all(re.fullmatch(r'RY\d{8}-\d{6}', n) for n in codes)
    assert int(codes[-1][-6:]) - int(codes[0][-6:]) == 3
    counter = "SELECT last_issued FROM psi_customer_number_sequence WHERE sequence_key='people'"
    before = sql(suite.state, counter)
    assert create(5, number=codes[0])['code'] != 10000
    assert create(6, frame=uuid4().hex)['code'] != 10000
    assert sql(suite.state, counter) == before
    print('PASS concurrent staff IDs, invalid department and duplicate rejection')


def exercise(page, suite):
    errors = login(page, suite)
    page.goto(ROOT + '/staff-manage', wait_until='domcontentloaded')
    grid = page.locator('.people-manage')
    grid.get_by_role('button', name='新增', exact=True).click()
    name = 'QA' + uuid4().hex[:8]
    dialog = page.locator('.el-dialog:visible')
    expect(dialog).to_contain_text('保存后自动生成')
    dialog.get_by_placeholder('请输入人员名称').fill(name)
    dialog.locator('.el-select').first.click()
    page.locator('.el-select-dropdown__item:visible').first.click()
    dialog.get_by_placeholder('请输入联系电话').fill('13800000000')
    with page.expect_response('**/personnel/add') as event:
        dialog.get_by_role('button', name='保存', exact=True).click()
    result = event.value.json()
    form = event.value.request.post_data_json
    assert result['code'] == 10000 and 'number' not in form, result
    condition = ' WHERE id=' + literal(result['data']) + ' AND frame=' + literal(form['frame'])
    code = sql(suite.state, 'SELECT number FROM people' + condition + ' AND sex=0')
    assert re.fullmatch(r'RY\d{8}-\d{6}', code)
    dialog.wait_for(state='hidden')
    query = grid.get_by_role('search').get_by_placeholder('请输入人员编号', exact=True)
    query.fill(code)
    query.press('Enter')
    row = grid.locator('.el-table__row').filter(has_text=code)
    row.get_by_role('button', name='编辑').click()
    expect(dialog).to_contain_text(code)
    dialog.get_by_placeholder('请输入人员名称').fill(name + 'B')
    with page.expect_response('**/personnel/modify-per') as update:
        dialog.get_by_role('button', name='保存', exact=True).click()
    assert update.value.json()['code'] == 10000
    assert sql(suite.state, 'SELECT number FROM people' + condition + ' AND name=' + literal(name+'B')) == code
    print('PASS staff form, phone, organization, code search, edit without renumbering')
    dialog.wait_for(state='hidden')
    grid.get_by_role('button', name='批量', exact=True).click()
    with page.expect_download() as file:
        dialog.get_by_text('下载模板').click()
    book = load_workbook(BytesIO(file.value.path().read_bytes()))
    sheet = book['people']
    assert sheet.max_column == 8 and sheet.max_row == 1
    org = sql(suite.state, "SELECT name FROM frame WHERE name<>'' GROUP BY name HAVING COUNT(*)=1 LIMIT 1")
    assert org and form['frame'] in {row[1] for row in book['组织对照'].values}
    sheet.append([name+'C', None, org, '男'])
    sheet.append([name+'D', name, form['frame'], '女'])
    buf = BytesIO()
    book.save(buf)
    with page.expect_response('**/personnel/import') as uploaded:
        dialog.locator('input[type=file]').set_input_files(dict(name='staff.xlsx',
            mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer=buf.getvalue()))
    report = uploaded.value.json()
    assert report['code'] == 10000 and report['data']['success'] == 2, report
    for suffix, pattern in [('C', r'RY\d{8}-\d{6}'), ('D', name)]:
        saved = sql(suite.state, 'SELECT number FROM people WHERE name=' + literal(name+suffix))
        assert re.fullmatch(pattern, saved)
    assert sql(suite.state, 'SELECT frame FROM people WHERE name=' + literal(name+'D')) == form['frame']
    assert not errors, errors
    print('PASS downloaded workbook, blank and supplied codes preserved in MySQL')


if __name__ == '__main__':
    suite = Suite(read_state())
    concurrent(suite)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            exercise(browser.new_page(viewport={'width': 1440, 'height': 900}), suite)
        finally:
            browser.close()
