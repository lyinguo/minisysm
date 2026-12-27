package com.zeroone.star.sale.service;

import com.zeroone.star.project.components.user.UserDTO;
import com.zeroone.star.project.dto.j4.sale.SaleOrderInfoDTO;
import com.zeroone.star.project.dto.j4.sale.SaleDTO;
import com.zeroone.star.project.dto.j4.sale.SaleInfoDTO;
import com.zeroone.star.project.dto.j4.sale.SaleOrderListDTO;
import org.springframework.jdbc.core.JdbcTemplate;
import com.zeroone.star.project.components.document.DocumentWriteGate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

/** Store real customer, product and warehouse keys together. An order does not ship goods. */
@Service
public class SaleOrderRelations {
    private final JdbcTemplate db;
    private final SaleDocumentAccess access;

    private final SaleStockPlan stock;

    public SaleOrderRelations(JdbcTemplate db, SaleDocumentAccess access, SaleStockPlan stock) {
        this.stock = stock;
        this.db = db;
        this.access = access;
    }

    private static String uid() { return UUID.randomUUID().toString().replace("-", ""); }
    private static boolean blank(String value) { return value == null || value.trim().isEmpty(); }
    private void requireFrame(String frame) {
        if (blank(frame) || "0".equals(frame) || db.queryForObject("SELECT COUNT(*) FROM frame WHERE id=?",Integer.class,frame)!=1)
            throw new IllegalArgumentException("请先设置有效的制单组织");
    }

    public Map<String,Object> choices(String kind, String selected) {
        boolean direct="sale".equals(kind);
        if(!direct && !"order".equals(kind)) throw new IllegalArgumentException("请选择销售业务");
        UserDTO actor=access.authorize(direct?"/sale/form/addSale":"/sale/order/saleOrdersAdd");
        String frame=direct && !blank(selected)?selected:actor.getFrameId();
        access.requireFrame(actor,frame);
        requireFrame(frame);
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("frame",frame);
        result.put("customers",db.queryForList("SELECT id,name,number FROM customer WHERE frame=? OR frame='0' ORDER BY number,id",frame));
        result.put("warehouses",db.queryForList("SELECT id,name,number FROM warehouse WHERE (frame=? OR frame='0') AND TRIM(name)<>'' ORDER BY number,id",frame));
        return result;
    }

    @Transactional(readOnly=true)
    public List<SaleStockPlan.Plan> preview(List<SaleStockPlan.Need> needs) {
        UserDTO actor=access.authorize("/sale/order/saleOrdersAdd");
        requireFrame(actor.getFrameId());
        if (needs==null || needs.isEmpty() || needs.size()>200)
            throw new IllegalArgumentException("请选择1到200行商品");
        return stock.preview(actor.getFrameId(),needs,access.frame(actor)==null);
    }

    private static String text(Object value) { return value==null ? "" : value.toString(); }
    private static BigDecimal decimal(Object value) { return value==null ? BigDecimal.ZERO : new BigDecimal(value.toString()); }
    static boolean linked(String id) { return !blank(id) && !"0".equals(id); }

    // handle counts posted shipments only. Unposted drafts reserve their own quantities until deleted.
    private List<Map<String,Object>> remaining(String order, String exclude, boolean lock) {
        String suffix=lock ? " FOR UPDATE" : "";
        List<Map<String,Object>> rows=db.queryForList("SELECT i.id,i.goods,g.name,g.number,g.buy,i.unit,i.attr,i.warehouse,"
            +"i.nums,i.price,i.tax,i.discount,i.data,i.nums-COALESCE(i.handle,0) AS available "
            +"FROM sor_info i LEFT JOIN goods g ON g.id=i.goods WHERE i.pid=? ORDER BY i.id"+suffix,order);
        Map<String,BigDecimal> reserved=new HashMap<>();
        for(Map<String,Object> line:db.queryForList("SELECT i.source,i.nums FROM sell s JOIN sell_info i ON i.pid=s.id "
                +"WHERE s.source=? AND s.examine=0 AND s.id<>?"+suffix,order,text(exclude)))
            reserved.merge(text(line.get("source")),decimal(line.get("nums")),BigDecimal::add);
        for(Map<String,Object> row:rows)
            row.put("available",decimal(row.get("available")).subtract(reserved.getOrDefault(text(row.get("id")),BigDecimal.ZERO)));
        return rows;
    }

