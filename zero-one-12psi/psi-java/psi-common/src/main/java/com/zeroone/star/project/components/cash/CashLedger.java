package com.zeroone.star.project.components.cash;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.zeroone.star.project.components.user.DatabaseResourcePermission;
import com.zeroone.star.project.components.user.UserHolder;
import lombok.AllArgsConstructor;
import lombok.Data;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.security.MessageDigest;
import java.time.LocalDateTime;
import java.util.*;

/** Funds are moved only by review. Legacy documents without matching evidence are read-only. */
public class CashLedger {
    public enum Kind {
        TRANSFER("allot", "/allot", null),
        INCOME("ice", "/finance/other-income", "customer"),
        EXPENSE("oce", "/finance/other-expense", "supplier");
        final String table, path, partner;
        Kind(String table, String path, String partner) {
            this.table = table;
            this.path = path;
            this.partner = partner;
        }
        String action(String name) {
            if (this != TRANSFER) return path + "/" + name;
            switch (name) {
                case "add": return path + "/addAllot";
                case "list": return path + "/getAllotList";
                case "examine": return path + "/examineAllots";
                case "batch-delete": return path + "/deleteAllots";
                default: return path + "/updateAllot";
            }
        }
    }

    @Data @AllArgsConstructor
    public static class Line {
        // First reference is the source account or income/expense category.
        private String ref, target;
        private BigDecimal money;
        private String note, settle;
    }
    @Data @AllArgsConstructor
    public static class Draft {
        private String number;
        private LocalDateTime time;
        private String frame, person, partner, account;
        private BigDecimal total, actual, money;
        private String file, note;
        private List<Line> lines;
    }

    private static final String NEW = "资金草稿 v1";
    private static final String LEGACY = "历史单据或入账凭据不一致，请先核对账户流水，不能自动处理";
    private final JdbcTemplate db;
    private final UserHolder users;
    private final ObjectMapper json;
    public CashLedger(JdbcTemplate db, UserHolder users, ObjectMapper json) {
        this.db = db;
        this.users = users;
        this.json = json;
    }
    private static String id() { return UUID.randomUUID().toString().replace("-", ""); }
    private static String str(Object value) { return value == null ? "" : value.toString(); }
    private static boolean yes(Object v) { return Boolean.TRUE.equals(v) || "1".equals(str(v)); }
    private static BigDecimal amount(Object v) { return new BigDecimal(str(v)); }
    private static void require(boolean condition, String reason) {
        if (!condition) throw new IllegalArgumentException(reason);
    }
    private static void positive(BigDecimal n) {
        require(n != null && n.signum() > 0 && n.stripTrailingZeros().scale() <= 4
                && n.compareTo(new BigDecimal("100000000")) < 0, "每行金额必须大于零、小于一亿元，最多四位小数");
    }
    private static void changed(int rows) { require(rows == 1, "单据或余额已发生变化，请刷新后重试"); }
    private Map<String,Object> actor(Kind kind, String action) {
        String uid;
        try { uid = users.getCurrentUser().getId(); }
        catch (Exception e) { throw new IllegalArgumentException("登录失效，请重新登录"); }
        List<Map<String,Object>> rows = db.queryForList("SELECT id,frame,role FROM `user` WHERE id=?",uid);
        require(rows.size()==1, "账号不可用");
        Map<String,Object> actor = rows.get(0);
        String role = str(actor.get("role")), frame = str(actor.get("frame"));
        require("0".equals(role) || DatabaseResourcePermission.allowed(db,role,kind.action(action)), "没有此项资金操作权限");
        require(!frame.isEmpty() && !"0".equals(frame), "请先为账号设置所属组织");
        return actor;
    }
    private void lock(Kind kind) {
        db.update("INSERT IGNORE INTO psi_document_write_lock(scope) VALUES(?)", kind.table);
        db.queryForObject("SELECT scope FROM psi_document_write_lock WHERE scope=? FOR UPDATE",String.class,kind.table);
    }
    private void openPeriod(Object time) {
        require(db.queryForList("SELECT id FROM period WHERE date>=DATE(?) LIMIT 1 FOR UPDATE",time).isEmpty(),
                "该日期已经结账，不能更改资金单据");
    }
    private void history(Kind kind, String doc, Object user, String action) {
        changed(db.update("INSERT INTO record(id,type,source,time,`user`,info) VALUES(?,?,?,NOW(),?,?)",
                id(),kind.table,doc,user,action));
    }
    private void checkRef(String table, String key, String frame) {
        if (str(key).isEmpty()) return;
        require(db.queryForList("SELECT id FROM "+table+" WHERE id=? AND frame IN ('0',?) FOR UPDATE",
                key,frame).size()==1, "关联资料不存在或不属于当前组织");
    }
    private Map<String,BigDecimal> balances(Set<String> accounts, String frame) {
        Map<String,BigDecimal> result = new TreeMap<>();
        for (String key : new TreeSet<>(accounts)) {
            List<Map<String,Object>> rows = db.queryForList(
                    "SELECT id,balance FROM account WHERE id=? AND frame IN ('0',?) FOR UPDATE",key,frame);
            require(rows.size()==1 && key.equals(rows.get(0).get("id")) && rows.get(0).get("balance")!=null,
                    "请使用本组织或公共的有效资金账户");
            result.put(key,amount(rows.get(0).get("balance")));
        }
        return result;
    }
    @Transactional(readOnly=true)
    public Map<String,Object> options(Kind kind) {
        Map<String,Object> user=actor(kind,"add");
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("frame",user.get("frame"));
        result.put("user",user.get("id"));
        result.put("accounts",db.queryForList("SELECT id,number,name,balance FROM account WHERE frame IN ('0',?) AND balance IS NOT NULL ORDER BY number,id",user.get("frame")));
        result.put("people",db.queryForList("SELECT id,number,name FROM people WHERE frame IN ('0',?) ORDER BY name,id",user.get("frame")));
        if (kind!=Kind.TRANSFER) {

            result.put("categories",db.queryForList("SELECT id,name FROM iet WHERE type=? ORDER BY sort,id",kind==Kind.INCOME?0:1));
        }
        return result;
    }

