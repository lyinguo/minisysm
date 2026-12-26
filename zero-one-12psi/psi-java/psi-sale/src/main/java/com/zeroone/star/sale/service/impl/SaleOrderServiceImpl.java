package com.zeroone.star.sale.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.UpdateWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j4.sale.PurchaseOrderGenerateDTO;
import com.zeroone.star.project.dto.j4.sale.SaleOrderGenerateDTO;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.zeroone.star.project.dto.j4.sale.SaleOrderListDTO;
import com.zeroone.star.project.dto.j4.sale.SaleOrderInfoDTO;
import com.zeroone.star.project.dto.j4.sale.SaleOrderVerifyDTO;
import com.zeroone.star.project.query.j4.sale.SaleOrderQuery;
import com.zeroone.star.project.vo.JsonVO;
import com.zeroone.star.sale.entity.*;
import com.zeroone.star.sale.entity.SaleOrder;
import com.zeroone.star.sale.mapper.SaleOrderMapper;
import com.zeroone.star.sale.service.SaleOrderService;
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVPrinter;
import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;
import com.alibaba.excel.read.listener.PageReadListener;
import org.springframework.web.multipart.MultipartFile;
import javax.annotation.Resource;
import java.util.List;
import java.io.*;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.stream.Collectors;

import com.alibaba.excel.EasyExcel;
import com.alibaba.excel.read.listener.PageReadListener;


@Service
public class SaleOrderServiceImpl extends ServiceImpl<SaleOrderMapper, SaleOrder> implements SaleOrderService {

    @Resource
    private SaleOrderMapper saleOrderMapper;
    @Resource
    private com.zeroone.star.sale.service.SaleOrderRelations relations;
    @Resource
    private com.zeroone.star.sale.service.SaleDocumentAccess access;


    // 日期格式化器
    private static final DateTimeFormatter DATE_FORMATTER = DateTimeFormatter.ofPattern("yyyy-MM-dd");
    private static final DateTimeFormatter DATETIME_FORMATTER = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");

    @Override
    public JsonVO<PageDTO<SaleOrderListDTO>> page(SaleOrderQuery query) {
        String frame=access.frame(access.current());
        if(frame!=null)query.setFrame(frame);
        // 防止非法分页参数
        long pageIndex = query.getPageIndex() < 1 ? 1 : query.getPageIndex();
        long pageSize = query.getPageSize() < 1 ? 10 : query.getPageSize();

        Page<SaleOrderListDTO> mpPage = new Page<>(pageIndex, pageSize);

        Page<SaleOrderListDTO> resultPage = saleOrderMapper.list(mpPage, query);

        PageDTO<SaleOrderListDTO> pageDTO = PageDTO.create(resultPage);

        return JsonVO.success(pageDTO);
    }

    /**
     * 生成销售单数据
     */
    public JsonVO<SaleOrderGenerateDTO> generateSaleOrderData(String saleId){
        // 1. 调用 Mapper 查询数据
       SaleOrderGenerateDTO saleOrderGenerateDTO = saleOrderMapper.selectSaleById(saleId);

        // 2. 封装响应结果
        if (saleOrderGenerateDTO == null) {
            return JsonVO.create(null, 10008, "未找到该销售单");
        }
        return JsonVO.success(saleOrderGenerateDTO);
    }

    /**
     *生成采购单
     */
    @Override
    public JsonVO<PurchaseOrderGenerateDTO> generatePurchaseOrderData(String purchaseId) {
        // 1. 调用 Mapper 查询数据
        PurchaseOrderGenerateDTO purchaseOrderGenerateDTO = saleOrderMapper.selectPurchaseById(purchaseId);

        // 2. 封装响应结果
        if (purchaseOrderGenerateDTO == null) {
            return JsonVO.create(null, 10008, "未找到该采购单");
        }
        return JsonVO.success(purchaseOrderGenerateDTO);
    }



