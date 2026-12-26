package com.zeroone.star.reportmanagement.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Optional;

/** A statement is always for a single account. Never merge namesakes. */
@Component
public class StatementPartner {
    private final JdbcTemplate db;

    public StatementPartner(JdbcTemplate db) {
        this.db = db;
    }

    public Optional<String> resolve(String key, boolean customer) {
        if (key == null || key.trim().isEmpty()) return Optional.of("");
        String table = customer ? "customer" : "supplier";
        String value = key.trim();
        List<String> ids = db.queryForList("SELECT id FROM " + table + " WHERE id = ?", String.class, value);
        if (!ids.isEmpty()) return Optional.of(ids.get(0));
        ids = db.queryForList("SELECT id FROM " + table + " WHERE name = ? LIMIT 2", String.class, value);
        if (ids.size() > 1) return Optional.empty();
        return Optional.of(ids.isEmpty() ? "" : ids.get(0));
    }
}
