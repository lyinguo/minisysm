package com.zeroone.star.finance.controller;

import com.zeroone.star.finance.service.IIceService;
import com.zeroone.star.finance.service.IOtherIncomeService;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j8.finance.otherincome.*;
import com.zeroone.star.project.j8.finance.OtherIncomeApis;
import com.zeroone.star.project.query.j8.finance.otherincome.OtherIncomeQuery;
import com.zeroone.star.project.vo.JsonVO;
import com.zeroone.star.project.components.cash.CashLedger;
import io.swagger.annotations.Api;
import io.swagger.annotations.ApiOperation;
import io.swagger.annotations.ApiParam;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import javax.annotation.Resource;
import javax.servlet.http.HttpServletRequest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * 其它收入单的Controller层
 * ---------------------------------
 * 功能模块：
 * 1. 获取收入单列表（支持条件查询 + 分页）
 * 2. 获取指定收入单详情
 * 3. 新增收入单
 * 4. 修改收入单
 * 5. 审核/反审核收入单（支持批量）
 * 6. 删除收入单（支持批量）
 * 7. 导入数据（Excel/CSV）
 * 8. 导出简表（基础字段）
 * 9. 导出详表（含明细字段）
 */
@RestController
@RequestMapping("/finance/other-income")
@Api(tags = "资金管理 - 其它收入单")
public class OtherIncomeController extends com.zeroone.star.project.components.cash.CashEndpoints implements OtherIncomeApis {
    @Override protected CashLedger.Kind kind() { return CashLedger.Kind.INCOME; }


    private static final Logger log = LoggerFactory.getLogger(OtherIncomeController.class);

    @Resource
    private IIceService incomeOrderService;

    /**
     * 1. 获取收入单列表（支持条件查询 + 分页）
     *
     * @param query 查询条件对象
     * @return 分页的收入单列表
     */
    @GetMapping("/list")
    @ApiOperation("获取其它收入单列表")
    public JsonVO<PageDTO<OtherIncomeDTO>> getIncomeList(OtherIncomeQuery query) {
        return JsonVO.success(incomeOrderService.listIncomeOrders(query));

    }

    /**
     * 2. 获取指定收入单详情
     *
     * @param id 收入单的唯一ID
     * @return 指定ID的收入单详细信息
     */
    @GetMapping("/{id}")
    @ApiOperation("获取收入单详情")
    public JsonVO<OtherIncomeDetailDTO> getDetailIncomeById(@PathVariable String id) {
        OtherIncomeDetailDTO vo = incomeOrderService.getIncomeOrder(id);
        return JsonVO.success(vo);
    }

    /**
     * 3. 新增收入单
     *
     * @param dto 包含新增收入单所需数据的DTO对象
     * @return 新增记录的唯一ID
     */
    @PostMapping("/add")
    @ApiOperation("新增收入单")
    public JsonVO<String> addIncome(@Validated @RequestBody AddOtherIncomeDTO dto) {
        String id;
        try {
            id = saveIncome(dto,null);
        } catch (IllegalArgumentException e) {
            return JsonVO.create(null,400,e.getMessage());
        }
        return JsonVO.success(id);
    }


    /**
     * 4.修改收入单
     *
     * @param dto 包含新增收入单所需数据的DTO对象
     * @return 新增记录的唯一ID
     */
    @PostMapping("/revise")
    @ApiOperation("修改收入单")
    public JsonVO<String> reviseIncome(@Validated @RequestBody AddOtherIncomeDTO dto) {
        try {
            if (dto.getId()==null || dto.getId().trim().isEmpty()) return JsonVO.create(null,400,"请选择收入单");
            String id = saveIncome(dto,dto.getId());
            return JsonVO.success(id);
        } catch (Exception e) {
            log.error("revise failed", e);
            return JsonVO.fail(e.getMessage());
        }
    }


    private String saveIncome(AddOtherIncomeDTO d,String id) {
        return cash.save(kind(),id,new CashLedger.Draft(d.getNumber(),d.getTime(),d.getFrame(),d.getPeople(),
                d.getCustomer(),d.getAccount(),d.getTotal(),d.getActual(),d.getMoney(),d.getFile(),d.getData(),
                d.getInfo().stream().map(l->new CashLedger.Line(l.getIet(),null,l.getMoney(),l.getData(),null))
                        .collect(Collectors.toList())));
    }

