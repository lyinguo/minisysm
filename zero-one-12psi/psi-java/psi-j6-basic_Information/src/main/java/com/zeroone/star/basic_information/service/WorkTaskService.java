package com.zeroone.star.basic_information.service;

import com.zeroone.star.project.components.user.UserDTO;
import com.zeroone.star.project.components.user.UserHolder;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import javax.annotation.PostConstruct;
import java.util.*;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;

@Service
public class WorkTaskService {
    private final JdbcTemplate db;
    private final UserHolder users;

    public WorkTaskService(JdbcTemplate db, UserHolder users) {
        this.db = db;
        this.users = users;
    }

    @PostConstruct
    public void prepare() {
        db.execute("CREATE TABLE IF NOT EXISTS psi_work_task (" +
                "kind VARCHAR(24) NOT NULL, source_id VARCHAR(64) NOT NULL, owner_id VARCHAR(32), " +
                "note VARCHAR(500) NOT NULL DEFAULT '', stage_at_follow VARCHAR(32), " +
                "updated_by VARCHAR(32) NOT NULL, updated_at DATETIME NOT NULL, revision BIGINT NOT NULL," +
                "PRIMARY KEY(kind,source_id),KEY task_owner(owner_id)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb3");
        db.execute("CREATE TABLE IF NOT EXISTS psi_task_reminder (" +
                "kind VARCHAR(24) NOT NULL,source_id VARCHAR(64) NOT NULL,due_on DATE,urgent TINYINT NOT NULL," +
                "PRIMARY KEY(kind,source_id)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb3");
    }

    private static final String CLOSED = "d.stage IN ('已审核','已结清','已完成','已关闭','已收货','已发货')";
    private static final String FOLLOWED = "COALESCE(t.stage_at_follow=d.stage AND t.updated_by=u.id AND t.note<>'',0)";
    private static final String MASTER = "d.kind IN ('supplier','customer','warehouse','account')";
    // A contact note can finish a directory reminder, never a pending transaction.
    private static final String OPEN = "NOT " + CLOSED + " AND (NOT " + MASTER +
            " OR NOT " + FOLLOWED + " OR r.due_on<=CURRENT_DATE)";
    private static final Map<String,String> QUEUES = new LinkedHashMap<>();
    static {
        QUEUES.put("overdue", "r.due_on<CURRENT_DATE");
        QUEUES.put("today", "r.due_on=CURRENT_DATE");
        QUEUES.put("approval", "d.stage='待审核'");
        QUEUES.put("receive", "d.stage IN ('待收货','部分收货')");
        QUEUES.put("ship", "d.stage IN ('待发货','部分发货')");
        QUEUES.put("collect", "d.stage IN ('待收款','待收退款')");
        QUEUES.put("pay", "d.stage IN ('待付款','待退客户款')");
    }

    private static final String PEOPLE = "SELECT u.id,u.user login,u.name,u.frame,f.name department," +
            "IF(u.role='0',1,0) isAdmin FROM `user` u JOIN frame f ON u.frame=f.id " +
            "LEFT JOIN role r ON r.id=u.role WHERE (u.role='0' OR r.id IS NOT NULL) AND TRIM(u.user)<>''";

    private Map<String,Object> actor() {
        UserDTO user;
        try { user = users.getCurrentUser(); }
        catch (Exception invalid) { throw new SecurityException(); }
        if (user == null || !StringUtils.hasText(user.getId())) throw new SecurityException();
        List<Map<String,Object>> found = db.queryForList(PEOPLE + " AND u.id=? AND u.user=?", user.getId(), user.getUsername());
        if (found.size() != 1) throw new SecurityException();
        return found.get(0);
    }

    private boolean isAdmin(Map<String,Object> actor) {
        return "1".equals(String.valueOf(actor.get("isAdmin")));
    }

    private String adminId() {
        List<String> ids = db.queryForList("SELECT id FROM `user` WHERE role='0' ORDER BY (user='admin') DESC,id LIMIT 1", String.class);
        if (ids.isEmpty()) throw new IllegalArgumentException("需要可用的管理员账号");
        return ids.get(0);
    }