    @Override
    public Boolean saleOrderDelete(List<String> ids) {
        return relations.delete(ids);
    }

    @Override
    public Boolean saleOrderAdd(SaleOrderListDTO dto) {
        return relations.save(dto,false)!=null;
    }

    @Override
    public Boolean saleOrderChange(SaleOrderListDTO dto) {
        return relations.save(dto,true)!=null;
    }

    @Override
    @Transactional(rollbackFor=Exception.class)
    public Boolean verifyOrder(SaleOrderVerifyDTO request) {
        com.zeroone.star.project.components.user.UserDTO actor=access.authorize("/sale/order/saleOrdersVerify");
        if(request==null || request.getIds()==null || request.getIds().isEmpty()
            || request.getIds().size()>200 || request.getVersions()==null || !Arrays.asList(0,1).contains(request.getNum()))throw new IllegalArgumentException("请选择有效的订单与审核状态");
        for(String id:new TreeSet<>(request.getIds())){
            SaleOrder original=getOne(new QueryWrapper<SaleOrder>().eq("id",id).eq("state",0).eq("examine",1-request.getNum()).last("FOR UPDATE"));
            if(original==null)throw new IllegalArgumentException("订单不存在、已执行或审核状态已变化，请刷新列表");
            access.requireFrame(actor,original.getFrame());
            relations.requireVersion(id,request.getVersions().get(id));
            if(request.getNum()==0) relations.requireReversible(id);
        }
        UpdateWrapper<SaleOrder> wrapper = new UpdateWrapper<>();
        wrapper.in("id", request.getIds());
        wrapper.set("examine", request.getNum());
        return update(wrapper);
    }

    /**
     * Excel导入逻辑：解析→校验→转换→入库
     */
    @Override
    @Transactional(rollbackFor = Exception.class)
    public SaleOrderImportResult importFromExcel(MultipartFile file) {
        String frame = access.authorize("/sale/order/saleOrdersAdd").getFrameId();
        if (file == null || file.isEmpty() || file.getSize() > 5 * 1024 * 1024)
            throw new IllegalArgumentException("请选择 5 MB 以内的销售订单模板");
        List<SaleOrderImport> orders;
        try {
            orders = parseExcelToDTO(file);
        } catch (Exception e) {
            throw new IllegalArgumentException("请用销售订单模板填写，保留两行表头，日期填年-月-日，每行要有商品", e);
        }
        if (orders.isEmpty()) throw new IllegalArgumentException("没有可导入的销售订单");
        List<String> saved = new ArrayList<>();
        for (SaleOrderImport row : orders) {
            if (row.getOrderDate() == null) throw new IllegalArgumentException("请填写订单日期");
            SaleOrderListDTO order = new SaleOrderListDTO();
            order.setFrame(frame);
            order.setCustomer(lookup("customer", row.getCustomer(), frame, "客户"));
            order.setTime(row.getOrderDate().atStartOfDay());
            order.setNumber(row.getOrderNumber().trim());
            if (row.getArrivalDate() != null) order.setArrival(row.getArrivalDate().atStartOfDay());
            order.setPeople(optional("people", row.getRelatedPerson(), frame, "经办人"));
            order.setLogistics(Objects.toString(row.getLogisticsInfo(), ""));
            order.setFile("");
            order.setData(Objects.toString(row.getOrderRemark(), ""));
            order.setItems(new ArrayList<>());
            for (SaleOrderItemImport item : row.getProductList()) {
                SaleOrderInfoDTO line = new SaleOrderInfoDTO();
                line.setGoods(lookup("goods", item.getProductName(), null, "商品"));
                line.setWarehouse(optional("warehouse", item.getWarehouse(), frame, "仓库"));
                line.setUnit(Objects.toString(item.getUnit(), "").trim());
                line.setAttr(Objects.toString(item.getAuxiliaryAttribute(), ""));
                line.setPrice(item.getUnitPrice());
                line.setNums(item.getQuantity());
                line.setDiscount(item.getDiscountRate());
                line.setTax(item.getTaxRate());
                line.setData(Objects.toString(item.getProductRemark(), ""));
                order.getItems().add(line);
            }
            // Same permissions, prices, duplicate lock and line validation as interactive orders.
            relations.save(order, false);
            saved.add(order.getNumber());
        }
        return new SaleOrderImportResult(saved, Collections.emptyList(), saved.size(), 0, "");
    }

