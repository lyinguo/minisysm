package com.zeroone.star.storemanagement.service.impl;

import com.alibaba.excel.EasyExcel;
import cn.hutool.core.date.DateTime;
import cn.hutool.core.lang.Snowflake;
import cn.hutool.core.util.IdUtil;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.zeroone.star.project.components.easyexcel.EasyExcelComponent;
import com.zeroone.star.project.components.fastdfs.FastDfsClientComponent;
import com.zeroone.star.project.components.user.UserHolder;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j2.store.*;
import com.zeroone.star.project.dto.j2.store.InventoryListExcelDTO;
import com.zeroone.star.project.query.j2.store.InventoryDetailQuery;
import com.zeroone.star.project.query.j2.store.InventoryQuery;
import com.zeroone.star.storemanagement.entity.LogDO;
import com.zeroone.star.storemanagement.mapper.InventoryDetailMapper;
import com.zeroone.star.storemanagement.mapper.InventoryMapper;
import com.zeroone.star.storemanagement.mapper.LogMapper;
import com.zeroone.star.storemanagement.service.IInventoryQueryService;
import lombok.SneakyThrows;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;

import javax.annotation.Resource;
import java.io.ByteArrayOutputStream;
import java.io.UnsupportedEncodingException;
import java.math.BigDecimal;
import java.net.URLEncoder;
import java.time.LocalDateTime;
import java.util.*;
import java.util.List;
import java.util.ArrayList;
import java.util.stream.Collectors;
import org.springframework.beans.BeanUtils;

@Service
@Slf4j
public class InventoryQueryServiceImpl implements IInventoryQueryService {

    @Resource
    private InventoryMapper inventoryMapper;


    @Resource
    private InventoryDetailMapper inventoryDetailMapper;

    @Resource
    private FastDfsClientComponent dfs;
    @Resource
    private EasyExcelComponent excel;
    @Resource
    UserHolder userHolder;
    @Resource
    LogMapper logMapper;

    //雪花算法
    private final Snowflake snowflake = IdUtil.getSnowflake();

    /**
     * 获取库存列表数据（分页）
     *
     * @param query 查询条件对象，包含商品ID、仓库ID、辅助属性ID、时间范围、库存数量范围、库存状态等过滤条件以及分页参数
     * @return PageDTO<InventoryListDTO> 分页后的库存列表数据，每条记录包含商品ID、商品名称、仓库ID、仓库名称、辅助属性ID、辅助属性名称、库存数量、库存状态等字段
     */
    @Override
    public PageDTO<InventoryListDTO> getInventoryList(InventoryQuery query) {
        // 如果传入了类别ID，递归查询所有子孙类别
        if (query.getGoodsCategoryId() != null && !query.getGoodsCategoryId().isEmpty()) {
            Set<String> allCategoryIds = getCategoryTreeIds(query.getGoodsCategoryId());
            query.setGoodsCategoryIds(new ArrayList<>(allCategoryIds));
        }

        //1.查询商品的基本信息（分页）
        Page<InventoryListDTO> page = new Page<>(query.getPageIndex(), query.getPageSize());
        Page<InventoryListDTO> goodsPage = inventoryMapper.selectInventoryBaseList(page, query);

        if (goodsPage.getRecords().isEmpty()) {
            return PageDTO.create(goodsPage);
        }

        //提取商品ID列表
        List<String> goodIds = goodsPage.getRecords().stream()
                .map(InventoryListDTO::getId)
                .collect(Collectors.toList());

        //2.查询属性信息
        List<AttrStockDTO> attributes = inventoryMapper.selectAttrStockByGoodsIds(goodIds);

        //3.查询仓库信息
        List<WarehouseStockDTO> warehouseStocks = inventoryMapper.selectWarehouseStockByGoodsIds(goodIds, query.getWarehouseId());

        //4.组装数据
        assembleInventoryData(goodsPage.getRecords(), attributes, warehouseStocks);

        return PageDTO.create(goodsPage);
    }

    /**
     * 递归获取类别树的所有ID
     */
    private Set<String> getCategoryTreeIds(String categoryId) {
        Set<String> result = new HashSet<>();
        result.add(categoryId);
        findChildCategoriesRecursive(categoryId, result);
        return result;
    }

    /**
     * 具体的递归方法
     */
    private void findChildCategoriesRecursive(String parentId, Set<String> result) {
        List<String> childIds = inventoryMapper.selectChildCategoryIds(parentId);
        if (childIds != null && !childIds.isEmpty()) {
            for (String childId : childIds) {
                if (!result.contains(childId)) {
                    result.add(childId);
                    findChildCategoriesRecursive(childId, result);
                }
            }
        }
    }

