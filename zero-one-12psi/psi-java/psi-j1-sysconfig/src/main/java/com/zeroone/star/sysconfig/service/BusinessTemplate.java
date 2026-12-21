package com.zeroone.star.sysconfig.service;

import org.apache.poi.ss.usermodel.*;
import java.io.ByteArrayInputStream;
import java.util.Arrays;

/** 模板编码由业务前缀和原始唯一编码组成，取消关联可恢复原码。 */
public enum BusinessTemplate {
    CUSTOMER("customer", "客户编号", "客户名称", "客户类别", "客户等级", "联系人", "联系电话", "联系地址", "开户银行", "银行账号", "纳税号码", "备注"),
    SUPPLIER("supplier", "供应商编号", "供应商名称", "供应商类别", "增值税税率", "联系人", "联系电话", "联系地址", "开户银行", "银行账号", "纳税号码", "备注"),
    PRODUCT("product", "商品名称", "商品编号", "商品型号", "商品类别", "商品品牌", "商品单位", "购货价格", "销货价格", "零售价格", "兑换积分", "商品条码", "商品货位", "库存阈值", "商品类型", "备注信息"),
    WAREHOUSE("warehouse", "仓库编号", "仓库名称", "联系人", "联系电话", "仓库地址", "备注");

    private static final String PREFIX = "psi:import:";
    private final String type;
    private final String[] headers;

    BusinessTemplate(String type, String... headers) {
        this.type = type;
        this.headers = headers;
    }

    public String prefix() {
        return PREFIX + type + ":";
    }

    public static BusinessTemplate find(String type) {
        return Arrays.stream(values()).filter(t -> t.type.equals(type)).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("请选择支持的关联业务"));
    }

    public static BusinessTemplate fromCode(String code) {
        return Arrays.stream(values()).filter(t -> code != null && code.startsWith(t.prefix())).findFirst().orElse(null);
    }

    public static String bind(String code, String type) {
        if (type == null) return code;
        BusinessTemplate current = fromCode(code);
        String base = current == null ? code : code.substring(current.prefix().length());
        String result = "archive".equals(type) ? base : find(type).prefix() + base;
        if (result.length() > 255) throw new IllegalArgumentException("原编码过长，请另存为新模板");
        return result;
    }

    private Workbook open(byte[] bytes) {
        try {
            return WorkbookFactory.create(new ByteArrayInputStream(bytes));
        } catch (Exception e) {
            throw new IllegalArgumentException("无法读取模板，请选择有效的 Excel 文件");
        }
    }

    public void validate(byte[] bytes) {
        if (bytes == null || bytes.length == 0) throw new IllegalArgumentException("原文件不可用，请更换模板文件");
        if (bytes.length > 5 * 1024 * 1024) throw new IllegalArgumentException("模板不能超过 5 MiB");
        try (Workbook book = open(bytes)) {
            if (book.getNumberOfSheets() == 0) throw new IllegalArgumentException("文件中没有工作表");
            Sheet data = book.getSheetAt(0);
            Row first = data.getRow(0);
            if (first == null || first.getLastCellNum() != headers.length) {
                throw new IllegalArgumentException("列数与关联业务不一致，请下载标准模板");
            }
            for (int i = 0; i < headers.length; i++) {
                Cell cell = first.getCell(i);
                if (cell == null || cell.getCellType() != CellType.STRING || !headers[i].equals(cell.getStringCellValue())) {
                    throw new IllegalArgumentException("第 " + (i + 1) + " 列应为“" + headers[i] + "”，请检查关联业务和列顺序");
                }
            }
            for (Row row : data) {
                if (row.getRowNum() == 0) continue;
                for (Cell cell : row) {
                    if (cell.getCellType() != CellType.BLANK &&
                            !(cell.getCellType() == CellType.STRING && cell.getStringCellValue().trim().isEmpty())) {
                        throw new IllegalArgumentException("模板首表只能包含表头，示例请放在第二张表");
                    }
                }
            }
        } catch (java.io.IOException e) {
            throw new IllegalArgumentException("无法读取模板，请更换文件");
        }
    }
}
