package com.zeroone.star.basic_information.service;

import java.util.*;

/** The task list follows live documents. A handoff never rewrites the document creator. */
final class TaskSources {
    private static final Map<String, String> QUERIES = new LinkedHashMap<>();
    static {
        master("supplier", "供应商", "维护供货关系", true);
        master("customer", "客户", "跟进客户", true);
        master("warehouse", "仓库", "管理仓库", false);
        master("account", "资金账户", "管理账户", false);
        document("bor", "采购订单", "supplier", "CASE WHEN d.state=3 THEN '已关闭' " +
                "WHEN d.examine=0 THEN IF(EXISTS(SELECT 1 FROM psi_purchase_submission q WHERE q.order_id=d.id),'待审核','待送审') " +
                "WHEN d.state=2 THEN '已收货' WHEN d.state=1 THEN '部分收货' ELSE '待收货' END");
        document("sor", "销售订单", "customer", "CASE WHEN d.state=3 THEN '已关闭' " +
                "WHEN d.examine=0 THEN '待审核' WHEN d.state=2 THEN '已发货' " +
                "WHEN d.state=1 THEN '部分发货' ELSE '待发货' END");
        document("buy", "采购单", "supplier", settlement("待付款"));
        document("sell", "销售单", "customer", settlement("待收款"));
        document("bre", "采购退货单", "supplier", settlement("待收退款"));
        document("sre", "销售退货单", "customer", settlement("待退客户款"));
        document("entry", "其他入库单", "supplier", null);
        document("extry", "其他出库单", "customer", null);
        document("swap", "调拨单", null, null);
        document("ice", "其他收入单", "customer", null);
        document("oce", "其他支出单", "supplier", null);
        document("imy", "收款单", "customer", null);
        document("omy", "付款单", "supplier", null);
        document("allot", "转账单", null, null);
        document("bill", "核销单", null, null);
        QUERIES.put("count", "SELECT 'count' kind,'库存盘点' category,d.id,d.number code,'库存盘点' title," +
                "IF(d.state=0,'待盘点','已完成') stage,NULL defaultOwner,d.time stamp FROM psi_inventory_count d");
    }

    private static String settlement(String pending) {
        return "CASE WHEN d.examine=0 THEN '待审核' WHEN d.nucleus=2 OR d.money>=d.actual " +
                "THEN '已结清' ELSE '" + pending + "' END";
    }

    static boolean partner(String kind) {
        return "supplier".equals(kind) || "customer".equals(kind);
    }

    private static void master(String kind, String category, String stage, boolean owned) {
        QUERIES.put(kind, "SELECT '" + kind + "' kind,'" + category + "' category,d.id,d.number code," +
                "d.name title,'" + stage + "' stage," + (owned ? "d.user" : "NULL") +
                " defaultOwner,NULL stamp FROM `" + kind + "` d");
    }

    private static void document(String kind, String category, String partner, String stage) {
        String title = partner == null ? "'" + category + "'" : "COALESCE(NULLIF(p.name,''),'" + category + "')";
        String join = partner == null ? "" : " LEFT JOIN " + partner + " p ON p.id=d." + partner;
        String owner = "NULL";
        if ("bor".equals(kind) || "buy".equals(kind) || "bre".equals(kind)
                || "sor".equals(kind) || "sell".equals(kind) || "sre".equals(kind)) owner = "p.user";
        QUERIES.put(kind, "SELECT '" + kind + "' kind,'" + category + "' category,d.id,d.number code," +
                title + " title," + (stage == null ? "IF(d.examine=0,'待审核','已审核')" : stage) +
                " stage," + owner + " defaultOwner,d.time stamp FROM `" + kind + "` d" + join);
    }

    static String select(String kind) {
        if (kind == null || kind.isEmpty()) return String.join(" UNION ALL ", QUERIES.values());
        if (!QUERIES.containsKey(kind)) throw new IllegalArgumentException("未知任务类型");
        return QUERIES.get(kind);
    }

    private TaskSources() { }
}
