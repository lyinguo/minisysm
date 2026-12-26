package com.zeroone.star.project.dto.j5.fundreport;


import io.swagger.annotations.ApiModel;
import io.swagger.annotations.ApiModelProperty;
import com.alibaba.excel.annotation.ExcelProperty;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/**
 * 客户对账表导出主表，不含明细表信息
 *
 * @author toexpl
 * @since 2025/10/30
 */

@Data
@ApiModel("客户对账单主表导出DTO")
public class CustomerStatementMainExportDTO {
    @ApiModelProperty(value = "单据类型",example = "销售单")
    @ExcelProperty("单据类型")
    private String tableType;

    @ApiModelProperty(value = "所属组织",example = "公司")
    @ExcelProperty("所属组织")
    private String frame;

    @ApiModelProperty(value = "单据时间",example = "yyyy-MM-dd HH:mm:ss")
    @ExcelProperty("单据时间")
    private LocalDateTime time;

    @ApiModelProperty(value = "单据编号",example = "1")
    @ExcelProperty("单据编号")
    private String number;

    @ApiModelProperty(value = "单据金额",example = "123456789012.1234")
    @ExcelProperty("单据金额")
    private BigDecimal total;

    @ApiModelProperty(value = "优惠金额",example = "123456789012.1234")
    @ExcelProperty("优惠金额")
    private BigDecimal discountAmount;

    @ApiModelProperty(value = "应收金额",example = "123456789012.1234")
    @ExcelProperty("应收金额")
    private BigDecimal actual;

    @ApiModelProperty(value = "实收金额",example = "123456789012.1234")
    @ExcelProperty("已核销金额")
    private BigDecimal money;

    @ApiModelProperty(value = "应收/付款金额",example = "123456789012.1234")
    @ExcelProperty("未核销余额")
    private BigDecimal actual2;

    @ApiModelProperty(value = "备注",example = "你好")
    @ExcelProperty("备注")
    private String data;
}

