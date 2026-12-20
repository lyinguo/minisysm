package com.zeroone.star.basic_information.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.Locale;

/** Validate the identity and owner in the same serializable transaction as the write. */
@Service
public class SupplierGuard {
    private final JdbcTemplate db;
    private final CustomerOwnershipService ownership;

    public SupplierGuard(JdbcTemplate db, CustomerOwnershipService ownership) {
        this.db = db;
        this.ownership = ownership;
    }

    public void check(String id, String name, String number, String frame, String user, String prefix) {
        if (!TransactionSynchronizationManager.isActualTransactionActive()) {
            throw new IllegalStateException("供应商校验必须与保存处于同一事务");
        }
        if (name == null || number == null || name.trim().isEmpty() || number.trim().isEmpty())
            throw new IllegalArgumentException(prefix + "供应商名称和编号必填");
        if (name.length() > 32 || number.length() > 32)
            throw new IllegalArgumentException(prefix + "供应商名称和编号最长 32 字");
        if (name.equalsIgnoreCase(number))
            throw new IllegalArgumentException(prefix + "供应商名称和编号不能相同，请分别填写公司名称和唯一编号");
        if (!ownership.matches(frame, user))
            throw new IllegalArgumentException(prefix + "请为供应商选择所属组织和该组织的跟进人");

        // Include legacy values with padding. Exclude only the record actually being edited.
        String sql = "SELECT CASE WHEN LOWER(TRIM(number))=? THEN 1 ELSE 2 END FROM supplier " +
                "WHERE (LOWER(TRIM(number))=? OR LOWER(TRIM(name))=?)" +
                (id == null ? "" : " AND id<>?") + " FOR UPDATE";
        String code = number.toLowerCase(Locale.ROOT);
        String company = name.toLowerCase(Locale.ROOT);
        Object[] args = id == null ? new Object[]{code, code, company} : new Object[]{code, code, company, id};
        java.util.List<Integer> conflicts = db.queryForList(sql, Integer.class, args);
        if (conflicts.contains(1)) throw new IllegalArgumentException(prefix + "供应商编号已存在，请更换编号");
        if (!conflicts.isEmpty()) throw new IllegalArgumentException(prefix + "供应商名称已存在，请核对公司全称");
    }
}
