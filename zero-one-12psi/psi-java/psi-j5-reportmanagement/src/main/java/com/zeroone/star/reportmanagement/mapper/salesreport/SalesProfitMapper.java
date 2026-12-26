package com.zeroone.star.reportmanagement.mapper.salesreport;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.zeroone.star.project.dto.j5.salesreport.SalesProfitDTO;
import com.zeroone.star.project.dto.j5.salesreport.SalesProfitDetailedDTO;
import com.zeroone.star.project.query.j5.salesreport.SalesQuery;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface SalesProfitMapper extends BaseMapper<Object> {

    Page<String> selectSaleIds(Page<String> page, @Param("query") SalesQuery query);

    List<SalesProfitDTO> selectSalesProfit(@Param("ids") List<String> ids);

    List<SalesProfitDetailedDTO> listSalesDetailedProfit(@Param("ids") List<String> ids);
}
