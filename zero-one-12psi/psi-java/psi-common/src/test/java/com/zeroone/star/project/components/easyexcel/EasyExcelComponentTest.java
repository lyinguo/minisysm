package com.zeroone.star.project.components.easyexcel;

import com.alibaba.excel.annotation.ExcelProperty;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.usermodel.WorkbookFactory;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.Collections;

import static org.junit.jupiter.api.Assertions.assertEquals;

class EasyExcelComponentTest {
    public static class Row {
        @ExcelProperty("单据编号")
        private String number;
        public String getNumber() { return number; }
        public void setNumber(String number) { this.number = number; }
    }

    @Test
    void emptyAndFullPagesAlwaysProduceReadableSheets() throws Exception {
        for (int count : new int[]{0, 1, 5000, 5001}) {
            Row row = new Row();
            row.setNumber("A1");
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            new EasyExcelComponent().export("明细", out, Row.class, Collections.nCopies(count, row));
            try (Workbook book = WorkbookFactory.create(new ByteArrayInputStream(out.toByteArray()))) {
                assertEquals(count > 5000 ? 2 : 1, book.getNumberOfSheets());
                int rows = 0;
                for (int i = 0; i < book.getNumberOfSheets(); i++) {
                    assertEquals("单据编号", book.getSheetAt(i).getRow(0).getCell(0).getStringCellValue());
                    rows += book.getSheetAt(i).getLastRowNum();
                }
                assertEquals(count, rows);
            }
        }
    }
}
