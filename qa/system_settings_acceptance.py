"""Verify persisted configuration and downstream forms through the QA C1 and basic services."""
import json
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from acceptance import Suite, read_state, sql, literal
from master_number_acceptance import login, ROOT


def exercise(page, suite, goods):
    problems = login(page, suite)
    def sale_lookup(route):
        req = route.request
        if req.method != 'GET':
            return route.abort()
        route.fulfill(json=suite.request('GET', req.url[len(ROOT + '/api'):], service='sale'))
    page.route('**/api/sale/**', sale_lookup)
    settings = page.locator('.settings-page')
    def open_settings():
        page.goto(ROOT + '/system-settings', wait_until='domcontentloaded')
        settings.locator('.editor').wait_for()
    def select(title):
        settings.locator('nav button').filter(has_text=title).first.click()
        expect(settings.locator('h2')).to_have_text(title)
    def save(title, key):
        settings.get_by_role('button', name='保存' + title, exact=True).click()
        with page.expect_response('**/sys/put-msg') as saved:
            page.get_by_role('button', name='确认保存', exact=True).click()
        assert [v['name'] for v in saved.value.request.post_data_json] == [key]
        result = saved.value.json()
        assert result['code'] == 10000, (title, result)
        expect(settings.locator('footer')).to_contain_text('已保存')
        return json.loads(sql(suite.state, "SELECT info FROM sys WHERE name=" + literal(key)))

    open_settings()
    for width in (1440, 1024, 390):
        page.set_viewport_size({'width': width, 'height': 900})
        assert settings.evaluate('el => el.scrollWidth <= el.clientWidth + 1'), width
    page.set_viewport_size({'width': 1440, 'height': 900})
    select('功能参数')
    expect(settings.locator('footer')).to_have_count(0)
    expect(settings.locator('.el-switch.is-disabled').first).to_be_visible()
    print('PASS responsive settings, read-only rules')
    key = uuid4().hex[:6]
    for label, field, path, target in [
            ('客户类别', 'crCategory', 'customer', '客户类别'), ('客户等级', 'crGrade', 'customer', '客户等级'),
            ('供应商类别', 'srCategory', 'supplier', '供应商类别'),
            ('商品品牌', 'brand', 'product', '商品品牌'), ('计量单位', 'unit', 'product', '商品单位')]:
        select(label)
        value = label + key
        entry = settings.locator('.entry input')
        entry.fill(value)
        entry.press('Enter')
        item = settings.locator('.choice').filter(has_text=value)
        expect(item).to_be_visible()
        if field == 'crCategory':
            item.get_by_text('改名').click()
            entry.fill(value + '改')
            entry.press('Enter')
            item.get_by_text('移除').click()
            expect(settings.get_by_text('撤销修改')).to_be_disabled()
            entry.fill('待撤销')
            settings.get_by_text('撤销修改').click()
            expect(item).to_have_count(0)
            entry.fill(value)
        assert value in save(label, field)
        settings.locator('.heading button').click()
        page.wait_for_url(ROOT + '/' + path + '-manage')
        page.get_by_role('button', name='新增', exact=True).first.click()
        dialog = page.locator('.el-dialog:visible')
        dialog.locator('.form-item, .el-form-item').filter(has_text=target).locator('.el-select').first.click()
        option = page.locator('.el-select-dropdown__item:visible').filter(has_text=value)
        option.first.click()
        expect(dialog).to_contain_text(value)
        print('PASS saved and selectable', field, path)
        open_settings()
    select('物流公司')
    settings.get_by_placeholder('物流公司名称').fill('物流' + key)
    settings.get_by_placeholder('查询代码', exact=False).fill('qa' + key)
    assert any(c['key'] == 'qa' + key for c in save('物流公司', 'logistics'))
    settings.locator('.heading button').click()
    page.wait_for_url(ROOT + '/sales-order')
    # An empty sale has no shipping information. Add a real item without saving a document.
    page.locator('.sales-issue').get_by_role('button', name='添加商品', exact=True).click()
    picker = page.locator('.sale-picker:visible')
    field = picker.get_by_placeholder('名称 / 编号 / 条码')
    field.fill(goods)
    field.press('Enter')
    picker.locator('.sale-product').filter(has_text=goods).click()
    picker.get_by_text('加入销售单（1）').click()
    expect(page.locator('.sale-lines')).to_contain_text(goods)
    page.locator('.logistics .carrier').first.click()
    expect(page.locator('.el-dropdown-menu:visible')).to_contain_text('物流' + key)
    print('PASS sales document carrier dropdown')
    open_settings()
    select('名称与公告')
    settings.locator('textarea').fill('公告' + key)
    assert save('名称与公告', 'notice') == '公告' + key
    settings.locator('.heading button').click()
    page.locator('.welcome').get_by_role('button', name='公告', exact=True).click()
    expect(page.locator('.company-notice')).to_contain_text('公告' + key)
    assert not problems, problems
    print('PASS dashboard notice')


def run():
    suite = Suite(read_state())
    state = suite.state
    assert state['c1_port'] == 18091
    original = suite.success('GET', '/sys/get-msg')
    existing = {row['name'] for row in original}
    fixtures = dict(crCategory=['零售'], crGrade=['普通'], srCategory=['常规'], unit=[], brand=[],
                    fun=dict(examine=True), notice='', name='QA', company='QA', icp='',
                    logistics=[dict(key='auto', name='自动识别', enable=True)])
    created = []
    product = uuid4().hex
    goods = 'QA-Carrier-' + product[:10]
    try:
        for key, value in fixtures.items():
            if key not in existing:
                identifier = uuid4().hex
                fields = [identifier, key, json.dumps(value, ensure_ascii=False), key]
                sql(state, 'INSERT INTO sys(id,name,info,data) VALUES (' + ','.join(map(literal, fields)) + ')')
                created.append(identifier)
        # The integrity trigger permanently protects even QA rule rows. Keep that fixture as the baseline.
        if 'fun' not in existing:
            rule = next(r for r in suite.success('GET', '/sys/get-msg') if r['name'] == 'fun')
            created.remove(rule['id'])
            original.append(rule)
        assert set(created).issubset({row['id'] for row in suite.success('GET', '/sys/get-msg')})
        sql(state, 'INSERT INTO goods(id,name,py,number,category,unit,buy,sell,stock,type,more) VALUES(' +
            ','.join(literal(x) for x in (product, goods, 'qa', goods, '0', 'unit', 10, 25, 0, 0, '{}')) + ')')
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                exercise(browser.new_page(viewport={'width': 1440, 'height': 900}), suite, goods)
            finally:
                browser.close()
    finally:
        sql(state, 'DELETE FROM goods WHERE id=' + literal(product))
        if created:
            sql(state, 'DELETE FROM sys WHERE id IN (' + ','.join(map(literal, created)) + ')')
        current = {r['id']: r for r in suite.success('GET', '/sys/get-msg')}
        restore = [r for r in original if current.get(r['id']) != r]
        if restore:
            suite.success('PUT', '/sys/put-msg', restore)
        assert {r['id']: r for r in suite.success('GET', '/sys/get-msg')} == {r['id']: r for r in original}
        print('PASS restored isolated settings')


if __name__ == '__main__':
    run()
