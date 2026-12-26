package com.zeroone.star.basic_information.service;

import com.zeroone.star.basic_information.entity.Goods;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;

import java.math.BigDecimal;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class GoodsKindGuardTest {
    private Goods goods(int kind) {
        Goods g = new Goods();
        g.setId("product");
        g.setType(kind);
        return g;
    }

    @Test
    void rejectsInvalidTypeNegativeThresholdAndTrackedServices() {
        assertThrows(IllegalArgumentException.class, () -> GoodsKindGuard.validate(goods(2)));
        Goods service = goods(1);
        GoodsKindGuard.validate(service);
        service.setBatch(1);
        assertThrows(IllegalArgumentException.class, () -> GoodsKindGuard.validate(service));
        service.setBatch(0);
        service.setSerial(1);
        assertThrows(IllegalArgumentException.class, () -> GoodsKindGuard.validate(service));
        Goods physical = goods(0);
        physical.setStock(new BigDecimal("-0.01"));
        assertThrows(IllegalArgumentException.class, () -> GoodsKindGuard.validate(physical));
    }

    @Test
    void existingStockProtectsItsPostingRulesButAllowsEditing() {
        JdbcTemplate db = new JdbcTemplate(new DriverManagerDataSource(
                "jdbc:h2:mem:" + UUID.randomUUID() + ";MODE=MySQL;DB_CLOSE_DELAY=-1", "sa", ""));
        db.execute("create table room(goods varchar(40))");
        db.update("insert into room(goods) values(?)", "product");
        GoodsKindGuard guard = new GoodsKindGuard(db);
        guard.checkEdit(goods(0), goods(0));
        assertThrows(IllegalArgumentException.class, () -> guard.checkEdit(goods(0), goods(1)));
    }
}