    // Called inside the sale draft transaction, after locking sales writes and before changing any row.
    void validateSource(SaleDTO sale,Map<String,Object> original,List<Map<String,Object>> previous) {
        String order=sale.getSource();
        if(original!=null && (linked(order) || linked(text(original.get("source")))) && !text(original.get("source")).equals(order))
            throw new IllegalArgumentException("已保存的销售单不能更换或清空来源订单");
        if(!linked(order)) {
            if(sale.getItems().stream().anyMatch(line->linked(line.getSource())))
                throw new IllegalArgumentException("销售明细缺少对应的来源订单");
            return;
        }
        if(db.queryForList("SELECT id FROM sor WHERE id=? AND customer=? AND frame=? AND examine=1 AND state IN (0,1) FOR UPDATE",
                order,sale.getCustomer(),sale.getFrame()).size()!=1)
            throw new IllegalArgumentException("来源订单未审核、已完成或客户组织不匹配，请重新打开订单");
        Map<String,String> existing=new HashMap<>();
        for(Map<String,Object> row:previous) existing.put(text(row.get("id")),text(row.get("source")));
        Map<String,Map<String,Object>> byId=new HashMap<>();
        for(Map<String,Object> row:remaining(order,sale.getId(),true)) byId.put(text(row.get("id")),row);
        for(SaleInfoDTO line:sale.getItems()) {
            Map<String,Object> row=byId.get(line.getSource());
            if(row==null || (!blank(line.getId()) && !line.getSource().equals(existing.get(line.getId()))))
                throw new IllegalArgumentException("销售明细与来源订单不匹配，请从订单重新生成");
            if(!line.getGoods().equals(row.get("goods")) || !line.getUnit().equals(row.get("unit"))
                    || !text(line.getAttr()).equals(text(row.get("attr"))) || (!blank(text(row.get("warehouse"))) && !line.getWarehouse().equals(row.get("warehouse"))))
                throw new IllegalArgumentException("商品、属性、单位和仓库必须与来源订单一致");
            if(line.getPrice().compareTo(decimal(row.get("price")))!=0 || line.getTax().movePointRight(2).compareTo(decimal(row.get("tax")))!=0
                    || BigDecimal.ONE.subtract(line.getDiscount()).movePointRight(2).compareTo(decimal(row.get("discount")))!=0)
                throw new IllegalArgumentException("单价、折扣和税率必须与已审核订单一致");
            BigDecimal left=decimal(row.get("available")).subtract(line.getNums());
            if(left.signum()<0) throw new IllegalArgumentException("开单数量超出订单剩余数量，请检查已保存的销售单或草稿");
            row.put("available",left);
        }
        stock.checkDraft(sale);
    }

    // Every save replaces ALL order lines with fresh IDs, even for header-only changes.
    // The first persisted line ID is an opaque revision, also returned by the paged list.
    public void requireVersion(String id,String expected) {
        List<String> current=db.queryForList("SELECT id FROM sor_info WHERE pid=? ORDER BY id LIMIT 1 FOR UPDATE",String.class,id);
        if(current.isEmpty()) throw new IllegalArgumentException("订单没有明细，请核实后再操作");
        if(blank(expected) || !current.get(0).equals(expected))
            throw new IllegalArgumentException("销售订单已变更，请刷新后重新核对");
    }

    public void requireReversible(String id) {
        if(!db.queryForList("SELECT id FROM sell WHERE source=? LIMIT 1 FOR UPDATE",id).isEmpty()
            || !db.queryForList("SELECT id FROM sor_info WHERE pid=? AND COALESCE(handle,0)<>0 LIMIT 1 FOR UPDATE",id).isEmpty())
            throw new IllegalArgumentException("订单已生成销售单，请先处理关联销售单再反审核");
    }

    /** Show each saved shipment once. A draft reserves quantities but does not move stock. */
    @Transactional(readOnly=true,isolation=org.springframework.transaction.annotation.Isolation.REPEATABLE_READ)
    public Map<String,Object> shipments(String id) {
        UserDTO actor=access.authorize("/sale/order/saleOrdersList");
        List<Map<String,Object>> orders=db.queryForList(
            "SELECT id,frame,customer,CAST(state AS SIGNED) AS state FROM sor WHERE id=? AND examine=1",id);
        if(orders.size()!=1)throw new IllegalArgumentException("订单状态已变化，请重新打开销售订单");
        Map<String,Object> order=orders.get(0);
        access.requireFrame(actor,text(order.get("frame")));
        int state=Integer.parseInt(text(order.get("state")));
        List<Map<String,Object>> pending=state==0 || state==1 ? remaining(id,null,false) : new ArrayList<>();
        pending.removeIf(row->decimal(row.get("available")).signum()<=0);
        stock.attach(text(order.get("frame")),pending);
        long available=pending.size();
        boolean visible=true;
        try {
            access.authorize("/sale/form/getSaleList");
        } catch(org.springframework.web.server.ResponseStatusException denied) {
            if(denied.getStatus()!=org.springframework.http.HttpStatus.FORBIDDEN)throw denied;
            visible=false;
        }
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("state",state);
        result.put("availableLines",available);
        result.put("pending",pending);
        result.put("hasShipments",!db.queryForList("SELECT id FROM sell WHERE source=? LIMIT 1",id).isEmpty());
        result.put("documents",visible ? db.queryForList(
            "SELECT id,number,CAST(examine AS SIGNED) AS posted,CAST(`check` AS SIGNED) AS checked "
            +"FROM sell WHERE source=? AND frame=? AND customer=? ORDER BY examine,time DESC,number,id",
            id,order.get("frame"),order.get("customer")) : Collections.emptyList());
        return result;
    }

