package com.zeroone.star.homepage.mapper;

import com.zeroone.star.homepage.entity.Goods;
import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

import java.math.BigDecimal;

/**
 * <p>
 * 商品 Mapper 接口
 * </p>
 *
 * @author Duuuuuu
 * @since 2025-10-28
 */
@Mapper
public interface GoodsMapper extends BaseMapper<Goods> {

    // Signed stock costs and legacy receipt fallback match ProductStockBalanceMapper.
    @Select("SELECT SUM(IF(ri.direction = 1, 1, -1) * COALESCE(s.bct, " +
            "CASE WHEN ri.type IN ('buy','bre','entry','extry','swapEnter','swapOut') " +
            "THEN ri.price * ri.nums END)) FROM room_info ri " +
            "LEFT JOIN summary s ON s.pid = ri.id JOIN room r ON ri.pid = r.id " +
            "JOIN goods g ON r.goods = g.id")
    BigDecimal queryBalanceSum();
}