    @Transactional(rollbackFor=Exception.class)
    public String save(Kind kind, String existing, Draft d) {
        boolean update=!str(existing).isEmpty();
        Map<String,Object> actor=actor(kind,update ? (kind==Kind.INCOME?"revise":"update") : "add");
        String frame=str(actor.get("frame")), table=kind.table;
        require((update && d.frame==null) || frame.equals(d.frame),"不能替其他组织制单");
        require(d.time!=null && d.number!=null && !d.number.trim().isEmpty() && d.number.length()<=32,"单据日期或编号有误");
        require(d.lines!=null && !d.lines.isEmpty() && d.lines.size()<=200, "请填写 1 至 200 行明细");
        lock(kind);
        openPeriod(Timestamp.valueOf(d.time));
        String doc=update?existing:id();
        if (update) {
            Map<String,Object> old=header(kind,doc,frame);
            verify(kind,old);
            require(!yes(old.get("examine")), "已审核，请先反审核");
            require(d.number.equals(old.get("number")), "不能修改单据编号");
            if (d.file==null) d.file=str(old.get("file"));
        }
        require(db.queryForList("SELECT id FROM "+table+" WHERE number=? AND id<>? FOR UPDATE",d.number.trim(),doc).isEmpty(),
                "该编号已存在，请查单确认，勿重复保存");
        checkRef("people",d.person,frame);
        Set<String> accounts=new TreeSet<>();
        BigDecimal total=BigDecimal.ZERO;
        if (kind!=Kind.TRANSFER) {
            checkRef(kind.partner,d.partner,frame);
            accounts.add(str(d.account));
        }
        for (Line line:d.lines) {
            require(line!=null,"单据明细不完整");
            positive(line.money);
            total=total.add(line.money);
            if (kind==Kind.TRANSFER) {
                require(!str(line.ref).equalsIgnoreCase(str(line.target)),"转出、转入账户不能相同");
                accounts.add(str(line.ref));
                accounts.add(str(line.target));
            } else {
                require(db.queryForList("SELECT id FROM iet WHERE id=? AND type=? FOR UPDATE",
                        line.ref,kind==Kind.INCOME?0:1).size()==1,"收支类别不存在或收支方向有误");
            }
        }
        require(d.total!=null && total.compareTo(d.total)==0, "单据合计与明细不一致");
        balances(accounts,frame);
        if (update) db.update("DELETE FROM "+table+"_info WHERE pid=?",doc);
        if (kind==Kind.TRANSFER) {
            if (update) changed(db.update("UPDATE allot SET time=?,total=?,people=?,file=?,data=? WHERE id=?",
                    d.time,total,d.person,d.file,d.note,doc));
            else changed(db.update("INSERT INTO allot(id,frame,time,number,total,people,file,data,examine,`user`) VALUES(?,?,?,?,?,?,?,?,0,?)",
                    doc,frame,d.time,d.number.trim(),total,d.person,d.file,d.note,actor.get("id")));
            for (Line line:d.lines) changed(db.update("INSERT INTO allot_info(id,pid,account,tat,money,settle,data) VALUES(?,?,?,?,?,?,?)",
                    id(),doc,line.ref,line.target,line.money,line.settle,line.note));
        } else {
            require(d.actual!=null && d.money!=null && total.compareTo(d.actual)==0 && total.compareTo(d.money)==0,
                    "其他收支请按本次实际收付全额登记，货款请使用收款单或付款单");
            if (update) changed(db.update("UPDATE "+table+" SET time=?,total=?,actual=?,money=?,account=?,people=?,file=?,data=?,"+kind.partner+"=? WHERE id=?",
                    d.time,total,total,total,d.account,d.person,d.file,d.note,d.partner,doc));
            else changed(db.update("INSERT INTO "+table+"(id,frame,time,number,total,actual,money,account,people,file,data,"+kind.partner+",examine,nucleus,`user`) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0,0,?)",
                    doc,frame,d.time,d.number.trim(),total,total,total,d.account,d.person,d.file,d.note,d.partner,actor.get("id")));
            for (Line line:d.lines) changed(db.update("INSERT INTO "+table+"_info(id,pid,iet,money,data"+
                    (kind==Kind.EXPENSE?",source":"")+") VALUES(?,?,?,?,?"+(kind==Kind.EXPENSE?",'0'":"")+")",
                    id(),doc,line.ref,line.money,line.note));
        }
        history(kind,doc,actor.get("id"),update?"修改资金草稿":NEW);
        Map<String,Object> row=header(kind,doc,frame);
        changed(db.update("UPDATE "+table+" SET more=? WHERE id=?",evidence(kind,row,entries(kind,doc),Collections.emptyList(),id()),doc));
        return doc;
    }

