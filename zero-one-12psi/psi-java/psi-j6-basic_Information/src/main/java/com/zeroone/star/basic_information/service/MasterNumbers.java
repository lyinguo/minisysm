package com.zeroone.star.basic_information.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.time.Clock;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** One counter per kind of master data. The existing sequence table also holds the customer counter. */
public class MasterNumbers {
    private static final long DAILY_RANGE = 1_000_000L;
    private static final DateTimeFormatter TIMESTAMP = DateTimeFormatter.ofPattern("yyyyMMddHHmmss", Locale.ROOT);
    private static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Shanghai");
    private final Clock clock;
    private final JdbcTemplate db;

    private final String table;
    private final String prefixCode;

    public MasterNumbers(JdbcTemplate db, String table) {
        this(db, table, Clock.system(BUSINESS_ZONE));
    }

    MasterNumbers(JdbcTemplate db, String table, Clock clock) {
        this.clock = clock;
        this.db = db;
        this.table = table;
        switch (table) {
            case "customer": prefixCode = "KH"; break;
            case "supplier": prefixCode = "GYS"; break;
            case "goods": prefixCode = "SP"; break;
            case "warehouse": prefixCode = "CK"; break;
            case "account": prefixCode = "ZH"; break;
            default: throw new IllegalArgumentException("资料类型无效");
        }
    }

    /** Complete blanks in sheet order, skipping all historical numbers, even those on later rows. */
    public List<String> complete(List<String> inputs) {
        List<String> result = new ArrayList<>();
        Set<String> reserved = new HashSet<>();
        int blanks = 0;
        for (String input : inputs) {
            String value = input == null ? "" : input.trim();
            result.add(value);
            if (value.isEmpty()) blanks++;
            else if (!reserved.add(value.toUpperCase(Locale.ROOT))) {
                throw new IllegalArgumentException("第 " + (result.size() + 1) + " 行：文件内编号重复 " + value);
            }
        }
        java.util.Iterator<String> allocated = allocate(blanks, reserved).iterator();
        for (int i = 0; i < result.size(); i++) {
            if (result.get(i).isEmpty()) result.set(i, allocated.next());
        }
        return result;
    }

    public long lock() {
        return lock(table);
    }

    private long lock(String key) {
        if (!TransactionSynchronizationManager.isActualTransactionActive()) {
            throw new IllegalStateException("编号分配必须与资料保存处于同一事务");
        }
        // The first concurrent request creates the same row that later requests lock.
        db.update("INSERT INTO psi_customer_number_sequence(sequence_key,last_issued) " +
                "VALUES (?,0) ON DUPLICATE KEY UPDATE last_issued=last_issued", key);
        return db.queryForObject("SELECT last_issued FROM psi_customer_number_sequence " +
                "WHERE sequence_key=? FOR UPDATE", Long.class, key);
    }

    public String next() {
        return allocate(1, Collections.emptyList()).get(0);
    }

    /** Reserve a whole workbook in one transaction, including its explicitly supplied legacy codes. */
    public List<String> allocate(int count, Collection<String> reserved) {
        long previous = lock();
        List<String> result = new ArrayList<>(count);
        if (count == 0) return result;

        LocalDateTime now = LocalDateTime.ofInstant(clock.instant(), BUSINESS_ZONE);
        long today = Long.parseLong(now.format(DateTimeFormatter.BASIC_ISO_DATE));
        long day = Math.max(today, previous / DAILY_RANGE);
        String timePart = Long.toString(day);
        if ("goods".equals(table)) {
            // Keep the old daily counter so upgrades continue the same day's sequence.
            // A 14-digit timestamp plus a six-digit counter would overflow a BIGINT.
            long lastTime = lock("goods_timestamp");
            long stamp = Math.max(Math.max(lastTime, day * DAILY_RANGE), Long.parseLong(now.format(TIMESTAMP)));
            if (stamp > lastTime) {
                db.update("UPDATE psi_customer_number_sequence SET last_issued=? WHERE sequence_key=?",
                        stamp, "goods_timestamp");
            }
            day = stamp / DAILY_RANGE;
            timePart = Long.toString(stamp);
        }
        long serial = previous / DAILY_RANGE == day ? previous % DAILY_RANGE : 0;
        String prefix = prefixCode + timePart + "-";
        Set<String> used = new HashSet<>();
        for (String code : reserved) used.add(code.toUpperCase(Locale.ROOT));
        for (String code : db.queryForList("SELECT number FROM `" + table + "` WHERE TRIM(number) LIKE ? AND TRIM(number) > ?",
                String.class, prefix + "%", prefix + String.format(Locale.ROOT, "%06d", serial))) {
            used.add(code.trim().toUpperCase(Locale.ROOT));
        }
        while (result.size() < count) {
            if (++serial >= DAILY_RANGE) throw new IllegalStateException("当日编号已用尽");
            String candidate = prefix + String.format(Locale.ROOT, "%06d", serial);
            if (!used.contains(candidate)) result.add(candidate);
        }
        db.update("UPDATE psi_customer_number_sequence SET last_issued=? WHERE sequence_key=?",
                day * DAILY_RANGE + serial, table);
        return result;
    }
}
