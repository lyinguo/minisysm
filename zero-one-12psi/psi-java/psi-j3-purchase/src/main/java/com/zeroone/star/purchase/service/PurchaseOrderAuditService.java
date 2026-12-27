package com.zeroone.star.purchase.service;

import com.zeroone.star.project.components.user.UserDTO;
import com.zeroone.star.project.dto.j3.purchase.*;
import org.springframework.jdbc.core.JdbcTemplate;
import com.zeroone.star.project.components.document.DocumentWriteGate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.util.*;

/** Approval authorizes an order; receiving goods remains a separate purchase transaction. */
@Service
public class PurchaseOrderAuditService {
    private final JdbcTemplate db;
    private final PurchaseDocumentAccess access;
    private final PurchaseSupplyService supply;
    private final PurchaseDraftAmounts amounts;
    private final PurchaseOrderAttachmentStore attachments;
    public PurchaseOrderAuditService(JdbcTemplate db,PurchaseDocumentAccess access,PurchaseSupplyService supply,PurchaseDraftAmounts amounts,PurchaseOrderAttachmentStore attachments) {this.db=db;this.access=access;this.supply=supply;this.amounts=amounts;this.attachments=attachments;}
    // Keep approval (bor.examine) and the review queue separate. Only outstanding submissions live here.
    @javax.annotation.PostConstruct
    public void initSubmissions(){
        db.execute("CREATE TABLE IF NOT EXISTS psi_purchase_submission (order_id VARCHAR(32) PRIMARY KEY,"
            +"submitted_by VARCHAR(32) NOT NULL,submitted_at DATETIME NOT NULL,"
            +"CONSTRAINT psi_pending_order FOREIGN KEY(order_id) REFERENCES bor(id)) "
            +"ENGINE=InnoDB DEFAULT CHARSET=utf8mb3 COLLATE=utf8mb3_general_ci");
    }
    private boolean pending(String id,boolean locked){
        return !db.queryForList("SELECT order_id FROM psi_purchase_submission WHERE order_id=?"
            +(locked?" FOR UPDATE":""),id).isEmpty();
    }

    @Transactional(rollbackFor=Exception.class)
    public Map<String,Object> submission(String id,String expected,boolean submit){
        if(id==null || id.trim().isEmpty() || expected==null || !expected.matches("[0-9a-f]{64}"))
            throw new IllegalArgumentException("请刷新并核对采购订单");
        UserDTO actor=access.authorize("/purchase-order/add");
        lock();
        changeSubmission(id,actor,expected,submit);
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("submitted",submit);
        result.put("version",version(id,true));
        return result;
    }

    /** The creating transaction still owns buy, bor and every new order row. */
    @Transactional(propagation=org.springframework.transaction.annotation.Propagation.MANDATORY,rollbackFor=Exception.class)
    public void submitCreated(PurchaseOrderDraftService.CreatedOrder order){
        changeSubmission(order.id,order.actor,null,true);
    }

