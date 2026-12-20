package com.zeroone.star.sale.controller;


import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j4.sale.*;
import com.zeroone.star.project.j4.SaleReturnFormApis;
import com.zeroone.star.project.vo.JsonVO;
import com.zeroone.star.sale.entity.IsSre;
import com.zeroone.star.sale.service.SaleReturnFormService;
import com.zeroone.star.project.query.j4.sale.SaleReturnQuery;
import com.zeroone.star.sale.service.SaleReturnFormService;
import com.zeroone.star.sale.service.SaleReturnFormplusService;
import io.swagger.annotations.Api;
import io.swagger.annotations.ApiOperation;
import io.swagger.annotations.ApiParam;
import lombok.SneakyThrows;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.*;

import javax.annotation.Resource;

import javax.annotation.Resource;
import javax.websocket.server.PathParam;
import java.time.LocalDateTime;
import java.util.Date;
import java.util.List;
import org.springframework.web.multipart.MultipartFile;

import javax.annotation.Resource;

/**
 * <p>
 * 描述：销售管理-销售单控制器类
 * </p>
 * @author 阿伟学长
 * @version 1.0.0
 */
@RestController
@RequestMapping("/sale/return")
@Api(tags = "销售退货单")
@Validated
public class SaleReturnFormController implements SaleReturnFormApis {

    @Resource
    private com.zeroone.star.sale.service.SaleReturnDraftService drafts;
    @Resource
    private com.zeroone.star.sale.service.SaleReturnReviewService reviews;
    @Resource
    private com.zeroone.star.sale.service.SaleReturnPostingService posting;
    @Resource
    private SaleReturnFormService saleReturnFormService;

    @Resource
    private SaleReturnFormplusService saleReturnFormplusService;

    @GetMapping("/sources")
    public JsonVO<PageDTO<java.util.Map<String,Object>>> sources(
            @RequestParam(defaultValue="1") long pageIndex, @RequestParam(defaultValue="10") long pageSize,
            @RequestParam(defaultValue="") String number, @RequestParam(defaultValue="") String customer,
            @RequestParam(defaultValue="false") boolean onlyAvailable) {
        return JsonVO.success(drafts.sources(pageIndex,pageSize,number,customer,onlyAvailable));
    }

    @GetMapping(value="/saleReturnList",params="source")
    public JsonVO<PageDTO<java.util.Map<String,Object>>> returnsForSale(
            SaleReturnQuery query,@RequestParam("source") String source) {
        return JsonVO.success(drafts.list(query,source));
    }

    @ApiOperation(value = "获取退货订单")
    @GetMapping("/saleReturnList")
    @Override
    public JsonVO<PageDTO<java.util.Map<String,Object>>> querySaleReturnList(SaleReturnQuery saleReturnQuery) {
        return JsonVO.success(drafts.list(saleReturnQuery,null));
    }
    @Override
    @PostMapping("/addSalesReturnOrder")
    @ApiOperation(value = "新增退货销售单")
    public JsonVO<String> addSalesReturnOrder(@RequestBody SalesReturnOrderDTO dto) {
        boolean returnOrder = saleReturnFormService.addSalesReturnOrder(dto);
        if(returnOrder){
            return JsonVO.success(dto.getId());
        }
        else return JsonVO.fail("新增失败");
    }
    @GetMapping(value = "/exportSimpleFund",produces = "application/json")
    @SneakyThrows
    @ApiOperation("导出简单销售退货单")
    public JsonVO<String> exportSimpleFund() {
        String url = saleReturnFormService.exportDetailFund();
        return JsonVO.success(url);
    }

    @GetMapping("/{id}")
    @ApiOperation(value = "获取退货订单详情")
    @Override
    public JsonVO<List<java.util.Map<String,Object>>> querySaleReturnInfoList(@PathVariable("id") String id) {
        return JsonVO.success((List<java.util.Map<String,Object>>)drafts.detail(id).get("items"));
    }
    @GetMapping("/document/{id}")
    public JsonVO<java.util.Map<String,Object>> document(@PathVariable String id){return JsonVO.success(drafts.detail(id));}
    @GetMapping("/document/{id}/source-options")
    public JsonVO<java.util.Map<String,Object>> sourceOptions(@PathVariable String id){return JsonVO.success(drafts.sourceOptions(id));}
    @GetMapping("/accounts")
    public JsonVO<List<java.util.Map<String,Object>>> accounts(@RequestParam String source,@RequestParam(defaultValue="") String keyword,@RequestParam(defaultValue="false") boolean updating){return JsonVO.success(drafts.accounts(source,keyword,updating));}
    public static class DraftRemoval {public String version;}
    @DeleteMapping("/document/{id}")
    public JsonVO<String> removeDraft(@PathVariable String id,@RequestBody DraftRemoval request){drafts.delete(id,request.version);return JsonVO.success(id);}

    @Override
    @PutMapping("/updateSalesReturnOrder")
    @ApiOperation(value = "修改退货销售单")
    public JsonVO<String> updateSalesReturnOrder(@RequestBody SalesReturnOrderDTO dto) {
        boolean returnOrder = saleReturnFormService.updateSalesReturnOrder(dto);
        if(returnOrder){
            return JsonVO.success(dto.getId());
        }
        else return JsonVO.fail("修改失败");
    }

    @Override
    @DeleteMapping("/deleteSalesReturnOrder")
    @ApiOperation(value = "删除退货销售单")
    public JsonVO<String> deleteSalesReturnOrder(@RequestParam String id,@RequestParam(required=false) String version) {
        drafts.delete(id,version);return JsonVO.success(id);
    }
    @PostMapping("/importFund")
    @SneakyThrows
    @ApiOperation("导入销售退货单")
    public ResponseEntity<String> importFund(@ApiParam("导入退货单文件") MultipartFile file) {
        String url = saleReturnFormService.importFund(file);
        return ResponseEntity.ok( "导入成功");
    }

    @GetMapping(value = "/exportDetailFund",produces = "application/json")
    @SneakyThrows
    @ApiOperation("导出销售详细退货单")
    public JsonVO<String> exportDetailFund() {
        String url = saleReturnFormService.exportDetailFund();
        return JsonVO.success(url);
    }
    @PostMapping("/return/check")
    @ApiOperation(value = "核对退货单(支持批量)")
    public JsonVO<Integer> salereturncheck(@RequestBody SaleReturnReviewCommand command) {
        return JsonVO.success(reviews.check(command));
    }
    @PostMapping("/return/examine")
    @ApiOperation(value = "审核退货单(支持批量)")
    public JsonVO<Integer> examine(@RequestBody SaleReturnReviewCommand command) {
        return JsonVO.success(posting.post(command));
    }
}
