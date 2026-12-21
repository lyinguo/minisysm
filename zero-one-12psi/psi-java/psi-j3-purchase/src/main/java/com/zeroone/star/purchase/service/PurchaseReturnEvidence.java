package com.zeroone.star.purchase.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.util.DigestUtils;

import java.nio.charset.StandardCharsets;
import java.util.*;

/** Use the same immutable posting facts for read-only diagnostics and the locked command. */
@Service
public class PurchaseReturnEvidence {
    private final JdbcTemplate db;
    private static final String MISSING = "已审核，但缺少当时的入账记录，无法安全撤销。请核对原采购单、出库和退款流水，勿重复退货。";
    private static final String CHANGED = "退货单内容与审核时不一致。请核对原退货单和商品明细，勿重复入账。";
    private static final String JOURNAL_CHANGED = "库存、退款或核销流水与审核时不一致。请先核对后续单据和资金流水。";
    private static final String UNEXPECTED = "单据未审核却已有入账记录。请核对出库和退款流水，勿再次审核。";
    private static final String SETTLED = "单据未审核却已有核销状态。请财务核对退款和核销记录，勿重复退货。";
    private static final List<String> TABLES = Arrays.asList("room_info","batch_info","serial_info","serve_info","account_info","summary","bre_bill");

    public PurchaseReturnEvidence(JdbcTemplate db) { this.db = db; }

    // Keep the exact legacy encoding and table order so existing receipts remain verifiable.
    private String digest(List<Map<String,Object>> rows){
        StringBuilder canonical=new StringBuilder();
        for(Map<String,Object> row:rows){canonical.append('{');for(String key:new TreeSet<>(row.keySet())){String value=Objects.toString(row.get(key),"<null>");canonical.append(key.length()).append(':').append(key).append(value.length()).append(':').append(value);}canonical.append('}');}
        return DigestUtils.md5DigestAsHex(canonical.toString().getBytes(StandardCharsets.UTF_8));
    }
    String fingerprint(Map<String,Object> head,List<Map<String,Object>> lines){
        Map<String,Object> immutable=new LinkedHashMap<>(head);immutable.remove("examine");immutable.remove("nucleus");
        immutable.keySet().removeIf(key->key.endsWith("_state"));List<Map<String,Object>> rows=new ArrayList<>();rows.add(immutable);rows.addAll(lines);return digest(rows);
    }

    private Map<String,List<Map<String,Object>>> grouped(String table, List<String> ids, boolean lock) {
        boolean byParent = table.equals("bre_info") || table.equals("bre_bill");
        String key = byParent ? "pid" : "class";
        // Chronological cost replay can legitimately change bct/uct and running balances.
        String columns = table.equals("summary")
                ? "id,pid,type,`class`,info,time,goods,attr,warehouse,batch,mfd,serial,direction,price,nums" : "*";
        String sql = "SELECT " + columns + " FROM " + table + " WHERE " + (byParent ? "" : "type='bre' AND ")
                + "`" + key + "` IN (" + placeholders(ids) + ") ORDER BY `" + key + "`,id" + (lock ? " FOR UPDATE" : "");
        Map<String,List<Map<String,Object>>> groups = new HashMap<>();
        for (Map<String,Object> row : db.queryForList(sql, ids.toArray())) {
            groups.computeIfAbsent(row.get(key).toString(), ignored -> new ArrayList<>()).add(row);
        }
        return groups;
    }

    private String placeholders(List<String> ids) {
        return String.join(",", Collections.nCopies(ids.size(), "?"));
    }

    private Map<String,String> ledgerFingerprints(List<String> ids, boolean lock) {
        Map<String,List<Map<String,Object>>> ledgers = new HashMap<>();
        for (String id : ids) ledgers.put(id, new ArrayList<>());
        for (String table : TABLES) {
            Map<String,List<Map<String,Object>>> rows = grouped(table, ids, lock);
            for (String id : ids) {
                ledgers.get(id).add(Collections.singletonMap("table", table));
                ledgers.get(id).addAll(rows.getOrDefault(id, Collections.emptyList()));
            }
        }
        Map<String,String> result = new HashMap<>();
        ledgers.forEach((id, rows) -> result.put(id, digest(rows)));
        return result;
    }

    String lockedLedger(String id) {
        return ledgerFingerprints(Collections.singletonList(id), true).get(id);
    }

    private String stateReason(Map<String,Object> head, boolean hasMarker) {
        String approved = String.valueOf(head.get("approval_state"));
        if ("1".equals(approved)) return hasMarker ? null : MISSING;
        if (!"0".equals(approved)) return "审核状态异常，请核对原退货记录。";
        if (hasMarker) return UNEXPECTED;
        if (!"0".equals(String.valueOf(head.get("settlement_state")))) return SETTLED;
        return null;
    }

    void require(Map<String,Object> head, List<Map<String,Object>> lines, List<Map<String,Object>> markers) {
        String reason = stateReason(head, !markers.isEmpty());
        String id = head.get("id").toString();
        if (reason == null && !markers.isEmpty()) {
            Map<String,Object> marker = markers.get(0);
            if (!fingerprint(head, lines).equals(marker.get("fingerprint"))) reason = CHANGED;
            else if (!lockedLedger(id).equals(marker.get("ledger_fingerprint"))) reason = JOURNAL_CHANGED;
        }
        if (reason != null) throw new IllegalStateException("退货单【" + head.get("number") + "】" + reason);
    }

    /** The caller has already scoped the page and opened a repeatable-read transaction.
     * No marker or journal contents are exposed to the browser. */
    void describe(List<Map<String,Object>> documents) {
        if (documents.isEmpty()) return;
        List<String> ids = new ArrayList<>();
        Map<String,Map<String,Object>> byId = new LinkedHashMap<>();
        for (Map<String,Object> row : documents) {
            String id = row.get("id").toString();
            ids.add(id);
            byId.put(id, row);
        }
        Map<String,Map<String,Object>> markers = new HashMap<>();
        for (Map<String,Object> marker : db.queryForList("SELECT * FROM psi_purchase_return_posting WHERE return_id IN ("
                + placeholders(ids) + ")", ids.toArray())) {
            markers.put(marker.get("return_id").toString(), marker);
        }
        List<String> verify = new ArrayList<>();
        byId.forEach((id, row) -> {
            String reason = stateReason(row, markers.containsKey(id));
            if (reason != null) row.put("postingBlock", reason);
            else if (markers.containsKey(id)) verify.add(id);
        });
        if (verify.isEmpty()) return;
        Map<String,List<Map<String,Object>>> lines = grouped("bre_info", verify, false);
        Map<String,String> ledgers = ledgerFingerprints(verify, false);
        // Use raw columns only. Supplier names, aliases and calculated UI fields aren't posting facts.
        for (Map<String,Object> head : db.queryForList("SELECT * FROM bre WHERE id IN (" + placeholders(verify) + ")", verify.toArray())) {
            String id = head.get("id").toString();
            Map<String,Object> marker = markers.get(id);
            if (!fingerprint(head, lines.getOrDefault(id, Collections.emptyList())).equals(marker.get("fingerprint")))
                byId.get(id).put("postingBlock", CHANGED);
            else if (!ledgers.get(id).equals(marker.get("ledger_fingerprint")))
                byId.get(id).put("postingBlock", JOURNAL_CHANGED);
        }
    }
}