    /** Copy the reviewed values only. A supplier must be chosen from the purchase catalog. */
    @Transactional(readOnly=true)
    public Map<String,Object> approved(String id) {
        UserDTO actor=access.authorize("/sale/order/saleOrdersList");
        List<Map<String,Object>> orders=db.queryForList("SELECT o.id,o.frame,o.customer,c.name AS customerName,o.number "
            +"FROM sor o JOIN customer c ON c.id=o.customer AND (c.frame=o.frame OR c.frame='0') "
            +"WHERE o.id=? AND o.examine=1 AND o.state IN (0,1)",id);
        if(orders.size()!=1)throw new IllegalArgumentException("请使用已审核、未全部出库且客户所属组织有效的销售订单");
        Map<String,Object> source=orders.get(0);
        access.requireFrame(actor,String.valueOf(source.get("frame")));
        List<Map<String,Object>> lines=remaining(id,null,false);
        if(lines.isEmpty() || lines.stream().anyMatch(row->row.get("name")==null))
            throw new IllegalArgumentException("订单缺少有效商品明细，请先核实商品资料");
        stock.attach(text(source.get("frame")),lines);
        source.put("items",lines);
        return source;
    }

    @Transactional(rollbackFor=Exception.class)
    public boolean delete(List<String> ids) {
        UserDTO actor=access.authorize("/sale/order/saleOrdersDelete");
        if(ids==null || ids.isEmpty() || ids.size()>200)throw new IllegalArgumentException("请选择要删除的订单");
        for(String id:new TreeSet<>(ids)){
            List<String> owners=db.queryForList("SELECT frame FROM sor WHERE id=? AND examine=0 AND state=0 FOR UPDATE",String.class,id);
            if(owners.size()!=1)throw new IllegalArgumentException("只能删除未审核、未执行的订单");
            access.requireFrame(actor,owners.get(0));
            if(!db.queryForList("SELECT id FROM sell WHERE source=? FOR UPDATE",id).isEmpty()
                || !db.queryForList("SELECT id FROM bor WHERE source=? FOR UPDATE",id).isEmpty()
                || !db.queryForList("SELECT id FROM sor_info WHERE pid=? AND COALESCE(handle,0)<>0 FOR UPDATE",id).isEmpty())
                throw new IllegalArgumentException("已有关联业务，不能删除");
            db.update("DELETE FROM sor_info WHERE pid=?",id);
            db.update("DELETE FROM sor WHERE id=?",id);
        }
        return true;
    }

    private static BigDecimal amount(BigDecimal value,int scale,String label) {
        if(value==null || value.signum()<0 || value.stripTrailingZeros().scale()>scale)
            throw new IllegalArgumentException(label+"无效，请检查数值和小数位");
        return value;
    }
    private void validateLine(SaleOrderInfoDTO line, String frame) {
        if(line==null || blank(line.getGoods()) || blank(line.getUnit()) ||
            db.queryForList("SELECT id FROM goods WHERE id=? LOCK IN SHARE MODE",line.getGoods()).size()!=1)
            throw new IllegalArgumentException("商品或单位不存在，请重新选择商品");
        // An empty order warehouse defers allocation until the user creates the shipment.
        if(blank(line.getWarehouse())) line.setWarehouse("");
        else if(db.queryForList("SELECT id FROM warehouse WHERE id=? AND (frame=? OR frame='0') AND TRIM(name)<>'' LOCK IN SHARE MODE",line.getWarehouse(),frame).size()!=1)
            throw new IllegalArgumentException("请选择本组织或公共仓库");
        BigDecimal price=amount(line.getPrice(),4,"销售单价");
        BigDecimal nums=amount(line.getNums(),4,"销售数量");
        BigDecimal tax=amount(line.getTax()==null?BigDecimal.ZERO:line.getTax(),2,"税率");
        BigDecimal discount=amount(line.getDiscount()==null?BigDecimal.ZERO:line.getDiscount(),2,"折扣");
        if(nums.signum()==0 || tax.compareTo(new BigDecimal("100"))>0 || discount.compareTo(new BigDecimal("100"))>0)
            throw new IllegalArgumentException("数量应大于零，税率和折扣应在0到100之间");
        BigDecimal gross=price.multiply(nums).setScale(4,RoundingMode.HALF_UP);
        BigDecimal dsc=gross.multiply(discount).movePointLeft(2).setScale(4,RoundingMode.HALF_UP);
        BigDecimal net=gross.subtract(dsc);
        BigDecimal tat=net.multiply(tax).movePointLeft(2).setScale(4,RoundingMode.HALF_UP);
        line.setDiscount(discount);line.setDsc(dsc);line.setTotal(net);line.setTax(tax);line.setTat(tat);line.setTpt(net.add(tat));
    }

