package com.zeroone.star.project.components.easyexcel;

import com.alibaba.excel.EasyExcel;
import com.alibaba.excel.ExcelWriter;
import com.alibaba.excel.write.builder.ExcelWriterBuilder;
import com.alibaba.excel.write.handler.WorkbookWriteHandler;
import com.alibaba.excel.write.handler.context.WorkbookWriteHandlerContext;
import com.alibaba.excel.write.metadata.WriteSheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.streaming.SXSSFWorkbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.apache.xmlbeans.XmlCursor;
import org.openxmlformats.schemas.spreadsheetml.x2006.main.CTStylesheet;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.io.OutputStream;
import java.util.List;

/**
 * <p>
 * 描述：EasyExcel操作组件
 * </p>
 * @author 阿伟学长
 * @version 1.0.0
 */
@Component
public class EasyExcelComponent {
    /**
     * 定义每个页签存储的数据量
     */
    private static final int MAX_COUNT_PER_SHEET = 5000;

    public ExcelWriterBuilder writer(OutputStream out, Class<?> type) {
        return EasyExcel.write(out, type).registerWriteHandler(new WorkbookWriteHandler() {
            @Override
            public void afterWorkbookCreate(WorkbookWriteHandlerContext context) {
                Workbook book = context.getWriteWorkbookHolder().getWorkbook();
                if (book instanceof SXSSFWorkbook) {
                    book = ((SXSSFWorkbook) book).getXSSFWorkbook();
                }
                if (book instanceof XSSFWorkbook) {
                    addNormalStyle(((XSSFWorkbook) book).getStylesSource().getCTStylesheet());
                }
            }
        });
    }

    private static void addNormalStyle(CTStylesheet styles) {
        if (styles.isSetCellStyles()) return;
        // POI creates the base format at index 0. Its bundled schemas omit the
        // CTCellStyle class, so add only the missing name via the XMLBeans cursor.
        XmlCursor cursor = styles.newCursor();
        try {
            String namespace = cursor.getName().getNamespaceURI();
            cursor.toEndToken();
            cursor.beginElement("cellStyles", namespace);
            cursor.insertAttributeWithValue("count", "1");
            cursor.beginElement("cellStyle", namespace);
            cursor.insertAttributeWithValue("name", "Normal");
            cursor.insertAttributeWithValue("xfId", "0");
            cursor.insertAttributeWithValue("builtinId", "0");
        } finally {
            cursor.dispose();
        }
    }

    /**
     * 生成 Excel
     * @param path      Excel 存储路径
     * @param sheetName sheet名称
     * @param clazz     存储的数据类型
     * @param dataList  存储数据集合
     * @param <T>       生成元素实体类类型
     */
    public <T> void generateExcel(String path, String sheetName, Class<T> clazz, List<T> dataList) {
        EasyExcel.write(path, clazz).sheet(sheetName).doWrite(dataList);
    }

    /**
     * 解析Excel
     * @param path  解析的Excel的路径
     * @param clazz 存储的数据类型
     * @param <T>   解析元素实体类类型
     * @return 解析后的数据集合
     */
    public <T> List<T> parseExcel(String path, Class<T> clazz) {
        ExcelReadListener<T> listener = new ExcelReadListener<>();
        //sheet()方法表示读取所有的sheet
        //doRead() 表示表示执行读取动作
        EasyExcel.read(path, clazz, listener).sheet().doRead();
        return listener.getDataList();
    }

    /**
     * 导出到输出流
     * @param sheetName sheet名称
     * @param os        输出流
     * @param clazz     导出数据类型
     * @param dataList  导出的数据集
     * @param <T>       生成元素实体类类型
     * @throws IOException IO异常
     */
    public <T> void export(String sheetName, OutputStream os, Class<T> clazz, List<T> dataList) throws IOException {
        ExcelWriter writer = writer(os, clazz).build();
        // 没有匹配记录时也写一张带表头的工作表，避免生成无法打开的空工作簿。
        int sheetCount = dataList.isEmpty() ? 1 : (dataList.size() - 1) / MAX_COUNT_PER_SHEET + 1;
        //循环构建分页
        for (int i = 0; i < sheetCount; i++) {
            //创建一个页签
            WriteSheet sheet = new WriteSheet();
            sheet.setSheetNo(i);
            sheet.setSheetName(sheetName + (i + 1));
            //设置数据起始位置
            int start = i * MAX_COUNT_PER_SHEET;
            int end = (i + 1) * MAX_COUNT_PER_SHEET;
            end = Math.min(end, dataList.size());
            //写入数据到页签
            writer.write(dataList.subList(start, end), sheet);
        }
        writer.finish();
        os.close();
    }
}
