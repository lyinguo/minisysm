package com.zeroone.star.purchase.controller;

import com.zeroone.star.project.vo.JsonVO;
import com.zeroone.star.purchase.service.PurchaseSupplyService;
import com.zeroone.star.purchase.service.PurchaseSplitService;
import lombok.Data;
import org.springframework.web.bind.annotation.*;
import java.util.*;

@RestController
@RequestMapping("/purchase-order")
public class PurchaseEntryController {
    private final PurchaseSupplyService supply;
    private final PurchaseSplitService split;
    private final com.zeroone.star.purchase.service.PurchaseOrderAuditService audit;
    public PurchaseEntryController(PurchaseSupplyService supply,PurchaseSplitService split,com.zeroone.star.purchase.service.PurchaseOrderAuditService audit) {this.supply=supply;this.split=split;this.audit=audit;}
    @GetMapping("/status") public JsonVO<Map<String,Object>> status(@RequestParam String id) {return JsonVO.success(audit.status(id));}
    @GetMapping("/document") public JsonVO<Map<String,Object>> document(@RequestParam String id) {return JsonVO.success(audit.document(id));}
    @GetMapping("/supply") public JsonVO<List<Map<String,Object>>> list(@RequestParam String goods) {return JsonVO.success(supply.list(goods));}
    @GetMapping("/supply/frames")
    public JsonVO<Map<String,Object>> frames() { return JsonVO.success(supply.frames()); }
    @GetMapping("/supply/warehouses")
    public JsonVO<List<Map<String,Object>>> warehouses(@RequestParam boolean booking) {
        return JsonVO.success(supply.warehouses(booking));
    }
    @GetMapping("/supply/options")
    public JsonVO<List<Map<String,Object>>> options(@RequestParam String goods) {
        return JsonVO.success(supply.options(goods));
    }
    @GetMapping("/supply/products")
    public JsonVO<List<Map<String,Object>>> products(@RequestParam String supplier) {
        return JsonVO.success(supply.products(supplier));
    }
    @Data public static class EligibilityRequest {private String order;private List<String> goods;}
    @PostMapping("/supply/catalog")
    public JsonVO<Map<String,Object>> catalog(@RequestBody List<String> goods) {
        return JsonVO.success(supply.catalog(goods));
    }
    @Data public static class BatchLinks {private String supplier;private List<String> goods,disabled;}
    @PostMapping("/supply/link-batch")
    public JsonVO<String> linkBatch(@RequestBody BatchLinks request) {
        supply.linkBatch(request.supplier,request.goods,request.disabled);
        return JsonVO.success("已更新整单供货关系");
    }
    @PostMapping("/supply/eligible")
    public JsonVO<List<Map<String,Object>>> eligible(@RequestBody EligibilityRequest request) {
        return JsonVO.success(supply.eligible(request.order,request.goods));
    }
    @Data public static class SubmissionRequest {private String id,version;private Boolean submit;}
    @PostMapping("/submission")
    public JsonVO<Map<String,Object>> submission(@RequestBody SubmissionRequest request) {
        if(request==null || request.submit==null)throw new IllegalArgumentException("请选择提交或撤回");
        return JsonVO.success(audit.submission(request.id,request.version,request.submit));
    }
    @PostMapping("/submit-batch")
    public JsonVO<Map<String,Map<String,Object>>> submitBatch(@RequestBody List<PurchaseSplitService.Submission> items) {
        return JsonVO.success(split.submitBatch(items));
    }
    @Data public static class SupplyRequest {private String goods,supplier;private Boolean enabled;}
    @PostMapping("/supply") public JsonVO<String> set(@RequestBody SupplyRequest request) {
        if(request==null || request.enabled==null)throw new IllegalArgumentException("请选择供货关系状态");
        supply.set(request.goods,request.supplier,request.enabled);return JsonVO.success("已更新供货关系");
    }
    @PostMapping("/split") public JsonVO<List<Map<String,Object>>> save(@RequestBody PurchaseSplitService.Entry entry) {return JsonVO.success(split.save(entry));}
}
