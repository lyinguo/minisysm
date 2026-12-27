package com.zeroone.star.purchase.service;

import com.zeroone.star.project.components.user.UserDTO;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import javax.annotation.PostConstruct;
import java.util.*;

/** Explicit, organization-scoped supplier catalog. Disabling preserves its history. */
@Service
public class PurchaseSupplyService {
    private final JdbcTemplate db;
    private final PurchaseDocumentAccess access;
    public PurchaseSupplyService(JdbcTemplate db,PurchaseDocumentAccess access) {this.db=db;this.access=access;}
    @PostConstruct public void initialize() {
        db.execute("CREATE TABLE IF NOT EXISTS psi_goods_supplier (frame VARCHAR(32) NOT NULL,goods VARCHAR(32) NOT NULL,supplier VARCHAR(32) NOT NULL,enabled TINYINT NOT NULL DEFAULT 1,`user` VARCHAR(32) NOT NULL,updated DATETIME NOT NULL,PRIMARY KEY(frame,goods,supplier),CONSTRAINT psi_supply_goods FOREIGN KEY(goods) REFERENCES goods(id),CONSTRAINT psi_supply_supplier FOREIGN KEY(supplier) REFERENCES supplier(id)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb3 COLLATE=utf8mb3_general_ci");
    }
    public List<Map<String,Object>> warehouses(boolean booking) {
        String frame = access.authorize(booking ? "/purchase-order/add" : "/purchase-note/add").getFrameId();
        validFrame(frame);
        return db.queryForList("SELECT id,name FROM warehouse WHERE frame IN (?, '0') AND TRIM(name)<>'' ORDER BY number,id",frame);
    }

    /** Aggregate once per table. A correlated scan per organization stalls large catalogs. */
    @Transactional(readOnly = true)
    public Map<String,Object> frames() {
        UserDTO actor = access.current();
        if (access.frame(actor) != null)
            return Collections.singletonMap("rows", Collections.emptyList());

        List<Map<String,Object>> rows = db.queryForList(
            "SELECT id,name FROM frame WHERE id<>'0' ORDER BY sort,id");
        Map<String,Long> customers = counts("SELECT frame,COUNT(*) FROM customer GROUP BY frame");
        Map<String,Long> suppliers = counts("SELECT frame,COUNT(*) FROM supplier GROUP BY frame");
        Map<String,Long> warehouses = counts(
            "SELECT frame,COUNT(*) FROM warehouse WHERE TRIM(name)<>'' GROUP BY frame");

        // A product present in both shared and local warehouses counts only once.
        Map<String,Set<String>> stock = new HashMap<>();
        db.query("SELECT DISTINCT w.frame,r.goods FROM room r JOIN warehouse w ON w.id=r.warehouse "
            + "JOIN goods g ON g.id=r.goods WHERE r.nums>0 AND TRIM(w.name)<>'' AND g.type=0",
            rs -> { stock.computeIfAbsent(rs.getString(1), key -> new HashSet<>()).add(rs.getString(2)); });
        Set<String> shared = stock.getOrDefault("0", Collections.emptySet());
        for (Map<String,Object> row : rows) {
            String id = String.valueOf(row.get("id"));
            row.put("customers", available(customers, id));
            row.put("suppliers", available(suppliers, id));
            row.put("warehouses", available(warehouses, id));
            long local = stock.getOrDefault(id, Collections.emptySet()).stream()
                .filter(goods -> !shared.contains(goods)).count();
            row.put("stocked", shared.size() + local);
        }
        Map<String,Object> result = new LinkedHashMap<>();
        result.put("current", actor.getFrameId());
        result.put("rows", rows);
        return result;
    }

    private Map<String,Long> counts(String query) {
        Map<String,Long> result = new HashMap<>();
        db.query(query, rs -> { result.put(rs.getString(1), rs.getLong(2)); });
        return result;
    }

    private long available(Map<String,Long> counts, String frame) {
        return counts.getOrDefault(frame, 0L) + counts.getOrDefault("0", 0L);
    }