    @Resource
    private org.springframework.jdbc.core.JdbcTemplate importDb;

    private String optional(String table, String key, String frame, String label) {
        return key == null || key.trim().isEmpty() ? "" : lookup(table, key, frame, label);
    }

    private String lookup(String table, String key, String frame, String label) {
        if (key == null || key.trim().isEmpty()) throw new IllegalArgumentException("请填写" + label);
        String value = key.trim();
        // Only caller-selected tables. Never choose an arbitrary duplicate name or number.
        if (!Arrays.asList("customer","goods","warehouse","people").contains(table))
            throw new IllegalArgumentException("无效资料类型");
        String query = "SELECT id FROM `" + table + "` WHERE (number=? OR id=? OR name=?)";
        List<String> ids = "goods".equals(table)
            ? importDb.queryForList(query, String.class, value, value, value)
            : importDb.queryForList(query + " AND (frame=? OR frame='0')", String.class, value, value, value, frame);
        if (ids.size() != 1)
            throw new IllegalArgumentException(label + "不存在、重名或不属于制单组织，请核对唯一编号");
        return ids.get(0);
    }

    /**
     * 导出简单报表
     */
    @Override
    public byte[] exportSimple(List<String> billNos) {
        List<SaleOrderExportSimple> simpleDTOList = getSimpleExportData(billNos);
        if (simpleDTOList.isEmpty()) {
            throw new RuntimeException("未查询到简洁报表数据");
        }

        try (ByteArrayOutputStream out = new ByteArrayOutputStream();
             CSVPrinter printer = new CSVPrinter(
                     new OutputStreamWriter(out, StandardCharsets.UTF_8),
                     CSVFormat.DEFAULT.withHeader(
                             "销售订单列表",
                             "所属组织", "客户", "单据时间", "单据编号", "单据金额",
                             "实际金额", "到货日期", "关联人员", "审核状态",
                             "出库状态", "制单人", "备注信息"
                     )
             )) {

            for (SaleOrderExportSimple dto : simpleDTOList) {
                printer.printRecord(
                        dto.getOrganization(),
                        dto.getCustomer(),
                        formatDateTime(dto.getOrderTime()),
                        dto.getOrderNo(),
                        dto.getOrderAmount(),
                        dto.getActualAmount(),
                        formatDateTime(dto.getArrivalDate()),
                        dto.getRelatedPerson(),
                        dto.getAuditStatus(),
                        dto.getDeliveryStatus(),
                        dto.getCreator(),
                        dto.getRemarks()
                );
            }
            printer.flush();
            return out.toByteArray();

        } catch (IOException e) {
            throw new RuntimeException("简洁报表导出失败：" + e.getMessage());
        }
    }

    /**
     * 导出详细报表（全局只导出一次标题行和客户信息行）
     */

