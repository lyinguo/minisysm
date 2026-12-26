package com.zeroone.star.reportmanagement.service.impl;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.query.j5.salesreport.SalesQuery;
import com.zeroone.star.reportmanagement.mapper.salesreport.SalesProfitMapper;
import com.zeroone.star.reportmanagement.service.SalesProfitService;
import java.util.ArrayList;
import java.util.List;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.stereotype.Service;

/**
 * 销售利润表实现类
 * @author 言语
 * @date 2025/10/27
 */
@Service
public class SalesProfitServiceImpl extends ServiceImpl<SalesProfitMapper,Object> implements SalesProfitService {

    @Override
    @Transactional(readOnly = true)
    public PageDTO<Object> query(SalesQuery query) {
        Page<String> ids = baseMapper.selectSaleIds(new Page<>(query.getPageIndex(), query.getPageSize()), query);
        Page<Object> result = new Page<>(ids.getCurrent(), ids.getSize(), ids.getTotal());
        List<String> selected = ids.getRecords();
        if (!selected.isEmpty()) {
            List<?> rows = "显示明细".equals(query.getData())
                    ? baseMapper.listSalesDetailedProfit(selected) : baseMapper.selectSalesProfit(selected);
            result.setRecords(new ArrayList<>(rows));
        }
        return PageDTO.create(result);
    }
}