    /**
     * 组装数据
     * @param goodsList 商品列表
     * @param attributes 属性列表
     * @param warehouseStocks 仓库库存列表
     */
    private void assembleInventoryData(List<InventoryListDTO> goodsList,
                                       List<AttrStockDTO> attributes,
                                       List<WarehouseStockDTO> warehouseStocks) {
        // Sum the room records independently of the attribute catalogue. Old stock may
        // predate a new specification or still refer to a retired one.
        Map<String, List<WarehouseStockDTO>> byGoods = warehouseStocks.stream()
                .collect(Collectors.groupingBy(WarehouseStockDTO::getGoodsId));
        Map<String, List<AttrStockDTO>> attrsByGoods = attributes.stream()
                .collect(Collectors.groupingBy(AttrStockDTO::getPid));
        for (InventoryListDTO goods : goodsList) {
            List<WarehouseStockDTO> rooms = byGoods.getOrDefault(goods.getId(), Collections.emptyList());
            goods.setGoodsWarehouses(sumByWarehouse(rooms));
            Map<String, List<WarehouseStockDTO>> byAttr = rooms.stream()
                    .collect(Collectors.groupingBy(WarehouseStockDTO::getAttrId));
            List<AttrStockDTO> attrs = attrsByGoods.getOrDefault(goods.getId(), Collections.emptyList());
            for (AttrStockDTO attr : attrs) {
                List<WarehouseStockDTO> attrRooms = byAttr.getOrDefault(attr.getAttrId(), Collections.emptyList());
                attr.setWarehouses(sumByWarehouse(attrRooms));
                attr.setTotalStock(attrRooms.stream().map(WarehouseStockDTO::getStockNum)
                        .reduce(BigDecimal.ZERO, BigDecimal::add));
            }
            goods.setAttrs(attrs);
        }
    }

    private List<WarehouseStockDTO> sumByWarehouse(List<WarehouseStockDTO> rooms) {
        Map<String, WarehouseStockDTO> totals = new LinkedHashMap<>();
        for (WarehouseStockDTO room : rooms) {
            WarehouseStockDTO sum = totals.computeIfAbsent(room.getWarehouseId(), id -> {
                WarehouseStockDTO row = new WarehouseStockDTO();
                row.setWarehouseId(id);
                row.setWarehouseName(room.getWarehouseName());
                row.setGoodsId(room.getGoodsId());
                row.setStockNum(BigDecimal.ZERO);
                return row;
            });
            sum.setStockNum(sum.getStockNum().add(room.getStockNum()));
        }
        return new ArrayList<>(totals.values());
    }

    /**
     * 获取库存详情数据（分页）
     *
     * @param query 详情查询条件对象，包含商品ID、仓库ID、辅助属性ID、时间范围、库存数量范围、库存状态等过滤条件以及分页参数
     * @return PageDTO<InventoryDetailDTO> 分页后的库存详情数据，每条记录包含商品ID、商品名称、仓库ID、仓库名称、辅助属性ID、辅助属性名称、库存数量、库存状态等字段
     */
    @Override
    public PageDTO<InventoryDetailDTO> getInventoryDetail(InventoryDetailQuery query) {
        //TODO:后续可以使用校验注解优化
        if (query.getGoodsId() == null) {
            throw new IllegalArgumentException("商品ID不能为空");
        }

        Page<InventoryDetailDTO> page = new Page<>(query.getPageIndex(), query.getPageSize());
        Page<InventoryDetailDTO> resultPage = inventoryDetailMapper.selectInventoryDetailList(page, query);

        return PageDTO.create(resultPage);

    }

    private <T> void writeInventorySheet(String name, ByteArrayOutputStream out, Class<T> type,
                                         List<T> rows) throws java.io.IOException {
        // The shared paged writer creates no worksheets for zero rows.
        if (rows.isEmpty()) {
            EasyExcel.write(out, type).sheet(name).doWrite(rows);
        } else {
            excel.export(name, out, type, rows);
        }
    }