    @Override
    public byte[] exportDetail(List<String> billNos) {
        List<SaleOrderExportDetail> detailDTOList = getDetailExportData(billNos);
        if (detailDTOList.isEmpty()) {
            throw new RuntimeException("未查询到详细报表数据");
        }

        try (ByteArrayOutputStream out = new ByteArrayOutputStream();
             CSVPrinter printer = new CSVPrinter(
                     new OutputStreamWriter(out, StandardCharsets.UTF_8),
                     CSVFormat.DEFAULT
             )) {

            // 第1行：销售订单标题行（全报表只出现一次）
            printer.printRecord("销售订单");

            // 第2行：客户信息行（全报表只出现一次，取第一个订单的信息）
            SaleOrderExportDetail firstDto = detailDTOList.get(0);
            printer.printRecord(
                    "客户：" + firstDto.getCustomer(),
                    "单据日期：" + formatDate(firstDto.getOrderDate()),
                    "单据编号：" + firstDto.getOrderNo()
            );

            // 第3行：商品明细表头行（全报表只出现一次）
            printer.printRecord(
                    "商品名称", "规格型号", "辅助属性", "单位", "仓库",
                    "单价", "数量", "已出库数量", "折扣率(%)", "折扣额",
                    "金额", "商品备注"
            );

            // 循环导出所有订单的商品明细
            for (SaleOrderExportDetail dto : detailDTOList) {
                List<SaleOrderExportDetailItem> items = dto.getItemList();
                if (items.isEmpty()) {
                    continue;
                }

                // 导出当前订单的所有商品明细
                for (SaleOrderExportDetailItem item : items) {
                    printer.printRecord(
                            item.getProductName(),
                            item.getSpecification(),
                            item.getAuxiliaryAttr(),
                            item.getUnit(),
                            item.getWarehouse(),
                            formatBigDecimal(item.getUnitPrice()),
                            item.getQuantity(),
                            item.getDeliveredQuantity(),
                            item.getDiscountRate(),
                            formatBigDecimal(item.getDiscountAmount()),
                            formatBigDecimal(item.getAmount()),
                            item.getItemRemarks()
                    );
                }
            }

            printer.printRecord(
                    "单据金额：" + firstDto.getTotalOrderAmount(),
                    "实际金额：" + firstDto.getTotalActualAmount(),
                    "关联人员：" + firstDto.getRelatedPerson(),
                    "到货日期：" + formatDate(firstDto.getArrivalDate()),
                    "物流信息：" + firstDto.getLogisticsInfo(),
                    "备注信息：" + firstDto.getOrderRemarks()
            );

            printer.flush();
            return out.toByteArray();

        } catch (IOException e) {
            throw new RuntimeException("详细报表导出失败：" + e.getMessage());
        }
    }


    /**
     * 查询简单报表数据
     */
    @Override
    public List<SaleOrderExportSimple> getSimpleExportData(List<String> billNos) {
        return saleOrderMapper.selectSimpleExportByNumbers(billNos);
    }

    /**
     * 查询详细报表数据
     */
    @Override
    public List<SaleOrderExportDetail> getDetailExportData(List<String> billNos) {
        // 1. 查询主表数据
        List<SaleOrderExportDetail> detailList = saleOrderMapper.selectDetailExportMain(billNos);
        if (detailList.isEmpty()) {
            return Collections.emptyList();
        }

        // 2. 提取主表ID，查询关联明细
        List<String> orderNos = detailList.stream()
                .map(SaleOrderExportDetail::getOrderNo)
                .collect(Collectors.toList());
        List<SaleOrderExportDetailItem> itemList = saleOrderMapper.selectDetailExportItems(orderNos);

        // 3. 关联明细到主表DTO
        Map<String, List<SaleOrderExportDetailItem>> itemMap = itemList.stream()
                .collect(Collectors.groupingBy(SaleOrderExportDetailItem::getOrderNo));

        detailList.forEach(detail -> detail.setItemList(itemMap.getOrDefault(detail.getOrderNo(), Collections.emptyList())));
        return detailList;
    }