    private Map<String,Object> header(Kind k,String doc,String frame) {
        List<Map<String,Object>> rows=db.queryForList("SELECT * FROM "+k.table+" WHERE id=? AND frame=? FOR UPDATE",doc,frame);
        require(rows.size()==1 && doc.equals(rows.get(0).get("id")),"单据不存在或不属于当前组织");
        return rows.get(0);
    }
    private List<Map<String,Object>> entries(Kind k,String doc) {
        return db.queryForList("SELECT * FROM "+k.table+"_info WHERE pid=? ORDER BY id FOR UPDATE",doc);
    }
    private List<Map<String,Object>> journal(Kind k,String doc) {
        return db.queryForList("SELECT * FROM account_info WHERE type=? AND `class`=? ORDER BY id FOR UPDATE",k.table,doc);
    }

    // Compare a snapshot of the actual persisted rows, including exact posting IDs.
    // The client cannot supply this field or opt a pre-existing document into automatic reversal.
    private Map<String,String> snapshot(Map<String,Object> row) {
        Map<String,String> result=new TreeMap<>();
        row.forEach((key,value)->{
            if (!"more".equalsIgnoreCase(key)) result.put(key,value==null?null:value.toString());
        });
        return result;
    }
    private String evidence(Kind k,Map<String,Object> head,List<Map<String,Object>> rows,List<Map<String,Object>> journal,String revision) {
        List<Object> parts=new ArrayList<>();
        parts.add(k.table);
        parts.add(snapshot(head));
        rows.forEach(row->parts.add(snapshot(row)));
        journal.forEach(row->parts.add(snapshot(row)));
        parts.add(revision);
        try {
            byte[] digest=MessageDigest.getInstance("SHA-256").digest(json.writeValueAsBytes(parts));
            Map<String,String> proof=new TreeMap<>();
            proof.put("revision",revision);
            proof.put("cashV1",Base64.getEncoder().encodeToString(digest));
            return json.writeValueAsString(proof);
        }
        catch (Exception e) { throw new IllegalStateException("资金凭据生成失败",e); }
    }
    private List<Map<String,Object>> verify(Kind k,Map<String,Object> head) {
        String doc=str(head.get("id"));
        openPeriod(head.get("time"));
        require(!db.queryForList("SELECT id FROM record WHERE type=? AND source=? AND info=? FOR UPDATE",
                k.table,doc,NEW).isEmpty(),LEGACY);
        List<Map<String,Object>> rows=entries(k,doc);
        List<Map<String,Object>> journal=journal(k,doc);
        int expected=yes(head.get("examine")) ? (k==Kind.TRANSFER ? 2*rows.size() : 1) : 0;
        require(!rows.isEmpty() && journal.size()==expected &&
                evidence(k,head,rows,journal,version(head)).equals(head.get("more")),LEGACY);
        if (k!=Kind.TRANSFER) {
            require(db.queryForList("SELECT id FROM "+k.table+"_bill WHERE pid=? FOR UPDATE",doc).isEmpty(),
                    "已有核销记录，请先核对下游单据");
        }
        return rows;
    }
    private List<String> ids(List<String> values) {
        require(values!=null && !values.isEmpty() && values.size()<=200 &&
                values.stream().noneMatch(v->v==null || v.trim().isEmpty()),"请选择有效单据");
        SortedSet<String> sorted=new TreeSet<>(values);
        require(sorted.size()==values.size(),"同一张单据不能重复提交");
        return new ArrayList<>(sorted);
    }
    @Transactional(rollbackFor=Exception.class)
    public List<String> delete(Kind k,List<String> values) {
        return delete(k,values,null);
    }
    @Transactional(rollbackFor=Exception.class)
    public List<String> delete(Kind k,List<String> values,String revision) {
        Map<String,Object> actor=actor(k,"batch-delete");
        lock(k);
        for (String doc:ids(values)) {
            Map<String,Object> head=header(k,doc,str(actor.get("frame")));
            verify(k,head);
            if (revision!=null) require(revision.equals(version(head)),"单据已变化，请重新核对");
            require(!yes(head.get("examine")),"已审核单据不能删除");
            db.update("DELETE FROM "+k.table+"_info WHERE pid=?",doc);
            changed(db.update("DELETE FROM "+k.table+" WHERE id=? AND examine=0",doc));
            history(k,doc,actor.get("id"),"删除资金草稿");
        }
        return values;
    }

