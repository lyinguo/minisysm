package com.zeroone.star.basic_information.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** All customer number writers acquire this row before inspecting or changing customer codes. */
@Service
public class CustomerNumbers {
    private static final long DAILY_RANGE = 1_000_000L;
    private final JdbcTemplate db;

    public CustomerNumbers(JdbcTemplate db) {
        this.db = db;
    }

    public long lock() {
        if (!TransactionSynchronizationManager.isActualTransactionActive()) {
            throw new IllegalStateException("编号分配必须与客户保存处于同一事务");
        }
        // The first concurrent request creates the same row that later requests lock.
        db.update("INSERT INTO psi_customer_number_sequence(sequence_key,last_issued) " +
                "VALUES ('customer',0) ON DUPLICATE KEY UPDATE last_issued=last_issued");
        return db.queryForObject("SELECT last_issued FROM psi_customer_number_sequence " +
                "WHERE sequence_key='customer' FOR UPDATE", Long.class);
    }

    public String next() {
        return allocate(1, Collections.emptyList()).get(0);
    }

    /** Reserve a whole workbook in one transaction, including its explicitly supplied legacy codes. */
    public List<String> allocate(int count, Collection<String> reserved) {
        long previous = lock();
        List<String> result = new ArrayList<>(count);
        if (count == 0) return result;

        long today = Long.parseLong(LocalDate.now(ZoneId.of("Asia/Shanghai"))
                .format(DateTimeFormatter.BASIC_ISO_DATE));
        // A clock moving backwards must not issue an earlier code.
        long day = Math.max(today, previous / DAILY_RANGE);
        long serial = previous / DAILY_RANGE == day ? previous % DAILY_RANGE : 0;
        String prefix = "KH" + day + "-";
        Set<String> used = new HashSet<>();
        for (String code : reserved) used.add(code.toUpperCase(Locale.ROOT));
        for (String code : db.queryForList("SELECT number FROM customer WHERE number LIKE ? AND number > ?",
                String.class, prefix + "%", prefix + String.format(Locale.ROOT, "%06d", serial))) {
            used.add(code.trim().toUpperCase(Locale.ROOT));
        }
        while (result.size() < count) {
            if (++serial >= DAILY_RANGE) throw new IllegalStateException("当日客户编号已用尽");
            String candidate = prefix + String.format(Locale.ROOT, "%06d", serial);
            if (!used.contains(candidate)) result.add(candidate);
        }
        db.update("UPDATE psi_customer_number_sequence SET last_issued=? WHERE sequence_key='customer'",
                day * DAILY_RANGE + serial);
        return result;
    }
}
