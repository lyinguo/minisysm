package com.zeroone.star.purchase.service;

import com.zeroone.star.project.dto.j3.purchase.*;
import lombok.Data;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.LocalDate;
import java.util.*;

/** One entry with multiple suppliers becomes one atomic group of independent drafts. */
@Service
public class PurchaseSplitService {
    @Data public static class Row extends PurchaseOrderInfoDTO { private String supplier; }
    @Data public static class Entry {private String number,time,arrival,people,data;private List<Row> rows;private boolean submit;}
    private final PurchaseOrderDraftService drafts;
    private final PurchaseDocumentAccess access;
    private final PurchaseOrderAuditService orders;
    public PurchaseSplitService(PurchaseOrderDraftService drafts,PurchaseDocumentAccess access,PurchaseOrderAuditService orders) {
        this.drafts=drafts;this.access=access;this.orders=orders;
    }
    @Transactional(rollbackFor=Exception.class,isolation=org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public List<Map<String,Object>> save(Entry entry) {
        access.authorize("/purchase-order/add");
        if(entry==null || entry.rows==null || entry.rows.isEmpty() || entry.rows.size()>200)throw new IllegalArgumentException("请填写1到200条商品明细");
        String number=entry.number==null?"":entry.number.trim();
        if(number.isEmpty() || number.length()>28)throw new IllegalArgumentException("本次采购编号必须为1到28个字符，多家供货商需预留分号位置");
        LocalDate date,arrival;
        try {date=LocalDate.parse(entry.time);arrival=LocalDate.parse(entry.arrival);}catch(Exception error){throw new IllegalArgumentException("请填写有效单据日期和到货日期");}
        Map<String,List<PurchaseOrderInfoDTO>> groups=new LinkedHashMap<>();
        for(Row row:entry.rows) {
            if(row==null || row.supplier==null || row.supplier.trim().isEmpty())throw new IllegalArgumentException("每行商品都必须选择供应商");
            groups.computeIfAbsent(row.supplier.trim(),k->new ArrayList<>()).add(row);
        }
        boolean canAudit = canAudit();
        List<PurchaseOrderAddDTO> requests=new ArrayList<>();
        for(Map.Entry<String,List<PurchaseOrderInfoDTO>> group:groups.entrySet()) {
            PurchaseOrderAddDTO request=new PurchaseOrderAddDTO();
            request.setTime(date);request.setArrival(arrival);request.setSupplier(group.getKey());request.setPeople(entry.people);request.setData(entry.data);
            request.setPurchaseOrderInfoDTOList(group.getValue());
            requests.add(request);
        }
        List<String> ids=drafts.createBatch(number,requests,entry.submit);
        // The submission history contributes to each version. Read the final state only once.
        Map<String,String> versions=orders.versions(ids);
        List<Map<String,Object>> result=new ArrayList<>();
        for(int index=0;index<ids.size();index++) {
            String id=ids.get(index);
            PurchaseOrderAddDTO request=requests.get(index);
            if(!versions.containsKey(id))throw new IllegalStateException("无法核对新建采购订单版本");
            Map<String,Object> item=new LinkedHashMap<>();
            item.put("id",id);
            item.put("number",request.getNumber());
            item.put("supplier",request.getSupplier());
            item.put("lineCount",request.getPurchaseOrderInfoDTOList().size());
            item.put("canAudit",canAudit);
            item.put("version",versions.get(id));
            item.put("submitted",entry.submit);
            result.add(item);
        }
        return result;
    }
    // Display hint only. The audit command always checks the current permission again.
    private boolean canAudit() {
        try {
            access.authorize("/purchase-order/audit");
            return true;
        } catch (org.springframework.web.server.ResponseStatusException e) {
            if (e.getStatus() != org.springframework.http.HttpStatus.FORBIDDEN) throw e;
            return false;
        }
    }

    @Data public static class Submission { private String id,version; }

    @Transactional(rollbackFor=Exception.class)
    public Map<String,Map<String,Object>> submitBatch(List<Submission> items) {
        if (items==null || items.isEmpty() || items.size()>200)
            throw new IllegalArgumentException("请选择1到200张采购订单");
        Map<String,Map<String,Object>> submitted=new LinkedHashMap<>();
        for (Submission item:items) {
            if (item==null || submitted.containsKey(item.id))
                throw new IllegalArgumentException("选中的采购订单缺失或重复");
            // Reuse the single-order owner, scope, permission, version and status checks.
            submitted.put(item.id,orders.submission(item.id,item.version,true));
        }
        return submitted;
    }
}