    private static class Movement {
        final String account;
        final BigDecimal delta;
        Movement(Object account,BigDecimal delta) { this.account=str(account); this.delta=delta; }
    }
    private List<Movement> movements(Kind k,Map<String,Object> head,List<Map<String,Object>> rows) {
        List<Movement> result=new ArrayList<>();
        if (k==Kind.TRANSFER) {
            for (Map<String,Object> row:rows) {
                BigDecimal money=amount(row.get("money"));
                result.add(new Movement(row.get("account"),money.negate()));
                result.add(new Movement(row.get("tat"),money));
            }
        } else {
            BigDecimal money=amount(head.get("money"));
            result.add(new Movement(head.get("account"),k==Kind.INCOME?money:money.negate()));
        }
        return result;
    }
    @Transactional(rollbackFor=Exception.class)
    public List<String> review(Kind k,List<String> values,boolean approve,String revision) {
        Map<String,Object> actor=actor(k,"examine");
        String frame=str(actor.get("frame"));
        lock(k);
        for (String doc:ids(values)) {
            Map<String,Object> head=header(k,doc,frame);
            List<Map<String,Object>> rows=verify(k,head);
            if (revision!=null) require(revision.equals(version(head)), "单据已变化，请重新查单核对");
            if (yes(head.get("examine"))==approve) continue;
            List<Movement> movements=movements(k,head,rows);
            Map<String,BigDecimal> deltas=new TreeMap<>();
            for (Movement m:movements) deltas.merge(m.account,approve?m.delta:m.delta.negate(),BigDecimal::add);
            Map<String,BigDecimal> before=balances(deltas.keySet(),frame);
            for (Map.Entry<String,BigDecimal> item:deltas.entrySet()) {
                BigDecimal after=before.get(item.getKey()).add(item.getValue());
                require(after.signum()>=0,"账户余额不足，整批未入账");
                require(after.compareTo(new BigDecimal("1000000000000"))<0,"账户余额超出范围");
                if (item.getValue().signum()!=0) changed(db.update("UPDATE account SET balance=? WHERE id=?",after,item.getKey()));
            }
            if (approve) {
                for (Movement m:movements)
                    changed(db.update("INSERT INTO account_info(id,pid,type,`class`,time,direction,money) VALUES(?,?,?,?,?,?,?)",
                            id(),m.account,k.table,doc,head.get("time"),m.delta.signum()>0?1:0,m.delta.abs()));
            } else {
                require(db.update("DELETE FROM account_info WHERE type=? AND `class`=?",k.table,doc)==movements.size(),LEGACY);
            }
            String settled=k==Kind.TRANSFER?"":(approve?",nucleus=2":",nucleus=0");
            changed(db.update("UPDATE "+k.table+" SET examine=?"+settled+" WHERE id=? AND examine=?",approve?1:0,doc,approve?0:1));
            String proof=evidence(k,header(k,doc,frame),rows,journal(k,doc),id());
            changed(db.update("UPDATE "+k.table+" SET more=? WHERE id=?",proof,doc));
            history(k,doc,actor.get("id"),approve?"审核入账":"反审核撤销入账");
        }
        return values;
    }

