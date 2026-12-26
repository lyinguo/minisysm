"""Read report exports by Excel column address, preserving omitted numeric cells."""
from xml.etree import ElementTree as ET


def read_report_rows(workbook):
    strings = []
    if 'xl/sharedStrings.xml' in workbook.namelist():
        strings = [''.join(si.itertext()) for si in ET.fromstring(workbook.read('xl/sharedStrings.xml'))]

    def cell_text(cell):
        value = cell.findtext('{*}v')
        if cell.get('t') == 's':
            return strings[int(value)]
        return value if value is not None else ''.join(cell.itertext())

    sheet = ET.fromstring(workbook.read('xl/worksheets/sheet1.xml'))
    rows = [{c.get('r').rstrip('0123456789'): cell_text(c) for c in row.findall('{*}c')}
            for row in sheet.findall('.//{*}row')]
    assert rows, 'Missing report headers'
    columns = {title: key for key, title in rows[0].items()}
    return columns, rows[1:]
