package com.zeroone.star.project.components.document;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.sql.Connection;
import java.util.Locale;

/** Transaction-scoped MySQL locks. Legacy writers still take the exclusive scope. */
public final class DocumentWriteGate {
    private DocumentWriteGate() {}

    public static void exclusive(JdbcTemplate db, String scope) {
        requireTransaction();
        db.update("INSERT INTO psi_document_write_lock(scope) VALUES(?) ON DUPLICATE KEY UPDATE scope=VALUES(scope)", scope);
    }

    public static void shared(JdbcTemplate db, String scope) {
        requireTransaction();
        if (db.queryForList("SELECT scope FROM psi_document_write_lock WHERE scope=? LOCK IN SHARE MODE", scope).isEmpty()) {
            // On first use create the guard under the same transaction. A concurrent
            // first writer may have inserted it while this transaction was waiting.
            exclusive(db, scope);
        }
    }

    /** Only simple generated numbers have a portable collation key. Imports, edits,
     * split suffixes and arbitrary legacy numbers exclude every concurrent creator.
     * A bounded set of buckets avoids accumulating one permanent row per document.
     * The caller must re-read the number AFTER acquiring this gate, at READ COMMITTED.
     */
    public static boolean generated(String number) {
        return Integer.valueOf(Connection.TRANSACTION_READ_COMMITTED).equals(
                TransactionSynchronizationManager.getCurrentTransactionIsolationLevel())
                && number != null && number.matches("[A-Za-z0-9]{1,32}");
    }

    public static void newNumber(JdbcTemplate db, String scope, String number) {
        if (!generated(number)) throw new IllegalArgumentException("需要在读已提交事务内锁定自动单号");
        shared(db, scope);
        exclusive(db, scope + ":number:" + (number.toUpperCase(Locale.ROOT).hashCode() & 255));
    }

    private static void requireTransaction() {
        if (!TransactionSynchronizationManager.isActualTransactionActive())
            throw new IllegalStateException("单据锁必须在事务中使用");
    }
}