    /**
     * 解析Excel为SaleOrderImport列表
     */
    @Override
    public List<SaleOrderImport> parseExcelToDTO(MultipartFile file) throws IOException {
        List<SaleOrderImport> result = new ArrayList<>();
        SaleOrderImport[] currentOrderWrapper = new SaleOrderImport[1];

        EasyExcel.read(
                        file.getInputStream(),  // 输入流
                        SaleOrderExcelRow.class, // 单行映射实体
                        new PageReadListener<SaleOrderExcelRow>(dataList -> { // 数据读取监听器
                            for (SaleOrderExcelRow excelRow : dataList) {
                                if (excelRow.getProductName() == null || excelRow.getProductName().trim().isEmpty())
                                    throw new IllegalArgumentException("每行必须填写商品");
                                if (excelRow.getOrderNumber() == null || excelRow.getOrderNumber().trim().isEmpty()) {
                                    if (currentOrderWrapper[0] == null || excelRow.getCustomer() != null || excelRow.getOrderDate() != null)
                                        throw new IllegalArgumentException("新订单必须提供编号");
                                }
                                String orderNumber = excelRow.getOrderNumber();
                                if (orderNumber != null && !orderNumber.trim().isEmpty()) {
                                    // 添加上一个订单（如果存在）
                                    if (currentOrderWrapper[0] != null) {
                                        result.add(currentOrderWrapper[0]);
                                    }
                                    // 初始化新订单
                                    SaleOrderImport newOrder = new SaleOrderImport();
                                    newOrder.setCustomer(excelRow.getCustomer());
                                    newOrder.setOrderDate(excelRow.getOrderDate());
                                    newOrder.setOrderNumber(orderNumber);
                                    newOrder.setTotalAmount(excelRow.getTotalAmount());
                                    newOrder.setActualAmount(excelRow.getActualAmount());
                                    newOrder.setRelatedPerson(excelRow.getRelatedPerson());
                                    newOrder.setArrivalDate(excelRow.getArrivalDate());
                                    newOrder.setLogisticsInfo(excelRow.getLogisticsInfo());
                                    newOrder.setOrderRemark(excelRow.getOrderRemark());
                                    newOrder.setProductList(new ArrayList<>()); // 初始化明细列表
                                    currentOrderWrapper[0] = newOrder;
                                }

                                // 2. 处理明细：当前订单已初始化 + 商品名称非空
                                if (currentOrderWrapper[0] != null) {
                                    String productName = excelRow.getProductName();
                                    if (productName != null && !productName.trim().isEmpty()) {
                                        SaleOrderItemImport item = new SaleOrderItemImport();
                                        // 赋值明细字段（省略，保持原有逻辑）
                                        item.setProductName(productName);
                                        item.setAuxiliaryAttribute(excelRow.getAuxiliaryAttribute());
                                        item.setUnit(excelRow.getUnit());
                                        item.setWarehouse(excelRow.getWarehouse());
                                        item.setUnitPrice(excelRow.getUnitPrice());
                                        item.setQuantity(excelRow.getQuantity());
                                        item.setDiscountRate(excelRow.getDiscountRate());
                                        item.setDiscountAmount(excelRow.getDiscountAmount());
                                        item.setAmount(excelRow.getAmount());
                                        item.setTaxRate(excelRow.getTaxRate());
                                        item.setTaxAmount(excelRow.getTaxAmount());
                                        item.setTotalWithTax(excelRow.getTotalWithTax());
                                        item.setProductRemark(excelRow.getProductRemark());
                                        // 添加到当前订单明细
                                        currentOrderWrapper[0].getProductList().add(item);
                                    }
                                }
                            }
                        })
                )
                .sheet() // 第一步：获取要读取的Sheet（默认第1个）
                .headRowNumber(2) // 第二步：配置跳过第2行表头（必须跟在sheet()之后）
                .doRead();
        if (currentOrderWrapper[0] != null) result.add(currentOrderWrapper[0]);

        return result;
    }
    /**
     * 格式化LocalDateTime
     */
    private String formatDateTime(LocalDateTime dateTime) {
        return dateTime != null ? dateTime.format(DATETIME_FORMATTER) : "";
    }

    /**
     * 格式化LocalDate
     */
    private String formatDate(LocalDate date) {
        return date != null ? date.format(DateTimeFormatter.ofPattern("yyyy-MM-dd")) : "";
    }

    // 金额格式化工具方法
    private String formatBigDecimal(BigDecimal number) {
        return number != null ? number.setScale(2).toPlainString() : "0.00";
    }

}