    /**
     * 导出库存列表数据Excel
     *
     * @param query
     * @return
     */
    @SneakyThrows
    @Override
    public ResponseEntity<byte[]> getListExport(InventoryQuery query) {
        // 定义输出流
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        // 设置查询参数以获取所有数据（不分页）
        InventoryQuery allDataQuery = new InventoryQuery();
        // 复制原始查询条件
        BeanUtils.copyProperties(query, allDataQuery);
        // 设置分页参数为获取全部数据
        allDataQuery.setPageIndex(1);
        allDataQuery.setPageSize(Integer.MAX_VALUE);
        List<InventoryListDTO> inventoryListDTOS = getInventoryList(allDataQuery).getRows();

        // 将数据转换为导出DTO列表
        List<InventoryListExcelDTO> exportList = new ArrayList<>();
        for (InventoryListDTO inventory : inventoryListDTOS) {
            List<WarehouseStockDTO> warehouses = inventory.getGoodsWarehouses();
            
            // 如果没有仓库数据，创建一条基本记录
            if (warehouses == null || warehouses.isEmpty()) {
                InventoryListExcelDTO exportDTO = new InventoryListExcelDTO();
                BeanUtils.copyProperties(inventory, exportDTO);
                BigDecimal total = inventory.getTotalStock() == null ? BigDecimal.ZERO : inventory.getTotalStock();
                exportDTO.setWarehouseName(total.signum() == 0 ? "虚拟待入库仓" : "虚拟仓 · 待核实");
                exportDTO.setStockNum(total);
                exportList.add(exportDTO);
            } else {
                // 为每个仓库创建一条记录
                for (WarehouseStockDTO warehouse : warehouses) {
                    InventoryListExcelDTO exportDTO = new InventoryListExcelDTO();
                    BeanUtils.copyProperties(inventory, exportDTO);
                    BeanUtils.copyProperties(warehouse, exportDTO);
                    exportDTO.setWarehouseName(warehouse.getWarehouseName());
                    exportDTO.setStockNum(warehouse.getStockNum());
                    exportList.add(exportDTO);
                }
            }
        }
        
        // 生成Excel
        writeInventorySheet("库存列表", out, InventoryListExcelDTO.class, exportList);

        // 响应给前端
        HttpHeaders headers = new HttpHeaders();
        String filename = "库存列表" + DateTime.now().toString("yyyyMMddHHmmssS") + ".xlsx";
        try {
            // 对文件名进行URL编码，确保中文能正确显示
            filename = URLEncoder.encode(filename, "UTF-8");
        } catch (UnsupportedEncodingException e) {
            // 编码失败时使用默认文件名
            filename = "inventory_detail_" + DateTime.now().toString("yyyyMMddHHmmssS") + ".xlsx";
        }
        headers.setContentDispositionFormData("attachment", filename);
        headers.setContentType(MediaType.APPLICATION_OCTET_STREAM);
        ResponseEntity<byte[]> res = new ResponseEntity<>(out.toByteArray(), headers, HttpStatus.OK);
        out.close();

        log.info("库存列表数据已导出");
        LogDO logDO = new LogDO();
        logDO.setUser(userHolder.getCurrentUser().getId());
        logDO.setTime(LocalDateTime.now());
        logDO.setInfo("导出库存列表");
        logDO.setId(snowflake.nextIdStr());
        logMapper.insert(logDO);
        return res;
    }

    /**
     * 导出库存详情数据Excel
     *
     * @param id
     * @return
     */
    @SneakyThrows
    @Override
    public ResponseEntity<byte[]> getDetailExport(String id, List<String> warehouseId) {
        // 定义输出流
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        // 获取库存详情数据
        List<InventoryDetailExcelDTO> inventoryDetailDTOS = inventoryDetailMapper.getDetailList(id, warehouseId);

        // 处理数据并设置默认值
        if (inventoryDetailDTOS != null) {
            for (InventoryDetailExcelDTO dto : inventoryDetailDTOS) {
                // 设置所属组织
//                dto.setName(userHolder != null && userHolder.getCurrentUser() != null && userHolder.getCurrentUser().getFrameName() != null ? userHolder.getCurrentUser().getFrameName() : "默认组织");
                dto.setName("默认组织");
                // 确保其他必要字段不为空
                if (dto.getType() == null) {
                    dto.setType("");
                }
                if (dto.getNumber() == null) {
                    dto.setNumber("");
                }
                if (dto.getDirection() == null) {
                    dto.setDirection(String.valueOf(0));
                }
                if (dto.getNums() == null) {
                    dto.setNums(BigDecimal.ZERO);
                }
            }
        } else {
            // 如果没有数据，创建空列表避免NPE
            inventoryDetailDTOS = new ArrayList<>();
        }

        // 生成Excel
        writeInventorySheet("库存详情", out, InventoryDetailExcelDTO.class, inventoryDetailDTOS);

        // 响应给前端
        HttpHeaders headers = new HttpHeaders();
        String filename = "库存详情" + DateTime.now().toString("yyyyMMddHHmmssS") + ".xlsx";
        try {
            // 对文件名进行URL编码，确保中文能正确显示
            filename = URLEncoder.encode(filename, "UTF-8");
        } catch (UnsupportedEncodingException e) {
            // 编码失败时使用默认文件名
            filename = "inventory_detail_" + DateTime.now().toString("yyyyMMddHHmmssS") + ".xlsx";
        }
        headers.setContentDispositionFormData("attachment", filename);
        headers.setContentType(MediaType.APPLICATION_OCTET_STREAM);
        ResponseEntity<byte[]> res = new ResponseEntity<>(out.toByteArray(), headers, HttpStatus.OK);
        out.close();
        log.info("库存详情数据已导出");
        LogDO logDO = new LogDO();
        logDO.setUser(userHolder.getCurrentUser().getId());
        logDO.setTime(LocalDateTime.now());
        logDO.setInfo("导出库存详情");
        logDO.setId(snowflake.nextIdStr());
        logMapper.insert(logDO);
        return res;
    }
}
