package com.zeroone.star.project.dto.j5.fundreport;


import io.swagger.annotations.ApiModel;
import io.swagger.annotations.ApiModelProperty;
import com.alibaba.excel.annotation.ExcelProperty;
import lombok.Data;

import java.math.BigDecimal;

@Data
@ApiModel("供应商对账表-明细项数据对象")
public class SupplierStatementDetailDTO {

    @ApiModelProperty(value = "商品名(所属商品)",example = "商品a")
    @ExcelProperty("商品名称")
    private String goods;

    @ApiModelProperty(value = "单价",example = "12345678.1234")
    @ExcelProperty("单价")
    private BigDecimal price ;

    @ApiModelProperty(value = "数量",example = "12345678.1234")
    @ExcelProperty("数量")
    private BigDecimal nums;

    @ExcelProperty("单据编号")
    private String number;
    @ExcelProperty("属性")
    private String attr;
    @ExcelProperty("单位")
    private String unit;
    @ExcelProperty("折扣额")
    private BigDecimal dsc;
    @ExcelProperty("未税金额")
    private BigDecimal total;
    @ExcelProperty("税额")
    private BigDecimal tat;
    @ExcelProperty("价税合计")
    private BigDecimal tpt;
}