    /**
     * 5.审核/反审核收入单（支持批量）
     *
     * @param requestParams 操作的id集合 & 审核状态（0:未审核|1:已审核）
     * @return 审核/反审核结果
     */
    @PostMapping("/examine")
    @ApiOperation(value = "审核或反审核")
    public JsonVO<OtherIncomeCheckOrUncheckDTO> examineOtherIncome(
            @RequestBody
            @ApiParam(value = "审核/反审核请求参数，格式: {\"ids\": [\"id1\", \"id2\"], \"examine\": 0或1}", required = true)
            Map<String, Object> requestParams) {
        try {
            // 从请求参数中获取ids和examine
            Object idsObj = requestParams.get("ids");
            Object examineObj = requestParams.get("examine");

            // 参数校验
            if (idsObj == null || examineObj == null) {
                log.warn("examineOtherIncome: 参数不完整, ids={}, examine={}", idsObj, examineObj);
                return JsonVO.fail(null);
            }

            // 转换ids列表
            List<String> ids;
            if (idsObj instanceof List) {
                @SuppressWarnings("unchecked")
                List<Object> idList = (List<Object>) idsObj;
                if (idList.contains(null)) return JsonVO.create(null,400,"单据编号不能为空");
                ids = idList.stream()
                        .filter(id -> id != null)
                        .map(Object::toString)
                        .collect(Collectors.toList());
            } else if (idsObj instanceof String) {
                ids = Arrays.asList(idsObj.toString());
            } else {
                log.warn("examineOtherIncome: ids参数格式错误, ids={}", idsObj);
                return JsonVO.fail(null);
            }

            if (ids.isEmpty()) {
                log.warn("examineOtherIncome: ids列表为空");
                return JsonVO.fail(null);
            }

            // 转换examine值
            Integer examineInt;
            if (examineObj instanceof Integer) {
                examineInt = (Integer) examineObj;
            } else if (examineObj instanceof Boolean) {
                examineInt = (Boolean) examineObj ? 1 : 0;
            } else if (examineObj instanceof String) {
                examineInt = Integer.parseInt(examineObj.toString());
            } else {
                log.warn("examineOtherIncome: examine参数格式错误, examine={}", examineObj);
                return JsonVO.fail(null);
            }

            // 确保examine值只能是0或1
            if (examineInt != 0 && examineInt != 1) {
                log.warn("examineOtherIncome: examine值无效, examine={}", examineInt);
                return JsonVO.fail(null);
            }

            cash.review(kind(),ids,examineInt==1,null);
            OtherIncomeCheckOrUncheckDTO result = new OtherIncomeCheckOrUncheckDTO();
            result.setId(ids.get(0));
            result.setExamine(examineInt);
            return JsonVO.success(result);
        } catch (IllegalArgumentException rejected) {
            return JsonVO.create(null,400,rejected.getMessage());
        }
    }

    /**
     * 6.删除其他支出单（可批量）
     *
     * @param ids 删除其他支出单的ids
     * @return 删除是否成功
     */
    @DeleteMapping("/batch-delete")
    @ApiOperation("批量删除收入单")
    public JsonVO<String> deleteIncomeForm(
            @RequestBody @ApiParam(value = "删除的id列表", required = true, example = "[\"ice001\",\"ice002\"]")
            List<String> ids) {
        try {
            int n = cash.delete(kind(),ids).size();
            return JsonVO.success("已删除 " + n + " 条");
        } catch (IllegalStateException e) {
            return JsonVO.fail(e.getMessage());
        } catch (Exception e) {
            log.error("batch-delete failed", e);
            return JsonVO.fail("删除失败");
        }
    }

    /**
     * 7.通过文件导入数据
     *
     * @param file 上传的Excel或CSV文件
     * @return JsonVO<OtherExpenseImportResultDTO> 上传文件的详情况
     */
    @PostMapping("/import")
    @ApiOperation("导入收入单数据(Excel/CSV)")
    public JsonVO<String> importExpenseData(@RequestParam("file") MultipartFile file) {
        try {
            String r = otherIncomeService.importOtherIncome(file);
            return JsonVO.success(r);
        } catch (Exception e) {
            log.error("import failed", e);
            return JsonVO.fail(e.getMessage());
        }
    }

    /**
     * 8.导出其他收入单简单报表Excel
     *
     * @return Excel文件流
     */

    @PostMapping("/export/simple")
    @ApiOperation(value = "导出其他收入单简单报表Excel")
    public ResponseEntity<byte[]> exportSimpleReportExcel(@RequestBody Map<String, Object> body) {
        try {
            List<String> iceIds = parseIdList(body, "iceIds");
            if (iceIds.isEmpty()) {
                return ResponseEntity.status(HttpStatus.BAD_REQUEST).build();
            }
            return otherIncomeService.exportSimpleReportExcel(iceIds);
        } catch (Exception e) {
            log.error("export/simple failed", e);
            return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).build();
        }
    }

    @Resource
    private IOtherIncomeService otherIncomeService;

    /**
     * 9.导出其他收入单详细报表Excel
     *
     * @param iceIds  请求体，包含iceIds数组，例如：{"iceIds": ["ice001", "ice002"]}
     * @param request HTTP请求对象
     * @return ZIP文件流（包含多个Excel文件）
     */
    @PostMapping("/export/detail")
    @ApiOperation(value = "导出其他收入单详细报表Excel（ZIP格式）")
    public ResponseEntity<byte[]> exportDetailedReportExcel(@RequestBody List<String> iceIds, HttpServletRequest request) {
        try {
            log.info("export/detail: 开始导出详细报表, body keys={}", iceIds);


            // 参数校验
            if (iceIds.isEmpty()) {
                log.warn("export/detail: 未提供有效的iceIds");
                return ResponseEntity.status(HttpStatus.BAD_REQUEST).build();
            }

            log.info("export/detail: iceIds={} count={}", iceIds, iceIds.size());

            return otherIncomeService.exportDetailedReportExcel(iceIds, request);

        } catch (Exception e) {
            log.error("export/detail failed", e);
            return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).build();
        }
    }

    /**
     * 解析ID列表的辅助方法
     */
    private List<String> parseIdList(Map<String, Object> body, String key) {
        List<String> ids = new ArrayList<>();
        if (body == null) {
            return ids;
        }

        Object idsObj = body.get(key);
        if (idsObj instanceof List) {
            @SuppressWarnings("unchecked")
            List<Object> idList = (List<Object>) idsObj;
            for (Object id : idList) {
                if (id != null) {
                    String idStr = id.toString().trim();
                    if (!idStr.isEmpty()) {
                        ids.add(idStr);
                    }
                }
            }
        } else if (idsObj instanceof String) {
            String idStr = idsObj.toString().trim();
            if (!idStr.isEmpty()) {
                ids.add(idStr);
            }
        }
        return ids;
    }
}
