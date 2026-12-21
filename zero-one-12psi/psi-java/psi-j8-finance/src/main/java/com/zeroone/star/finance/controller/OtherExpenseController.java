package com.zeroone.star.finance.controller;

import com.zeroone.star.finance.service.IOceService;
import com.zeroone.star.finance.service.otherexpense.OtherExpenseService;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j8.finance.otherexpense.*;
import com.zeroone.star.project.j8.finance.OtherExpenseApis;
import com.zeroone.star.project.query.j8.finance.othexpense.OtherExpenseQuery;
import com.zeroone.star.project.vo.JsonVO;
import com.zeroone.star.project.components.cash.CashLedger;
import com.zeroone.star.project.vo.ResultStatus;
import io.swagger.annotations.Api;
import io.swagger.annotations.ApiOperation;
import io.swagger.annotations.ApiParam;
import lombok.SneakyThrows;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import javax.annotation.Resource;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

/**
 * 其它支出单controller层
 * ---------------------------------
 * 功能模块：
 * 1. 获取支出单列表（支持条件查询 + 分页）
 * 2. 获取指定支出单详情
 * 3. 新增支出单
 * 4. 修改支出单
 * 5. 审核/反审核支出单（支持批量）
 * 6. 删除支出单（支持批量）
 * 7. 导入数据（Excel/CSV）
 * 8. 导出简表（基础字段）
 * 9. 导出详表（含明细字段）
 */
@Validated
@RestController
@RequestMapping("/finance/other-expense")
@Api(tags = "资金管理 - 其它支出单")
public class OtherExpenseController extends com.zeroone.star.project.components.cash.CashEndpoints implements OtherExpenseApis {
    @Override protected CashLedger.Kind kind() { return CashLedger.Kind.EXPENSE; }

    @Resource
    private OtherExpenseService otherExpenseService;

    @Resource
    private IOceService oceService;

    /**
     * 1.获取支出单列表（支持条件 + 分页）
     *
     * @param query 查询参数
     * @return 其它支出单列表
     */
    @GetMapping("/list")
    @ApiOperation("查询其它支出单列表")
    public JsonVO<PageDTO<OtherExpenseDTO>> getExpenseList(OtherExpenseQuery query) {
        return JsonVO.success(otherExpenseService.getExpenseList(query));
    }


    /**
     * 2.根据ID获取支出单详情
     *
     * @param id 查询ID
     * @return 支出单详情
     */
    @GetMapping("/{id}")
    @ApiOperation("查询支出单详情")
    public JsonVO<OtherExpenseDetailDTO> getDetailById(@PathVariable String id) {
        OtherExpenseDetailDTO dto = otherExpenseService.getDetailById(id);
        if (dto == null) return JsonVO.create(null, 404, "不存在对应单据");
        return JsonVO.success(dto);
    }

    /**
     * 3.新增支出单
     *
     * @param dto 新增支出单数据
     * @return 新增是否成功
     */
    @PostMapping("/add")
    @ApiOperation("新增支出单")
    public JsonVO<String> addOtherExpense(@RequestBody @Validated OtherExpenseViewSampleDTO dto) {
        return saveExpense(dto,false);
    }

    private JsonVO<String> saveExpense(OtherExpenseViewSampleDTO dto,boolean update) {
        OtherExpenseViewDTO d=dto.getOtherExpense();
        List<OtherExpenseInfoViewDTO> lines=dto.getOtherExpenseInfoList();
        if (d==null || lines==null || update && (d.getId()==null || d.getId().trim().isEmpty()))
            return JsonVO.create(null,400,"请核对支出单和明细");
        if (lines.stream().anyMatch(l->l==null || (l.getSource()!=null && !l.getSource().isEmpty() && !"0".equals(l.getSource()))))
            return JsonVO.create(null,400,"关联采购费用请在原业务单据中处理");
        try {
            return JsonVO.success(cash.save(kind(),update?d.getId():null,new CashLedger.Draft(
                    d.getNumber(),d.getTime(),d.getFrame(),d.getPeople(),d.getSupplier(),d.getAccount(),
                    d.getTotal(),d.getActual(),d.getMoney(),d.getFile(),d.getData(),
                    lines.stream().map(l->new CashLedger.Line(l.getIet(),null,l.getMoney(),l.getData(),null))
                            .collect(Collectors.toList()))));
        } catch (IllegalArgumentException rejected) {
            return JsonVO.create(null,400,rejected.getMessage());
        }
    }

    /**
     * 4.修改支出单
     *
     * @param dto 修改支出单数据
     * @return 修改是否成功
     */
    @PutMapping("/update")
    @ApiOperation("修改支出单")
    public JsonVO<String> updateOtherExpense(@RequestBody @Validated OtherExpenseViewSampleDTO dto) {
        return saveExpense(dto,true);
    }

    /**
     * 5.审核/反审核支出单（支持批量）
     *
     * @param ids     支出单id
     * @param approve 是否审核
     * @return 是否成功
     */
    @PostMapping("/examine")
    @ApiOperation("审核/反审核支出单")
    public JsonVO<String> examineOtherExpense(
            @RequestBody
            @ApiParam(value = "支出单id列表", required = true, example = "[\"1\",\"2\"]") List<String> ids,
            @RequestParam("approve") boolean approve) {
        try {
            cash.review(kind(),ids,approve,null);
            return JsonVO.success("操作单据成功");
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
    @ApiOperation("批量删除支出单")
    public JsonVO<String> deleteExpenseForm(@RequestBody @ApiParam(value = "删除的id列表", required = true, example = "[\"1\" , \"2\" ]") List<String> ids) {
        //调用service
        try {
            cash.delete(kind(),ids);
            return JsonVO.success("删除成功");
        } catch (IllegalArgumentException rejected) {
            return JsonVO.create(null,400,rejected.getMessage());
        }

    }


    /**
     * 7.通过文件导入数据
     *
     * @param file 上传的Excel或CSV文件
     * @return JsonVO<OtherExpenseImportResultDTO> 导入的结果
     */
    @PostMapping("/import")
    @ApiOperation("导入支出单数据(Excel/CSV)")
    public JsonVO<OtherExpenseImportResultDTO> importExpenseData(@RequestParam("file") MultipartFile file) {
        try {
            OtherExpenseImportResultDTO result = otherExpenseService.importOtherExpenseExcel(file).getData();
            return JsonVO.success(result); // 成功时返回结果
        } catch (Exception e) {
            // 异常时返回错误信息
            OtherExpenseImportResultDTO errorResult = new OtherExpenseImportResultDTO(
                    0, 0, 0, Collections.singletonList("导入失败：" + e.getMessage())
            );
            return JsonVO.fail(errorResult);
        }
    }

    /**
     * 8.导出简表（基础字段）
     *
     * @param ids 支出单ID列表
     * @return 文件字节流（ResponseEntity<byte[]>）
     */
    @SneakyThrows
    @PostMapping(value = "/export", produces = "application/octet-stream")
    @ApiOperation(value = "导出其它支出单")
    public ResponseEntity<byte[]> export(@RequestBody List<String> ids) {
        return otherExpenseService.export(ids);
    }

    /**
     * 9. 导出详表（含明细字段）
     *
     * @param ids 选中支出单id列表
     * @return 文件字节流（ResponseEntity<byte[]>）
     */
    @SneakyThrows
    @PostMapping(value = "/exportDetail", produces = "application/octet-stream")
    @ApiOperation(value = "导出其它支出单明细")
    public ResponseEntity<byte[]> exportDetail(@RequestBody List<String> ids) {
        return otherExpenseService.exportDetail(ids);
    }
}
