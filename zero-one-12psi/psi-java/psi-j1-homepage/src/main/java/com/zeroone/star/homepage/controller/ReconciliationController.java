package com.zeroone.star.homepage.controller;

import com.zeroone.star.project.components.user.UserDTO;
import com.zeroone.star.project.components.user.UserHolder;
import com.zeroone.star.project.vo.JsonVO;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.*;

/** Reconcile by internal keys. Never infer a missing receipt from a matching display number. */
@RestController
@RequestMapping("/homepage/system/reconciliation")
public class ReconciliationController {
    private final UserHolder users;
    private final JdbcTemplate db;
    public ReconciliationController(UserHolder users, JdbcTemplate db) {
        this.users = users;
        this.db = db;
    }

    private void authorize() {
        UserDTO actor;
        try { actor = users.getCurrentUser(); }
        catch (Exception e) { throw new ResponseStatusException(HttpStatus.UNAUTHORIZED); }
        if (actor == null || actor.getId() == null)
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        if (db.queryForObject("SELECT COUNT(*) FROM `user` WHERE id=? AND role='0'",Integer.class,actor.getId()) != 1)
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "仅系统管理员可以核对全库数据");
    }

    private static final String[][] documents = {
        {"bor","采购订单"}, {"buy","采购单","purchase","purchase"},
        {"bre","采购退货单","purchase_return","return"}, {"sor","销售订单"},
        {"sell","销售单","sale","sale"}, {"sre","销售退货单","sale_return","return"},
        {"imy","收款单","receipt","receipt"}, {"omy","付款单","payment","payment"}
    };

    // Every identifier is a server-side constant. Only the selected check and page are supplied by the client.
    private String query(String kind) {
        List<String> parts = new ArrayList<>();
        switch (kind) {
            case "lines":
            case "proof":
                for (String[] d : documents) {
                    String from = "SELECT '"+d[1]+"' AS subject,h.id AS recordId,h.number AS label,";
                    if ("lines".equals(kind)) {
                        if ("imy".equals(d[0]) || "omy".equals(d[0])) continue;
                        parts.add(from+"IF(h.examine=1,'已审核但缺少明细','缺少明细') AS reason FROM "+d[0]
                            +" h WHERE NOT EXISTS(SELECT 1 FROM "+d[0]+"_info i WHERE i.pid=h.id)");
                        parts.add("SELECT '"+d[1]+"明细' AS subject,i.id AS recordId,i.pid AS label,'原单不存在' AS reason FROM "
                            +d[0]+"_info i WHERE NOT EXISTS(SELECT 1 FROM "+d[0]+" h WHERE h.id=i.pid)");
                    } else if (d.length==4) {
                        parts.add(from+"'已审核但缺入账凭据' AS reason FROM "+d[0]
                            +" h WHERE h.examine=1 AND NOT EXISTS(SELECT 1 FROM psi_"+d[2]+"_posting p WHERE p."+d[3]+"_id=h.id)");
                    }
                }
                return String.join(" UNION ALL ",parts);
            case "execution":
                // Compare quantities per original line, not per product. Multiple lines may share a SKU.
                for (String[] link : new String[][] {
                    {"bor","buy","handle","采购订单"}, {"sor","sell","handle","销售订单"},
                    {"buy","bre","retreat","采购单退货"}, {"sell","sre","retreat","销售单退货"}
                }) {
                    String original=link[0], downstream=link[1], field="COALESCE(i."+link[2]+",0)";
                    parts.add("SELECT '"+link[3]+"' subject,h.id recordId,h.number label," +
                            " CONCAT('商品行 ',i.id,' · 原数量 ',i.nums,' · 已记录 ',"+field+",' · 审核单据合计 ',COALESCE(p.qty,0)) reason" +
                            " FROM "+original+"_info i JOIN "+original+" h ON h.id=i.pid" +
                            " LEFT JOIN (SELECT l.source line_id,d.source source_id,SUM(l.nums) qty FROM "+downstream+"_info l" +
                            " JOIN "+downstream+" d ON d.id=l.pid WHERE d.examine=1 AND d.source NOT IN ('','0')" +
                            " GROUP BY l.source,d.source) p ON p.line_id=i.id AND p.source_id=h.id" +
                            " WHERE "+field+"<>COALESCE(p.qty,0) OR "+field+">i.nums OR "+field+"<0");
                }
                return String.join(" UNION ALL ",parts);
            case "settlements":
                for (String[] entry : new String[][] {{"buy","采购应付"},{"sell","销售应收"},{"bre","采购退款"},{"sre","销售退款"}}) {
                    String table=entry[0];
                    parts.add("SELECT '"+entry[1]+"' subject,h.id recordId,h.number label," +
                            " CONCAT('实际金额 ',h.actual,' · 已核销 ',COALESCE(b.paid,0),' · 请核对核销状态与原单') reason" +
                            " FROM "+table+" h LEFT JOIN (SELECT pid,SUM(money) paid FROM "+table+"_bill GROUP BY pid) b ON b.pid=h.id" +
                            " WHERE h.examine=1 AND (COALESCE(b.paid,0) NOT BETWEEN 0 AND h.actual" +
                            " OR (h.actual>0 AND COALESCE(h.nucleus,-1)<>CASE WHEN COALESCE(b.paid,0)=0 THEN 0" +
                            " WHEN b.paid=h.actual THEN 2 ELSE 1 END))");
                }
                return String.join(" UNION ALL ",parts);
            case "movements":
                return "SELECT '库存流水' subject,r.id recordId,CONCAT(COALESCE(g.name,r.goods),' / ',COALESCE(w.name,r.warehouse)) label," +
                        " CONCAT('账面数量 ',r.nums,' · 流水净数量 ',COALESCE(t.qty,0),' · 请核对期初记录和出入库明细') reason" +
                        " FROM room r LEFT JOIN goods g ON g.id=r.goods LEFT JOIN warehouse w ON w.id=r.warehouse" +
                        " LEFT JOIN (SELECT pid,SUM(IF(direction=1,nums,-nums)) qty FROM room_info GROUP BY pid) t ON t.pid=r.id" +
                        " WHERE r.nums<>COALESCE(t.qty,0)" +
                        " UNION ALL SELECT '库存流水',i.id,i.pid,'所属库存记录不存在' FROM room_info i LEFT JOIN room r ON r.id=i.pid WHERE r.id IS NULL";
            case "stock":
                return "SELECT '库存' AS subject,r.id AS recordId,CONCAT(COALESCE(g.name,r.goods,'未填商品'),' / ',COALESCE(w.name,r.warehouse,'未填仓库')) AS label,"
                    +" CONCAT_WS(' · ',IF(g.id IS NULL,'商品失联',NULL),IF(w.id IS NULL,'仓库失联',NULL),"
                    +" IF(r.nums<0,'负库存',NULL),IF(g.type=1 AND r.nums<>0,'服务商品有库存',NULL),CONCAT('数量 ',r.nums)) AS reason"
                    +" FROM room r LEFT JOIN goods g ON g.id=r.goods LEFT JOIN warehouse w ON w.id=r.warehouse"
                    +" WHERE g.id IS NULL OR w.id IS NULL OR r.nums<0 OR (g.type=1 AND r.nums<>0)";
            case "cash":
                return "SELECT '资金账户' AS subject,a.id AS recordId,a.name AS label,"
                    +" CONCAT('现有余额 ',a.balance,' · 按流水复算 ',a.initial+COALESCE(t.changeAmount,0)) AS reason"
                    +" FROM account a LEFT JOIN (SELECT pid,SUM(IF(direction=1,money,-money)) AS changeAmount FROM account_info GROUP BY pid) t ON a.id=t.pid"
                    +" WHERE a.initial+COALESCE(t.changeAmount,0)<>a.balance"
                    +" UNION ALL SELECT '资金流水',i.id,i.pid,'所属账户不存在' FROM account_info i LEFT JOIN account a ON a.id=i.pid WHERE a.id IS NULL";
            case "roles":
                return "SELECT '账号' AS subject,u.id AS recordId,u.`user` AS label,'原角色失效，请核对岗位后分配角色' AS reason"
                    +" FROM `user` u LEFT JOIN role r ON u.role=r.id WHERE (u.role IS NULL OR u.role<>'0') AND r.id IS NULL";
            case "supply":
                return "SELECT '供货关系' AS subject,l.goods AS recordId,CONCAT(COALESCE(g.name,l.goods),' / ',COALESCE(s.name,l.supplier)) AS label,"
                    +" '供货组织与供应商不匹配或档案失联' AS reason FROM psi_goods_supplier l LEFT JOIN supplier s ON l.supplier=s.id"
                    +" LEFT JOIN goods g ON l.goods=g.id LEFT JOIN frame f ON f.id=l.frame"
                    +" WHERE l.enabled=1 AND (s.id IS NULL OR g.id IS NULL OR f.id IS NULL OR s.frame IS NULL OR s.frame NOT IN (l.frame,'0'))";
            case "numbers":
                for (String[] d : documents) parts.add(duplicates(d[0],d[1]));
                for (String[] d : new String[][]{{"customer","客户"},{"supplier","供应商"},{"goods","商品"},{"account","资金账户"},{"warehouse","仓库"}})
                    parts.add(duplicates(d[0],d[1]));
                return String.join(" UNION ALL ",parts);
            default: throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "未知核对项目");
        }
    }

    private String duplicates(String table,String title) {
        return "SELECT '"+title+"' AS subject,h.id AS recordId,h.number AS label,'同类编号重复，请按记录 ID 区分' AS reason FROM "
            +table+" h JOIN (SELECT TRIM(number) AS n FROM "+table
            +" WHERE TRIM(number)<>'' GROUP BY TRIM(number) HAVING COUNT(*)>1) d ON TRIM(h.number)=d.n";
    }

    @GetMapping
    @Transactional(readOnly=true)
    public JsonVO<Map<String,Object>> check(@RequestParam String kind, @RequestParam(defaultValue="1") int page) {
        authorize();
        if (page<1 || page>1000000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        String from=" FROM ("+query(kind)+") auditRows";
        Map<String,Object> result = new LinkedHashMap<>();
        result.put("total",db.queryForObject("SELECT COUNT(*)"+from, Long.class));
        result.put("rows",db.queryForList("SELECT *"+from+" ORDER BY subject,recordId,label LIMIT 25 OFFSET ?",(page-1)*25));
        return JsonVO.success(result);
    }
}