    private String source(String kind) {
        // Customer and supplier assignments have one source of truth. Their orders
        // inherit it unless an administrator has explicitly delegated that order.
        return " FROM (" + TaskSources.select(kind) + ") d " +
                "LEFT JOIN psi_work_task t ON t.kind=d.kind AND t.source_id=d.id " +
                "LEFT JOIN (" + PEOPLE + ") p ON p.id=CASE WHEN d.kind IN ('customer','supplier') " +
                "THEN d.defaultOwner ELSE COALESCE(t.owner_id,d.defaultOwner) END " +
                "JOIN (" + PEOPLE + ") u ON u.id=COALESCE(p.id,?) " +
                "LEFT JOIN psi_task_reminder r ON r.kind=t.kind AND r.source_id=t.source_id AND " +
                FOLLOWED + " AND NOT " + CLOSED + " ";
    }

    private static final String FIELDS = "SELECT d.kind,d.id,d.title,d.code,d.category,d.stage,d.stamp," +
            "u.id ownerId,u.name ownerName,u.login,u.department,COALESCE(t.revision,0) revision," +
            "IF(t.updated_by=u.id,t.note,'') note,t.updated_at updatedAt," +
            "IF(" + FOLLOWED + ",1,0) followed,IF(" + CLOSED + ",1,0) completed, " +
            "DATE_FORMAT(r.due_on,'%Y-%m-%d') nextDate,COALESCE(r.urgent,0) urgent, " +
            "IF(r.due_on<CURRENT_DATE,1,0) overdue,IF(r.due_on=CURRENT_DATE,1,0) dueToday ";

    @Transactional(readOnly=true, isolation=Isolation.REPEATABLE_READ)
    public Map<String,Object> list(String owner, String kind, String state, String keyword, int page, int size) {
        Map<String,Object> actor = actor();
        boolean admin = isAdmin(actor);
        String me = (String) actor.get("id");
        if (!admin && StringUtils.hasText(owner) && !me.equals(owner)) throw new SecurityException();
        if (!admin) owner = me;
        if (page < 1 || page > 1000000 || size < 1 || size > 100 || keyword.length()>80)
            throw new IllegalArgumentException("查询条件超出范围");

        List<Object> args = new ArrayList<>();
        args.add(adminId());
        String from = source(kind) + " WHERE 1=1";
        if (StringUtils.hasText(keyword)) {
            from += " AND (LOCATE(?,d.title)>0 OR LOCATE(?,d.code)>0 OR LOCATE(?,d.category)>0)";
            args.add(keyword.trim()); args.add(keyword.trim()); args.add(keyword.trim());
        }
        if ("open".equals(state)) from += " AND " + OPEN;
        else if (QUEUES.containsKey(state)) from += " AND " + OPEN + " AND " + QUEUES.get(state);
        else if ("closed".equals(state)) from += " AND " + CLOSED;
        else if ("followed".equals(state)) from += " AND " + FOLLOWED;
        else if (!"all".equals(state)) throw new IllegalArgumentException("任务状态无效");
        if (StringUtils.hasText(owner)) { from += " AND u.id=?"; args.add(owner); }
        Map<String,Object> result = new LinkedHashMap<>();
        result.put("admin", admin);
        result.put("me", actor);
        if (admin) result.put("owners", db.queryForList(PEOPLE + " ORDER BY u.name,u.user"));
        if ("open".equals(state)) {
            StringBuilder counts = new StringBuilder("SELECT COUNT(*) AS total");
            QUEUES.forEach((key, condition) -> counts.append(", COUNT(IF(").append(condition)
                    .append(",1,NULL)) AS `").append(key).append("`"));
            Map<String,Object> totals = db.queryForMap(counts + from, args.toArray());
            result.put("total", totals.remove("total"));
            result.put("queues", totals);
        } else result.put("total", db.queryForObject("SELECT COUNT(*)" + from, Integer.class, args.toArray()));
        args.add(size); args.add((page-1)*size);
        result.put("rows", db.queryForList(FIELDS + from +
                " ORDER BY overdue DESC,urgent DESC,dueToday DESC, " + MASTER + ", d.stamp DESC,d.kind,d.code,d.id LIMIT ? OFFSET ?", args.toArray()));
        return result;
    }

