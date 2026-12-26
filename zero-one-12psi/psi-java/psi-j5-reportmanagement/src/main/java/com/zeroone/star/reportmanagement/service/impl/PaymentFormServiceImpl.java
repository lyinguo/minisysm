package com.zeroone.star.reportmanagement.service.impl;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.zeroone.star.project.components.easyexcel.EasyExcelComponent;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j5.procurementreport.PaymentFormExcelDTO;
import com.zeroone.star.project.dto.j5.procurementreport.PaymentFormFormDTO;
import com.zeroone.star.project.query.j5.procurementreport.PaymentFormQuery;
import com.zeroone.star.reportmanagement.mapper.procurementreport.PurchasePaymentReportMapper;
import com.zeroone.star.reportmanagement.service.PaymentFormService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.io.ByteArrayOutputStream;
import java.util.ArrayList;
import java.util.List;

@Service
@RequiredArgsConstructor
@Slf4j
public class PaymentFormServiceImpl implements PaymentFormService {
    private final PurchasePaymentReportMapper reportMapper;
    private final EasyExcelComponent easyExcelComponent;

    @Override
    public PageDTO<PaymentFormFormDTO> listPaymentForm(PaymentFormQuery query) {
        // 创建分页对象
        Page<PaymentFormFormDTO> page = new Page<>(query.getPageIndex(), query.getPageSize());

        // 查询数据
        page = reportMapper.selectPurchasePaymentList(page, query);

        // 构建分页结果
        return PageDTO.create(page);
    }

    @Override
    public byte[] exportPaymentFormToExcel(PaymentFormQuery query) {
        try (ByteArrayOutputStream outputStream = new ByteArrayOutputStream()) {
            List<PaymentFormExcelDTO> exportData = new ArrayList<>();

            Page<PaymentFormFormDTO> all = reportMapper.selectPurchasePaymentList(
                    new Page<>(1, -1, false), query);
            for (PaymentFormFormDTO row : all.getRecords()) {
                exportData.add(convertToExcelDTO(row));
            }
            // 导出数据到Excel
            com.alibaba.excel.EasyExcel.write(outputStream, PaymentFormExcelDTO.class).sheet("采购付款表").doWrite(exportData);
            return outputStream.toByteArray();
        } catch (Exception e) {
            log.error("导出采购付款表Excel失败", e);
            throw new RuntimeException("导出Excel失败");
        }
    }

    /**
     * 将PaymentFormFormDTO转换为PaymentFormExcelDTO
     */
    private PaymentFormExcelDTO convertToExcelDTO(PaymentFormFormDTO dto) {
        PaymentFormExcelDTO excelDTO = new PaymentFormExcelDTO();
        excelDTO.setType(dto.getType());
        excelDTO.setFrame(dto.getFrame());
        excelDTO.setSupplier(dto.getSupplier());
        excelDTO.setTime(dto.getTime());
        excelDTO.setNumber(dto.getNumber());
        excelDTO.setTotal(dto.getTotal());
        excelDTO.setActual(dto.getActual());
        excelDTO.setPayment(dto.getPayment());
        excelDTO.setBalance(dto.getBalance());
        excelDTO.setRate(dto.getRate());
        excelDTO.setNucleus(dto.getNucleus()); // 会自动转换文字
        excelDTO.setData(dto.getData());
        return excelDTO;
    }
}