    @Transactional(rollbackFor=Exception.class,isolation=org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public String save(SaleOrderListDTO order, boolean update) {
        UserDTO actor=access.authorize(update?"/sale/order/saleOrdersUpdate":"/sale/order/saleOrdersAdd");
        if(order==null || blank(order.getNumber()) || order.getNumber().trim().length()>32 || order.getTime()==null)
            throw new IllegalArgumentException("请填写销售订单编号和单据日期");
        if(order.getItems()==null || order.getItems().isEmpty() || order.getItems().size()>200)
            throw new IllegalArgumentException("请填写1到200条销售商品明细");
        if(order.getArrival()==null)order.setArrival(order.getTime());
        if(order.getArrival().toLocalDate().isBefore(order.getTime().toLocalDate()))
            throw new IllegalArgumentException("交货日期不能早于订单日期");
        boolean parallel=!update && DocumentWriteGate.generated(order.getNumber().trim());
        if(parallel) DocumentWriteGate.newNumber(db,"sor",order.getNumber().trim());
        else DocumentWriteGate.exclusive(db,"sor");
        String frame=actor.getFrameId(), id=update?order.getId():uid();
        if(update){
            List<Map<String,Object>> heads=db.queryForList("SELECT frame FROM sor WHERE id=? AND examine=0 AND state=0 FOR UPDATE",id);
            if(heads.size()!=1)throw new IllegalArgumentException("只能修改未审核且未执行的销售订单");
            frame=String.valueOf(heads.get(0).get("frame"));
            access.requireFrame(actor,frame);
            requireVersion(id,order.getVersion());
            requireReversible(id);
        }
        requireFrame(frame);
        if(!blank(order.getFrame()) && !frame.equals(order.getFrame()))throw new IllegalArgumentException("制单组织不一致");
        if(db.queryForList("SELECT id FROM customer WHERE id=? AND (frame=? OR frame='0') LOCK IN SHARE MODE",order.getCustomer(),frame).size()!=1)
            throw new IllegalArgumentException("请重新选择本组织或公共客户");
        String number=order.getNumber().trim();
        if(!db.queryForList("SELECT id FROM sor WHERE number=? AND id<>?"+(parallel?"":" FOR UPDATE"),number,id).isEmpty())
            throw new IllegalArgumentException("销售订单编号已存在");
        BigDecimal total=BigDecimal.ZERO,actual=BigDecimal.ZERO;
        for(SaleOrderInfoDTO line:order.getItems()){
            validateLine(line,frame);
            total=total.add(line.getTotal());
            actual=actual.add(line.getTpt());
        }
        if(update){
            db.update("UPDATE sor SET customer=?,time=?,number=?,arrival=?,total=?,actual=?,people=?,logistics=?,file=COALESCE(?,file),data=? WHERE id=?",
                order.getCustomer(),order.getTime(),number,order.getArrival().toLocalDate(),total,actual,order.getPeople(),order.getLogistics(),order.getFile(),order.getData(),id);
            db.update("DELETE FROM sor_info WHERE pid=?",id);
        }else{
            db.update("INSERT INTO sor(id,frame,customer,time,number,total,actual,arrival,people,logistics,file,data,examine,state,`user`) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0,0,?)",
                id,frame,order.getCustomer(),order.getTime(),number,total,actual,order.getArrival().toLocalDate(),order.getPeople(),order.getLogistics(),order.getFile(),order.getData(),actor.getId());
        }
        for(SaleOrderInfoDTO item:order.getItems()){
            db.update("INSERT INTO sor_info(id,pid,goods,attr,unit,warehouse,price,nums,discount,dsc,total,tax,tat,tpt,data,handle) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
                uid(),id,item.getGoods(),item.getAttr(),item.getUnit(),item.getWarehouse(),item.getPrice(),item.getNums(),item.getDiscount(),
                item.getDsc(),item.getTotal(),item.getTax(),item.getTat(),item.getTpt(),item.getData());
        }
        order.setId(id);
        order.setVersion(db.queryForObject("SELECT id FROM sor_info WHERE pid=? ORDER BY id LIMIT 1 FOR UPDATE",String.class,id));
        return id;
    }
}
