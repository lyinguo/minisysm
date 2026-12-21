package com.zeroone.star.basic_information.service;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

class GoodsNumbersTest {
    private JdbcTemplate db;
    private TransactionTemplate tx;

    @BeforeEach void setup() {
        DriverManagerDataSource ds = new DriverManagerDataSource("jdbc:h2:mem:" + UUID.randomUUID()
                + ";MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1", "sa", "");
        db = new JdbcTemplate(ds);
        db.execute("CREATE TABLE psi_customer_number_sequence(sequence_key VARCHAR(24) PRIMARY KEY,last_issued BIGINT NOT NULL)");
        db.execute("CREATE TABLE goods(number VARCHAR(32))");
        tx = new TransactionTemplate(new DataSourceTransactionManager(ds));
    }

    private MasterNumbers at(String utc) {
        return new MasterNumbers(db, "goods", Clock.fixed(Instant.parse(utc), ZoneOffset.UTC));
    }

    @Test void continuesExistingDailyCounterAndOrdersEvenIfClockMovesBackwards() {
        db.update("INSERT INTO psi_customer_number_sequence VALUES ('goods',20261221000012)");
        assertEquals("SP20261221103001-000013", tx.execute(t -> at("2026-12-21T02:30:01Z").next()));
        assertEquals("SP20261221103001-000014", tx.execute(t -> at("2026-12-21T02:29:59Z").next()));
        assertEquals("SP20261221103003-000015", tx.execute(t -> at("2026-12-21T02:30:03Z").next()));
        assertEquals("SP20261222000000-000001", tx.execute(t -> at("2026-12-21T16:00:00Z").next()));
    }

    @Test void skipsReservedCodesAndPreviouslyImportedNumbersInSameSecond() {
        db.update("INSERT INTO goods VALUES ('SP20261221103001-000002')");
        List<String> result = tx.execute(t -> at("2026-12-21T02:30:01Z")
                .complete(Arrays.asList("", null, "SP20261221103001-000001", "OLD001")));
        assertEquals(Arrays.asList("SP20261221103001-000003", "SP20261221103001-000004",
                "SP20261221103001-000001", "OLD001"), result);
    }

    @Test void bothCounterAndTimeRollBackTogether() {
        tx.execute(t -> {
            at("2026-12-21T02:30:01Z").next();
            t.setRollbackOnly();
            return null;
        });
        assertEquals("SP20261221103000-000001", tx.execute(t -> at("2026-12-21T02:30:00Z").next()));
    }
}
