package com.zeroone.star.basic_information.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.util.LinkedHashMap;
import java.util.Map;

@Service
public class CustomerOwnershipService {
    private final JdbcTemplate db;

    public CustomerOwnershipService(JdbcTemplate db) {
        this.db = db;
    }

    public Map<String, Object> options(String currentUserId) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("organizations", db.queryForList("SELECT id, pid, name FROM frame ORDER BY sort, name, id"));
        result.put("users", db.queryForList("SELECT id, frame, name, `user` AS login FROM `user` ORDER BY name, `user`, id"));
        result.put("currentUserId", currentUserId);
        return result;
    }

    // Called inside the serializable save/import transaction. Compare the canonical
    // IDs too, since the database collation can accept different casing or padding.
    public boolean matches(String frame, String user) {
        if (!StringUtils.hasText(frame) || !StringUtils.hasText(user)) return false;
        return db.query("SELECT f.id, u.id, u.frame FROM frame f JOIN `user` u ON u.frame=f.id " +
                        "WHERE f.id=? AND u.id=?",
                (rs, i) -> frame.equals(rs.getString(1)) && user.equals(rs.getString(2)) && frame.equals(rs.getString(3)),
                frame, user).contains(Boolean.TRUE);
    }
}