    private String version(Map<String,Object> head) {
        try { return json.readTree(str(head.get("more"))).path("revision").asText(); }
        catch(Exception badProof) { throw new IllegalArgumentException(LEGACY); }
    }

    @Transactional
    public Map<String,Object> status(Kind k,String doc) {
        Map<String,Object> user=actor(k,"list");
        Map<String,Object> head=header(k,doc,str(user.get("frame")));
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("id",doc);
        result.put("number",head.get("number"));
        result.put("total",head.get("total"));
        result.put("approved",yes(head.get("examine")));
        String role=str(user.get("role"));
        result.put("canReview","0".equals(role) || DatabaseResourcePermission.allowed(db,role,k.action("examine")));
        result.put("canDelete","0".equals(role) || DatabaseResourcePermission.allowed(db,role,k.action("batch-delete")));
        try {
            List<Map<String,Object>> lines=verify(k,head);
            List<Map<String,Object>> changes=new ArrayList<>();
            for (Movement m:movements(k,head,lines)) {
                List<Map<String,Object>> accounts=db.queryForList("SELECT name,number FROM account WHERE id=? AND frame IN ('0',?)",
                        m.account,user.get("frame"));
                require(accounts.size()==1,"资金账户已失效，请核对账户资料");
                Map<String,Object> account=accounts.get(0);
                account.put("delta",m.delta);
                changes.add(account);
            }
            result.put("changes",changes);
            result.put("revision",version(head));
        } catch (IllegalArgumentException e) { result.put("reason",e.getMessage()); }
        return result;
    }
}