    @Transactional(isolation=Isolation.SERIALIZABLE, rollbackFor=Exception.class)
    public void change(Map<String,String> body, boolean transfer) {
        Map<String,Object> actor = actor();
        String me = (String) actor.get("id");
        if (transfer && !isAdmin(actor)) throw new SecurityException();
        String kind = body.get("kind");
        String id = body.get("id");
        if (!StringUtils.hasText(kind) || !StringUtils.hasText(id)) throw new IllegalArgumentException("请选择任务");
        String from = source(kind); // Validates the table name against the static catalogue.
        String table = "count".equals(kind) ? "psi_inventory_count" : kind;
        if (db.queryForList("SELECT id FROM `" + table + "` WHERE id=? FOR UPDATE",id).size()!=1)
            throw new IllegalArgumentException("任务来源已不存在");
        List<Map<String,Object>> rows = db.queryForList(FIELDS + from + " WHERE d.id=?",adminId(),id);
        if (rows.size()!=1) throw new IllegalArgumentException("任务来源异常，请刷新");
        Map<String,Object> task = rows.get(0);
        if (!transfer && !me.equals(task.get("ownerId"))) throw new SecurityException();
        if (!Objects.equals(body.get("ownerId"),task.get("ownerId")) ||
                !Objects.equals(body.get("stage"),task.get("stage")) ||
                !String.valueOf(task.get("revision")).equals(body.get("revision"))) {
            throw new IllegalArgumentException("任务已变化，请刷新后再操作");
        }
        String note = Objects.toString(body.get("note"), "").trim();
        String owner = me;
        if (transfer) {
            owner = body.get("target");
            List<Map<String,Object>> targets = db.queryForList(PEOPLE + " AND u.id=?", owner);
            if (targets.size()!=1 || !owner.equals(targets.get(0).get("id")) || owner.equals(task.get("ownerId")))
                throw new IllegalArgumentException("请选择另一位可用的负责人");
            if (TaskSources.partner(kind)) {
                db.update("UPDATE `" + kind + "` SET frame=?,user=? WHERE id=?", targets.get(0).get("frame"),owner,id);
            }
            note = "";
        } else if (note.isEmpty() || note.length()>500) {
            throw new IllegalArgumentException("请填写 1 至 500 字的跟进记录");
        }
        String rawDate = Objects.toString(body.get("nextDate"), "").trim();
        boolean urgent = "1".equals(body.get("urgent"));
        LocalDate nextDate = null;
        if (!transfer && !rawDate.isEmpty()) {
            try {
                nextDate = LocalDate.parse(rawDate);
            } catch (DateTimeParseException e) {
                throw new IllegalArgumentException("请填写有效的下次跟进日期");
            }
            LocalDate today = db.queryForObject("SELECT CURRENT_DATE", java.sql.Date.class).toLocalDate();
            if (nextDate.isBefore(today) || nextDate.getYear() > 9999)
                throw new IllegalArgumentException("下次跟进日期不能早于今天");
        }
        if (!transfer && (urgent || nextDate != null)) {
            if ("1".equals(String.valueOf(task.get("completed"))))
                throw new IllegalArgumentException("已完成的业务无需设置提醒");
            db.update("INSERT INTO psi_task_reminder(kind,source_id,due_on,urgent) VALUES(?,?,?,?) " +
                    "ON DUPLICATE KEY UPDATE due_on=VALUES(due_on),urgent=VALUES(urgent)",
                    kind,id,nextDate == null ? null : java.sql.Date.valueOf(nextDate),urgent);
        } else {
            db.update("DELETE FROM psi_task_reminder WHERE kind=? AND source_id=?",kind,id);
        }
        // A note does not pin an inherited owner. Only an explicit handoff overrides inheritance.
        db.update("INSERT INTO psi_work_task(kind,source_id,owner_id,note,stage_at_follow,updated_by,updated_at,revision) " +
                "VALUES(?,?,?,?,?,?,NOW(),1) ON DUPLICATE KEY UPDATE " +
                "owner_id=IF(?,VALUES(owner_id),owner_id),note=VALUES(note),stage_at_follow=VALUES(stage_at_follow)," +
                "updated_by=VALUES(updated_by),updated_at=NOW(),revision=revision+1",
                kind,id,transfer && !TaskSources.partner(kind) ? owner : null,note,
                transfer ? null : task.get("stage"),me,transfer);
    }
}