    private void valid(String goods,String supplier,String frame) {
        if(goods==null || db.queryForObject("SELECT COUNT(*) FROM goods WHERE id=?",Integer.class,goods)!=1) throw new IllegalArgumentException("商品不存在，请重新选择");
        validFrame(frame);
        if(supplier!=null)validSupplier(supplier,frame);
    }
    private void validFrame(String frame){
        if(frame==null || "0".equals(frame) || db.queryForObject("SELECT COUNT(*) FROM frame WHERE id=?",Integer.class,frame)!=1) throw new IllegalArgumentException("请先为当前账号设置实际制单组织");
    }
    private void validSupplier(String supplier,String frame){
        if(supplier==null || db.queryForObject("SELECT COUNT(*) FROM supplier WHERE id=? AND (frame=? OR frame='0')",Integer.class,supplier,frame)!=1) throw new IllegalArgumentException("该供应商不属于当前制单组织或已不存在，请先核实供应商的所属组织");
    }
    public List<Map<String,Object>> list(String goods) {
        UserDTO actor=access.authorize("/purchase-order/add");valid(goods,null,actor.getFrameId());
        return db.queryForList("SELECT s.id,s.name,s.number,c.enabled FROM psi_goods_supplier c JOIN supplier s ON s.id=c.supplier WHERE c.frame=? AND c.goods=? AND (s.frame=? OR s.frame='0') ORDER BY c.enabled DESC,s.number,s.id",actor.getFrameId(),goods,actor.getFrameId());
    }
    public List<Map<String,Object>> options(String goods) {
        String frame=access.authorize("/purchase-order/supply/manage").getFrameId();
        valid(goods,null,frame);
        return db.queryForList("SELECT s.id,s.name,s.number,CAST(c.enabled AS SIGNED) AS enabled FROM supplier s "
            +"LEFT JOIN psi_goods_supplier c ON c.supplier=s.id AND c.goods=? AND c.frame=? "
            +"WHERE s.frame=? OR s.frame='0' ORDER BY c.enabled DESC,s.number,s.id",goods,frame,frame);
    }
    /** The same catalog, viewed from the supplier side. A public supplier still has per-frame links. */
    public List<Map<String,Object>> products(String supplier) {
        String frame=access.authorize("/purchase-order/supply/manage").getFrameId();
        validFrame(frame);
        validSupplier(supplier,frame);
        return db.queryForList("SELECT g.id,g.name,g.number,g.spec,g.unit,CAST(c.enabled AS SIGNED) AS enabled FROM goods g "
            +"LEFT JOIN psi_goods_supplier c ON c.goods=g.id AND c.supplier=? AND c.frame=? "
            +"ORDER BY c.enabled DESC,g.number,g.id",supplier,frame);
    }
    /** A direct receipt uses the actor's frame. Revised orders need one supplier covering every line. */
    public List<Map<String,Object>> eligible(String order,List<String> goods) {
        if(order==null){
            String frame=access.authorize("/purchase-note/add").getFrameId();
            validFrame(frame);
            return db.queryForList("SELECT id,name,number FROM supplier WHERE frame=? OR frame='0' ORDER BY number,id",frame);
        }
        UserDTO actor=access.authorize("/purchase-order/update");
        List<String> frames=db.queryForList("SELECT frame FROM bor WHERE id=?",String.class,order);
        if(frames.size()!=1)throw new IllegalArgumentException("采购订单不存在");
        String frame=frames.get(0);
        access.requireFrame(actor,frame);
        validFrame(frame);
        if(goods==null || goods.isEmpty() || goods.size()>200 || goods.stream().anyMatch(id->id==null || id.trim().isEmpty()))
            throw new IllegalArgumentException("请先选择订单商品");
        Set<String> unique=new LinkedHashSet<>(goods);
        List<Object> args=new ArrayList<>();
        args.add(frame);args.add(frame);args.addAll(unique);args.add(unique.size());
        String placeholders=String.join(",",Collections.nCopies(unique.size(),"?"));
        return db.queryForList("SELECT s.id,s.name,s.number FROM supplier s JOIN psi_goods_supplier c ON c.supplier=s.id "
            +"WHERE c.frame=? AND (s.frame=? OR s.frame='0') AND c.enabled=1 AND c.goods IN ("+placeholders+") "
            +"GROUP BY s.id,s.name,s.number HAVING COUNT(DISTINCT c.goods)=? ORDER BY s.number,s.id",args.toArray());
    }
    private Set<String> distinctGoods(List<String> items) {
        if(items==null || items.isEmpty() || items.size()>200
                || items.stream().anyMatch(id->id==null || id.trim().isEmpty() || id.length()>32))
            throw new IllegalArgumentException("请选择1到200行有效商品");
        return new TreeSet<>(items);
    }

    /** One read for the whole editor. Buyers only see suppliers linked to the requested goods. */
    @Transactional(readOnly=true)
    public Map<String,Object> catalog(List<String> items) {
        String frame=access.authorize("/purchase-order/add").getFrameId();
        validFrame(frame);
        Set<String> goods=distinctGoods(items);
        String placeholders=String.join(",",Collections.nCopies(goods.size(),"?"));
        if(db.queryForObject("SELECT COUNT(*) FROM goods WHERE id IN ("+placeholders+")",Integer.class,goods.toArray())!=goods.size())
            throw new IllegalArgumentException("有商品已不存在，请移除后重新选择");
        boolean manage=true;
        try {
            access.authorize("/purchase-order/supply/manage");
        } catch(org.springframework.web.server.ResponseStatusException denied) {
            if(denied.getStatus()!=org.springframework.http.HttpStatus.FORBIDDEN)throw denied;
            manage=false;
        }
        List<Object> args=new ArrayList<>();
        args.add(frame);
        args.addAll(goods);
        args.add(frame);
        String join=manage ? " LEFT JOIN " : " JOIN ";
        List<Map<String,Object>> options=db.queryForList("SELECT s.id,s.name,s.number,c.goods,CAST(c.enabled AS SIGNED) AS enabled FROM supplier s"
            +join+"psi_goods_supplier c ON c.supplier=s.id AND c.frame=? AND c.goods IN ("+placeholders+") "
            +"WHERE (s.frame=? OR s.frame='0') "+(manage?"":"AND c.enabled=1 ")+"ORDER BY s.number,s.id,c.goods",args.toArray());
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("canManage",manage);
        result.put("options",options);
        return result;
    }

