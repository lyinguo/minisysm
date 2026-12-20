package com.zeroone.star.sale.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.zeroone.star.project.dto.j4.sale.SaleOrderInfoDTO;
import com.zeroone.star.sale.entity.SaleOrderInfo;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

import java.util.List;

@Mapper
public interface SaleOrderInfoMapper extends BaseMapper<SaleOrderInfo> {
    /**
     * 根据id查询销售订单详情
     *
     * @param id 销售订单id
     * @return 销售订单详情
     */
    @Select("select i.*,g.name as goodsName,g.number as goodsNumber,w.name as warehouseName from sor_info i "
        +"left join goods g on g.id=i.goods left join warehouse w on w.id=i.warehouse where i.pid=#{id} order by i.id")
    List<SaleOrderInfoDTO> getById(String id);


}
