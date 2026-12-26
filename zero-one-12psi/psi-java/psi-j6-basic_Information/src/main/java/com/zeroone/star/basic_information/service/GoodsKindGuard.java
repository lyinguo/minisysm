package com.zeroone.star.basic_information.service;

import com.zeroone.star.basic_information.entity.Goods;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** 商品类型决定购销是否产生出入库，历史单据撤销时也会读取该标志。 */
@Component
public class GoodsKindGuard {
    private final JdbcTemplate db;

    public GoodsKindGuard(JdbcTemplate db) {
        this.db = db;
    }

    public static void validate(Goods goods) {
        Integer kind = goods.getType();
        if (kind == null || (kind != 0 && kind != 1)) {
            throw new IllegalArgumentException("商品类型只能是实物商品（0）或服务项目（1）");
        }
        if (goods.getStock() != null && goods.getStock().signum() < 0) {
            throw new IllegalArgumentException("库存预警值不能为负数");
        }
        if (kind == 1 && (Integer.valueOf(1).equals(goods.getBatch())
                || Integer.valueOf(1).equals(goods.getSerial()))) {
            throw new IllegalArgumentException("服务项目不出入库，不能启用批次或序列号管理");
        }
    }

    public void checkEdit(Goods current, Goods next) {
        validate(next);
        if (next.getType().equals(current.getType())) return;
        // 在商品修改的可串行化事务内检查。仅供货关系不限制尚未使用的商品纠错。
        for (String table : new String[]{"room", "summary", "serve", "batch", "serial",
                "bor_info", "buy_info", "bre_info", "sor_info", "sell_info", "sre_info",
                "entry_info", "extry_info", "swap_info", "psi_inventory_count_line"}) {
            if (Boolean.TRUE.equals(db.queryForObject(
                    "SELECT EXISTS(SELECT 1 FROM " + table + " WHERE goods=?)",
                    Boolean.class, current.getId()))) {
                throw new IllegalArgumentException("该商品已有单据或库存记录，不能改变实物和服务类型。请新建商品以保留原单据。");
            }
        }
    }
}