    private void changeSubmission(String id,UserDTO actor,String expected,boolean submit){
        List<Map<String,Object>> found=db.queryForList("SELECT b.*,CAST(b.examine AS SIGNED) AS approval,"
            +"CAST(b.state AS SIGNED) AS execution FROM bor b WHERE b.id=? FOR UPDATE",id);
        if(found.size()!=1)throw new IllegalArgumentException("订单不存在，请刷新列表");
        Map<String,Object> head=found.get(0);
        access.requireFrame(actor,text(head.get("frame")));
        if(!actor.getId().equals(head.get("user")))access.authorize("/purchase-order/update");
        if(expected!=null && !expected.equals(version(id,true)))throw new IllegalStateException("订单已变化，请刷新采购订单列表后重新核对");
        if(head.get("approval")==null || head.get("execution")==null
                || integer(head.get("approval"))!=0 || integer(head.get("execution"))!=0)
            throw new IllegalArgumentException("只能提交或撤回未审核且未执行的采购订单");
        if(pending(id,true)==submit)throw new IllegalArgumentException(submit?"订单已提交审批":"订单未提交或已撤回");
        if(submit){
            if(count("SELECT COUNT(*) FROM period WHERE date>=DATE(?)",head.get("time"))>0)
                throw new IllegalArgumentException("订单日期已结账，不能提交审批");
            if(!db.queryForList("SELECT id FROM buy WHERE source=? OR source=? FOR UPDATE",id,head.get("number")).isEmpty()
                || !db.queryForList("SELECT i.id FROM buy_info i JOIN bor_info o ON o.id=i.source WHERE o.pid=? FOR UPDATE",id).isEmpty())
                throw new IllegalArgumentException("已关联采购单，不能提交审批");
            validate(head,db.queryForList("SELECT * FROM bor_info WHERE pid=? ORDER BY id FOR UPDATE",id));
            db.update("INSERT INTO psi_purchase_submission(order_id,submitted_by,submitted_at) VALUES(?,?,NOW())",id,actor.getId());
        }else{
            db.update("DELETE FROM psi_purchase_submission WHERE order_id=?",id);
        }
        String info=(submit?"提交采购订单审批 ":"撤回采购订单审批 ")+head.get("number");
        db.update("INSERT INTO record(id,type,source,time,`user`,info) VALUES(?,'bor',?,NOW(),?,?)",uid(),id,actor.getId(),info);
        db.update("INSERT INTO log(id,time,`user`,info) VALUES(?,NOW(),?,?)",uid(),actor.getId(),info);
    }
    private static String text(Object value){return value==null?"":value.toString();}
    private static int integer(Object value){return value instanceof Boolean?((Boolean)value?1:0):value==null?0:((Number)value).intValue();}
    private static BigDecimal decimal(Object value){return value==null?BigDecimal.ZERO:new BigDecimal(value.toString());}
    private static String uid(){return UUID.randomUUID().toString().replace("-","");}
    private int count(String sql,Object...args){return db.queryForObject(sql,Integer.class,args);}
    /** Hash stored document fields and operation identities, excluding mutable display names. */
    private String version(String id,boolean locked){
        String suffix=locked?" FOR UPDATE":"";
        List<Map<String,Object>> rows=new ArrayList<>();
        rows.addAll(db.queryForList("SELECT b.*,CAST(b.examine AS SIGNED) AS version_approval,CAST(b.state AS SIGNED) AS version_execution FROM bor b WHERE b.id=?"+suffix,id));
        rows.addAll(db.queryForList("SELECT * FROM bor_info WHERE pid=? ORDER BY id"+suffix,id));
        return withHistory(id,rows,locked);
    }
    private String withHistory(String id,List<Map<String,Object>> rows,boolean locked){
        String suffix=locked?" FOR UPDATE":"";
        rows.addAll(db.queryForList("SELECT id FROM record WHERE type='bor' AND source=? ORDER BY id"+suffix,id));
        rows.addAll(attachments.versionRows(id,locked));
        return digest(rows);
    }
    private String digest(List<Map<String,Object>> rows){
        StringBuilder value=new StringBuilder();
        for(Map<String,Object> row:rows){
            value.append('{');
            for(String key:new TreeSet<>(row.keySet())){
                Object raw=row.get(key);String text=raw==null?null:raw.toString();
                value.append(key.length()).append(':').append(key).append(text==null?-1:text.length()).append(':');
                if(text!=null)value.append(text);
            }
            value.append('}');
        }
        try{
            byte[] digest=java.security.MessageDigest.getInstance("SHA-256").digest(value.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            StringBuilder result=new StringBuilder();for(byte item:digest)result.append(String.format("%02x",item & 255));return result.toString();
        }catch(java.security.NoSuchAlgorithmException error){throw new IllegalStateException("无法校验订单版本",error);}
    }
    /** Four batch reads in the caller's list snapshot, never one lookup per row. */
    public Map<String,String> versions(List<String> ids){
        Map<String,String> result=new HashMap<>();if(ids.isEmpty())return result;
        if(ids.size()>200)throw new IllegalArgumentException("每页最多200张订单");
        String placeholders=String.join(",",Collections.nCopies(ids.size(),"?"));Object[] parameters=ids.toArray();
        Map<String,List<Map<String,Object>>> stored=new HashMap<>();
        for(Map<String,Object> head:db.queryForList("SELECT b.*,CAST(b.examine AS SIGNED) AS version_approval,CAST(b.state AS SIGNED) AS version_execution FROM bor b WHERE b.id IN ("+placeholders+")",parameters)){
            List<Map<String,Object>> rows=new ArrayList<>();rows.add(head);stored.put(text(head.get("id")),rows);
        }
        for(Map<String,Object> line:db.queryForList("SELECT * FROM bor_info WHERE pid IN ("+placeholders+") ORDER BY pid,id",parameters)){
            List<Map<String,Object>> rows=stored.get(text(line.get("pid")));if(rows!=null)rows.add(line);
        }
        for(Map<String,Object> history:db.queryForList("SELECT id,source FROM record WHERE type='bor' AND source IN ("+placeholders+") ORDER BY source,id",parameters)){
            List<Map<String,Object>> rows=stored.get(text(history.get("source")));if(rows!=null)rows.add(Collections.singletonMap("id",history.get("id")));
        }
        for(Map<String,Object> attachment:attachments.versionRows(ids)){
            List<Map<String,Object>> rows=stored.get(text(attachment.get("order_id")));if(rows!=null)rows.add(attachment);
        }
        for(Map.Entry<String,List<Map<String,Object>>> entry:stored.entrySet())result.put(entry.getKey(),digest(entry.getValue()));
        return result;
    }
    @Transactional(readOnly=true,isolation=org.springframework.transaction.annotation.Isolation.REPEATABLE_READ)
    public Map<String,Object> document(String id){
        UserDTO actor=access.authorize("/purchase-order/detail");
        List<Map<String,Object>> found=db.queryForList("SELECT b.*,CAST(b.examine AS SIGNED) AS source_approval,CAST(b.state AS SIGNED) AS source_state,s.name AS supplierName,p.name AS peopleName,u.name AS userName,f.name AS frameName FROM bor b LEFT JOIN supplier s ON s.id=b.supplier LEFT JOIN people p ON p.id=b.people LEFT JOIN `user` u ON u.id=b.`user` LEFT JOIN frame f ON f.id=b.frame WHERE b.id=?",id);
        if(found.size()!=1)throw new IllegalArgumentException("采购订单不存在");
        Map<String,Object> head=found.get(0);head.put("state",integer(head.remove("source_state")));access.requireFrame(actor,text(head.get("frame")));
        head.put("submitted",pending(id,false));
        head.put("time",text(head.get("time")));head.put("arrival",text(head.get("arrival")));head.put("examine",integer(head.remove("source_approval")));
        Map<String,Object> result=new LinkedHashMap<>();result.put("version",version(id,false));result.put("header",head);result.put("attachments",attachments.items(id));result.put("items",db.queryForList("SELECT i.*,g.name,g.number,g.spec,w.name AS warehouseName FROM bor_info i LEFT JOIN goods g ON g.id=i.goods LEFT JOIN warehouse w ON w.id=i.warehouse WHERE i.pid=? ORDER BY i.id",id));return result;
    }
    @Transactional(readOnly=true,isolation=org.springframework.transaction.annotation.Isolation.REPEATABLE_READ)
    public Map<String,Object> status(String id){
        UserDTO actor=access.authorize("/purchase-order/audit");
        List<Map<String,Object>> found=db.queryForList("SELECT id,frame,CAST(examine AS SIGNED) AS examine,CAST(state AS SIGNED) AS state FROM bor WHERE id=?",id);
        if(found.size()!=1)throw new IllegalArgumentException("采购订单不存在");
        Map<String,Object> head=found.get(0);access.requireFrame(actor,text(head.get("frame")));head.put("examine",integer(head.get("examine")));head.put("submitted",pending(id,false));head.put("version",version(id,false));return head;
    }
    private void validate(Map<String,Object> head,List<Map<String,Object>> lines){
        if(lines.isEmpty())throw new IllegalArgumentException("采购订单没有商品明细");
        String frame=text(head.get("frame")),supplier=text(head.get("supplier"));
        PurchaseNoteBuyDTO header=new PurchaseNoteBuyDTO();header.setMoney(BigDecimal.ZERO);header.setCost(BigDecimal.ZERO);
        PurchaseNoteAddDTO request=new PurchaseNoteAddDTO();request.setPurchaseNoteBuyDTO(header);List<PurchaseNoteInfoDTO> items=new ArrayList<>();
        for(Map<String,Object> row:lines){
            supply.require(frame,text(row.get("goods")),supplier);
            if(db.queryForList("SELECT id FROM warehouse WHERE id=? AND (frame=? OR frame='0') LOCK IN SHARE MODE",row.get("warehouse"),frame).size()!=1)throw new IllegalArgumentException("订单仓库不存在或与组织不一致");
            if(text(row.get("unit")).isEmpty())throw new IllegalArgumentException("订单商品单位不能为空");
            if(!text(row.get("attr")).isEmpty() && !"0".equals(text(row.get("attr"))) && count("SELECT COUNT(*) FROM attr WHERE pid=? AND name=?",row.get("goods"),row.get("attr"))!=1)throw new IllegalArgumentException("订单商品辅助属性不存在");
            if(decimal(row.get("handle")).signum()!=0)throw new IllegalArgumentException("已有接收数量，不能作为未执行订单审核");
            PurchaseNoteInfoDTO item=new PurchaseNoteInfoDTO();item.setPrice(decimal(row.get("price")));item.setNums(decimal(row.get("nums")));item.setDiscount(decimal(row.get("discount")));item.setDsc(decimal(row.get("dsc")));item.setTax(decimal(row.get("tax")));item.setTat(decimal(row.get("tat")));items.add(item);
        }
        request.setPurchaseNoteInfoDTOS(items);amounts.calculate(request);
        if(decimal(head.get("total")).compareTo(header.getTotal())!=0 || decimal(head.get("actual")).compareTo(header.getActual())!=0)throw new IllegalArgumentException("订单合计与商品计算金额不一致，请先核对草稿");
        for(int i=0;i<items.size();i++){
            PurchaseNoteInfoDTO item=items.get(i);Map<String,Object> original=lines.get(i);
            if(decimal(original.get("total")).compareTo(item.getTotal())!=0 || decimal(original.get("tat")).compareTo(item.getTat())!=0 || decimal(original.get("tpt")).compareTo(item.getTpt())!=0 || decimal(original.get("dsc")).compareTo(item.getDsc())!=0)throw new IllegalArgumentException("订单明细金额不一致，请先核对草稿");
        }
    }
    /** Acquire buy before bor, even when the drafts and their submissions share one transaction. */
    @Transactional(propagation=org.springframework.transaction.annotation.Propagation.MANDATORY)
    public List<String> lockForBatch(String number,int size){
        if(number==null || number.trim().isEmpty() || !number.equals(number.trim()) || number.length()>28
            || size<1 || size>200)throw new IllegalArgumentException("采购批次编号或拆单数量无效");
        List<String> numbers=new ArrayList<>(size);
        for(int i=1;i<=size;i++)numbers.add(size==1?number:number+String.format(Locale.ROOT,"-%03d",i));
        boolean parallel=DocumentWriteGate.generated(number);
        if(parallel) {
            DocumentWriteGate.shared(db,"buy");
            // Every supplier in a split shares the root, including a replay with a different size.
            DocumentWriteGate.newNumber(db,"bor",number);
        } else lock();
        // Check every actual number and the batch root in one locked read. A replay may
        // have a different supplier count, so also reject any existing numbered child.
        List<Object> args=new ArrayList<>(numbers);
        if(size>1)args.add(number);
        String exact=String.join(",",Collections.nCopies(args.size(),"?"));
        String pattern=number.replace("!","!!").replace("%","!%").replace("_","!_")+"-___";
        args.add(pattern);
        if(!db.queryForList("SELECT id FROM bor WHERE number IN ("+exact+") OR (number LIKE ? ESCAPE '!' "
            +"AND RIGHT(number,3) REGEXP '^[0-9]{3}$') LIMIT 1"+(parallel?"":" FOR UPDATE"),args.toArray()).isEmpty())
            throw new IllegalArgumentException("本次采购编号已保存，请按编号查询原订单，不要重复开单");
        return numbers;
    }
    private void lock(){
        for(String scope:Arrays.asList("buy","bor")) {
            DocumentWriteGate.exclusive(db,scope);
        }
    }
    /** Called inside the attachment mutation transaction; shares the same lock order as editing/audit. */
    public UserDTO guardAttachment(String id,String expected){
        UserDTO actor=access.authorize("/purchase-order/update");access.authorize("/purchase-order/detail");lock();
        List<Map<String,Object>> found=db.queryForList("SELECT b.*,CAST(b.examine AS SIGNED) AS approval,CAST(b.state AS SIGNED) AS execution FROM bor b WHERE id=? FOR UPDATE",id);
        if(found.size()!=1)throw new IllegalArgumentException("采购订单不存在");
        Map<String,Object> head=found.get(0);access.requireFrame(actor,text(head.get("frame")));
        if(expected==null || !expected.matches("[0-9a-f]{64}") || !expected.equals(version(id,true)))throw new IllegalStateException("采购订单已变化，请关闭详情重新打开，核对后再操作附件");
        if(pending(id,true))throw new IllegalArgumentException("订单待审核，请先撤回提交再操作附件");
        if(head.get("approval")==null || head.get("execution")==null || integer(head.get("approval"))!=0 || integer(head.get("execution"))!=0 || !db.queryForList("SELECT id FROM buy WHERE source=? OR source=? FOR UPDATE",id,head.get("number")).isEmpty() || !db.queryForList("SELECT i.id FROM buy_info i JOIN bor_info o ON o.id=i.source WHERE o.pid=? FOR UPDATE",id).isEmpty())throw new IllegalArgumentException("已审核、接收、关闭或有关联采购单的订单不能修改附件");
        if(count("SELECT COUNT(*) FROM period WHERE date>=DATE(?)",head.get("time"))>0)throw new IllegalArgumentException("订单日期已结账，不能修改附件");
        return actor;
    }
    String attachmentVersion(String id){return version(id,true);}
    public void guardUpdate(PurchaseOrderUpdateDTO request){
        UserDTO actor=access.authorize("/purchase-order/update");lock();
        List<Map<String,Object>> found=db.queryForList("SELECT * FROM bor WHERE id=? FOR UPDATE",request.getId());
        if(found.size()!=1)throw new IllegalArgumentException("采购订单不存在");
        Map<String,Object> head=found.get(0);access.requireFrame(actor,text(head.get("frame")));
        if(request.getVersion()==null || !request.getVersion().matches("[0-9a-f]{64}") || !request.getVersion().equals(version(request.getId(),true)))throw new IllegalStateException("采购订单已变化，请关闭详情重新打开，核对后再保存");
        if(pending(request.getId(),true))throw new IllegalArgumentException("订单待审核，请先撤回提交再修改");
        if(integer(head.get("examine"))!=0 || integer(head.get("state"))!=0 || !db.queryForList("SELECT id FROM buy WHERE source=? OR source=? FOR UPDATE",request.getId(),head.get("number")).isEmpty())throw new IllegalArgumentException("已审核、接收、关闭或有关联采购单的订单不能修改");
        if(count("SELECT COUNT(*) FROM period WHERE date>=DATE(?)",head.get("time"))>0)throw new IllegalArgumentException("订单日期已结账，不能修改");
        if(request.getTime()==null || request.getArrival()==null || request.getArrival().isBefore(request.getTime()) || count("SELECT COUNT(*) FROM period WHERE date>=?",request.getTime())>0)throw new IllegalArgumentException("单据日期或到货日期无效，或已结账");
        if(request.getNumber()==null || request.getNumber().trim().isEmpty() || request.getNumber().length()>32 || !db.queryForList("SELECT id FROM bor WHERE number=? AND id<>? FOR UPDATE",request.getNumber(),request.getId()).isEmpty())throw new IllegalArgumentException("订单编号无效或已被使用");
        if(request.getSource()!=null && !request.getSource().equals(text(head.get("source"))))throw new IllegalArgumentException("修改不能更换来源订单");
        if(request.getPurchaseOrderInfoDTOList()==null || request.getPurchaseOrderInfoDTOList().isEmpty() || request.getPurchaseOrderInfoDTOList().size()>200)throw new IllegalArgumentException("请填写1到200条商品明细");
        head.put("supplier",request.getSupplier());head.put("total",request.getTotal());head.put("actual",request.getActual());
        if(request.getPeople()!=null && !request.getPeople().isEmpty() && db.queryForList("SELECT id FROM people WHERE id=? AND (frame=? OR frame='0') FOR UPDATE",request.getPeople(),head.get("frame")).size()!=1)throw new IllegalArgumentException("关联人员不存在或与组织不一致");
        List<Map<String,Object>> lines=new ArrayList<>();
        for(PurchaseOrderInfoDTO item:request.getPurchaseOrderInfoDTOList()){
            if(item==null)throw new IllegalArgumentException("商品明细不能为空");
            Map<String,Object> row=new LinkedHashMap<>();row.put("goods",item.getGoods());row.put("warehouse",item.getWarehouse());row.put("unit",item.getUnit());row.put("attr",item.getAttr());row.put("price",item.getPrice());row.put("nums",item.getNums());row.put("discount",item.getDiscount());row.put("dsc",item.getDsc());row.put("total",item.getTotal());row.put("tax",item.getTax());row.put("tat",item.getTat());row.put("tpt",item.getTpt());row.put("handle",0);lines.add(row);
        }
        validate(head,lines);
        db.update("INSERT INTO record(id,type,source,time,`user`,info) VALUES(?,'bor',?,NOW(),?,?)",uid(),request.getId(),actor.getId(),"修改采购订单 "+request.getNumber());
        db.update("INSERT INTO log(id,time,`user`,info) VALUES(?,NOW(),?,?)",uid(),actor.getId(),"修改采购订单 "+request.getNumber());
    }
    @Transactional(rollbackFor=Exception.class,isolation=org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public List<String> audit(AuditRequestDTO request){
        UserDTO actor=access.authorize("/purchase-order/audit");
        if(request==null || request.getType()==null || (request.getType()!=0 && request.getType()!=1))throw new IllegalArgumentException("审核操作必须为1，反审核必须为0");
        List<String> ids=request.getIds();
        if(ids==null || ids.isEmpty() || ids.size()>200 || new HashSet<>(ids).size()!=ids.size() || ids.stream().anyMatch(id->id==null || id.trim().isEmpty()))throw new IllegalArgumentException("请选择1到200张不同的采购订单");
        Map<String,String> expected=request.getVersions();
        if(request.getVersion()!=null){
            if(expected!=null || ids.size()!=1 || !request.getVersion().matches("[0-9a-f]{64}"))throw new IllegalArgumentException("详情审核必须携带一张订单的有效版本，不能混用批量版本");
            expected=Collections.singletonMap(ids.get(0),request.getVersion());
        }
        if(expected==null || !expected.keySet().equals(new HashSet<>(ids)) || expected.values().stream().anyMatch(value->value==null || !value.matches("[0-9a-f]{64}")))throw new IllegalArgumentException("请刷新列表后核对全部选中订单，提交完整版本后再审核");
        // Approval only changes these order rows. Undo also inspects downstream receipts.
        if(request.getType()==1) {
            DocumentWriteGate.shared(db,"buy");
            DocumentWriteGate.shared(db,"bor");
        } else lock();
        List<String> ordered=new ArrayList<>(ids);Collections.sort(ordered);
        for(String id:ordered){
            List<Map<String,Object>> found=db.queryForList("SELECT b.*,CAST(b.examine AS SIGNED) AS version_approval,CAST(b.state AS SIGNED) AS version_execution FROM bor b WHERE b.id=? FOR UPDATE",id);
            if(found.size()!=1)throw new IllegalArgumentException("采购订单不存在");
            Map<String,Object> head=found.get(0);access.requireFrame(actor,text(head.get("frame")));
            List<Map<String,Object>> lines=db.queryForList("SELECT * FROM bor_info WHERE pid=? ORDER BY id FOR UPDATE",id);
            List<Map<String,Object>> snapshot=new ArrayList<>(found);
            snapshot.addAll(lines);
            if(!expected.get(id).equals(withHistory(id,snapshot,true)))throw new IllegalStateException(request.getVersion()!=null?"采购订单已变化，请关闭详情重新打开，核对后再审核":"选中订单已变化，请刷新列表重新核对；本次整批未处理");
            if(head.get("version_approval")==null || integer(head.get("version_approval"))<0 || integer(head.get("version_approval"))>1 || head.get("version_execution")==null || integer(head.get("version_execution"))<0 || integer(head.get("version_execution"))>3)throw new IllegalArgumentException("采购订单状态异常，请先核对原始业务记录");
            head.put("examine",integer(head.remove("version_approval")));head.put("state",integer(head.remove("version_execution")));
            if(integer(head.get("examine"))==request.getType())continue;
            if(integer(head.get("state"))!=0)throw new IllegalArgumentException("已接收或关闭的订单不能审核或反审核");
            if(count("SELECT COUNT(*) FROM period WHERE date>=DATE(?)",head.get("time"))>0)throw new IllegalArgumentException("订单日期已结账，不能改变审核状态");
            if(request.getType()==1)validate(head,lines);
            else {
                if(!db.queryForList("SELECT id FROM buy WHERE source=? OR source=? FOR UPDATE",id,head.get("number")).isEmpty() || !db.queryForList("SELECT i.id FROM buy_info i JOIN bor_info o ON o.id=i.source WHERE o.pid=? FOR UPDATE",id).isEmpty() || lines.stream().anyMatch(row->decimal(row.get("handle")).signum()!=0))throw new IllegalArgumentException("订单已生成采购单或存在接收记录，不能反审核");
            }
            db.update("UPDATE bor SET examine=? WHERE id=?",request.getType(),id);
            db.update("DELETE FROM psi_purchase_submission WHERE order_id=?",id);
            String action=request.getType()==1?"审核采购订单 ":"反审核采购订单 ";
            db.update("INSERT INTO record(id,type,source,time,`user`,info) VALUES(?,'bor',?,NOW(),?,?)",uid(),id,actor.getId(),action+text(head.get("number")));
            db.update("INSERT INTO log(id,time,`user`,info) VALUES(?,NOW(),?,?)",uid(),actor.getId(),action+text(head.get("number")));
        }
        return ids;
    }
}