    /** Re-enabling a previously disabled link requires explicit confirmation of that exact state. */
    @Transactional(rollbackFor=Exception.class)
    public void linkBatch(String supplier,List<String> items,List<String> disabled) {
        access.authorize("/purchase-order/add");
        UserDTO actor=access.authorize("/purchase-order/supply/manage");
        String frame=actor.getFrameId();
        validFrame(frame);
        Set<String> goods=distinctGoods(items);
        Set<String> restore=disabled==null || disabled.isEmpty()?Collections.emptySet():distinctGoods(disabled);
        if(!goods.containsAll(restore))throw new IllegalArgumentException("停用商品与待关联列表不一致");
        lock(frame);
        if(db.queryForList("SELECT id FROM supplier WHERE id=? AND (frame=? OR frame='0') FOR UPDATE",supplier,frame).size()!=1)
            throw new IllegalArgumentException("供应商不存在或不属于当前组织");
        for(String id:goods) {
            if(db.queryForList("SELECT id FROM goods WHERE id=? FOR UPDATE",id).size()!=1)
                throw new IllegalArgumentException("商品已不存在，请重新选择");
            List<Integer> states=db.queryForList("SELECT CAST(enabled AS SIGNED) FROM psi_goods_supplier "
                +"WHERE frame=? AND goods=? AND supplier=? FOR UPDATE",Integer.class,frame,id,supplier);
            if(restore.contains(id) ? !states.equals(Collections.singletonList(0)) : !states.isEmpty())
                throw new IllegalStateException("供货关系已变化，请刷新后重新确认");
            writeLink(actor,id,supplier,true);
        }
    }

    private void lock(String frame) {
        String scope="supply:"+frame;
        db.update("INSERT INTO psi_document_write_lock(scope) VALUES(?) ON DUPLICATE KEY UPDATE scope=VALUES(scope)",scope);
        db.queryForObject("SELECT scope FROM psi_document_write_lock WHERE scope=? FOR UPDATE",String.class,scope);
    }
    @Transactional(rollbackFor=Exception.class)
    public void set(String goods,String supplier,boolean enabled) {
        UserDTO actor=access.authorize("/purchase-order/supply/manage");
        valid(goods,supplier,actor.getFrameId());if(supplier==null || supplier.trim().isEmpty())throw new IllegalArgumentException("请选择供应商");
        lock(actor.getFrameId());
        if(db.queryForList("SELECT id FROM supplier WHERE id=? AND (frame=? OR frame='0') FOR UPDATE",supplier,actor.getFrameId()).size()!=1) throw new IllegalArgumentException("供应商不存在或不属于当前组织");
        writeLink(actor,goods,supplier,enabled);
    }
    private void writeLink(UserDTO actor,String goods,String supplier,boolean enabled) {
        db.update("INSERT INTO psi_goods_supplier(frame,goods,supplier,enabled,`user`,updated) VALUES(?,?,?,?,?,NOW()) ON DUPLICATE KEY UPDATE enabled=VALUES(enabled),`user`=VALUES(`user`),updated=NOW()",actor.getFrameId(),goods,supplier,enabled?1:0,actor.getId());
        db.update("INSERT INTO log(id,time,`user`,info) VALUES(?,NOW(),?,?)",UUID.randomUUID().toString().replace("-",""),actor.getId(),(enabled?"建立":"停用")+"商品供货关系，商品："+goods+"，供应商："+supplier);
    }
    public void require(String frame,String goods,String supplier) {
        // Protect the referenced link and supplier from changes until commit.
        // Other orders reading the same active link can proceed concurrently.
        if(db.queryForList("SELECT c.supplier FROM psi_goods_supplier c JOIN supplier s ON s.id=c.supplier WHERE c.frame=? AND c.goods=? AND c.supplier=? AND c.enabled=1 AND (s.frame=? OR s.frame='0') LOCK IN SHARE MODE",frame,goods,supplier,frame).size()!=1)
            throw new IllegalArgumentException("商品未建立有效供货关系，请先维护该商品的供货商后重试");
    }
}
