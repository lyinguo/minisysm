package com.zeroone.star.reportmanagement.service.impl;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j5.fundreport.DetailedAccountReceivableStatementDTO;
import com.zeroone.star.project.query.j5.fundreport.DetailedAccountReceivableStatementQuery;
import com.zeroone.star.reportmanagement.mapper.fundreport.DetailedAccountReceivableStatementMapper;
import com.zeroone.star.reportmanagement.service.IDetailedAccountReceivableStatementService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import javax.annotation.Resource;
import java.util.List;

@Service
@Slf4j
public class DetailedAccountReceivableStatementServiceImpl extends ServiceImpl<DetailedAccountReceivableStatementMapper, DetailedAccountReceivableStatementDTO> implements IDetailedAccountReceivableStatementService {

    @Resource
    DetailedAccountReceivableStatementMapper detailedAccountReceivableStatementMapper;

    @Resource
    private com.zeroone.star.reportmanagement.service.StatementPartner partners;

    private void resolvePartner(DetailedAccountReceivableStatementQuery query) {
        String key = query.getCustomer();
        if (key == null || key.trim().isEmpty()) return;
        String id = partners.resolve(key, true)
                .orElseThrow(() -> new IllegalArgumentException("存在同名往来单位，请使用单位 ID 查询"));
        if (id.isEmpty()) {
            // 未找到单位时限制为空结果，不可退回全部往来单位。
            query.setCustomer(key.trim());
        } else {
            query.setCustomer(id);
        }
    }

    @Override
    public PageDTO<DetailedAccountReceivableStatementDTO> listDetailedAccountReceivableStatement(DetailedAccountReceivableStatementQuery query) {
        // 参数校验
        if (query == null) {
            throw new IllegalArgumentException("查询参数不能为空");
        }
        resolvePartner(query);
        Page<DetailedAccountReceivableStatementDTO> page = new Page<>(query.getPageIndex(), query.getPageSize());
        page.setOptimizeCountSql(false);
        // 分页查询
        Page<DetailedAccountReceivableStatementDTO> resultPage  = detailedAccountReceivableStatementMapper.selectByQuery(page,query);
        return PageDTO.create(resultPage);
    }

    @Override
    public List<DetailedAccountReceivableStatementDTO> listAllDetailedAccountReceivableStatement(DetailedAccountReceivableStatementQuery query) {
        resolvePartner(query);
        return detailedAccountReceivableStatementMapper.selectAllByQuery(query);
    }
}
