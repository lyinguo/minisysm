package com.zeroone.star.basic_information.service;

import com.alibaba.excel.EasyExcel;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zeroone.star.project.vo.j6.basic_information.supplier_management.ImportResultVO;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;
import java.math.BigDecimal;
import java.util.*;

@Service
public class SupplierWorkbookService {
    private final JdbcTemplate db;
    private final SupplierGuard guard;
    public SupplierWorkbookService(JdbcTemplate db, SupplierGuard guard) { this.db = db; this.guard = guard; }
    private String cell(Map<Integer,String> row, Map<String,Integer> columns, String name) {
        Integer index = columns.get(name);
        return index == null || row.get(index) == null ? "" : row.get(index).trim();
    }
    @Transactional(rollbackFor = Exception.class, isolation = org.springframework.transaction.annotation.Isolation.SERIALIZABLE)
    public ImportResultVO importFile(MultipartFile file) {
        return importFile(file, null, null);
    }

    @Transactional(rollbackFor = Exception.class, isolation = org.springframework.transaction.annotation.Isolation.SERIALIZABLE)
    public ImportResultVO importFile(MultipartFile file, String batchFrame, String batchUser) {
        if (file == null || file.isEmpty() || file.getSize() > 5 * 1024 * 1024) throw new IllegalArgumentException("请选择不超过 5 MiB 的供应商 Excel 文件");
        List<Map<Integer,String>> workbook;
        try { workbook = EasyExcel.read(file.getInputStream()).headRowNumber(0).sheet().doReadSync(); }
        catch (Exception e) { throw new IllegalArgumentException("Excel 无法解析，请重新下载供应商模板"); }
        if (workbook.isEmpty()) throw new IllegalArgumentException("Excel 没有表头");
        Map<String,Integer> columns = new HashMap<>();
        workbook.get(0).forEach((index, name) -> columns.put(name.replace("*", "").trim(), index));
        if (!columns.containsKey("供应商编号") || !columns.containsKey("供应商名称")) throw new IllegalArgumentException("表头不匹配，请使用供应商导入模板");
        List<String> inputCodes = new ArrayList<>();
        for (Map<Integer,String> row : workbook.subList(1, workbook.size())) {
            if (row.values().stream().allMatch(value -> value == null || value.trim().isEmpty())) continue;
            inputCodes.add(cell(row, columns, "供应商编号"));
        }
        if (inputCodes.size() > 500) throw new IllegalArgumentException("每次最多导入 500 条供应商数据");
        List<String> codes = new MasterNumbers(db, "supplier").complete(inputCodes);
        int imported = 0;
        for (int i = 1; i < workbook.size(); i++) {
            Map<Integer,String> row = workbook.get(i);
            if (row.values().stream().allMatch(value -> value == null || value.trim().isEmpty())) continue;
            String prefix = "第 " + (i + 1) + " 行：";
            String code = codes.get(imported++), name = cell(row, columns, "供应商名称");
            String frame = batchFrame != null ? batchFrame : cell(row, columns, "所属组织");
            String user = batchUser != null ? batchUser : cell(row, columns, "所属用户");
            String category = cell(row, columns, "供应商类别");
            guard.check(null, name, code, frame, user, prefix);
            String rateText=cell(row, columns, "增值税税率");
            BigDecimal rate;
            try { rate=rateText.isEmpty()?BigDecimal.ZERO:new BigDecimal(rateText); }
            catch (Exception e) { throw new IllegalArgumentException(prefix + "税率应填写小数，例如 0.13"); }
            if (rate.signum()<0 || rate.compareTo(BigDecimal.ONE)>0) throw new IllegalArgumentException(prefix + "税率须在 0 到 1 之间");
            String contacts=cell(row, columns, "联系资料");
            try {
                if (contacts.isEmpty()) {
                    Map<String,Object> contact=new LinkedHashMap<>();
                    contact.put("name",cell(row,columns,"联系人")); contact.put("phone",cell(row,columns,"联系电话")); contact.put("address",cell(row,columns,"联系地址")); contact.put("isMain",true);
                    contacts=new ObjectMapper().writeValueAsString(cell(row,columns,"联系人").isEmpty() && cell(row,columns,"联系电话").isEmpty() && cell(row,columns,"联系地址").isEmpty()?Collections.emptyList():Collections.singletonList(contact));
                } else if (!new ObjectMapper().readTree(contacts).isArray()) throw new IllegalArgumentException();
            } catch (Exception e) { throw new IllegalArgumentException(prefix + "联系资料格式不正确"); }
            // Insert in this transaction so the next row uses the same collation and checks as an individual save.
            db.update("INSERT INTO supplier(id,name,py,number,frame,`user`,category,rate,bank,account,tax,data,contacts,balance,more) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0,'{}')",
                UUID.randomUUID().toString().replace("-",""),name,code,code,frame,user,
                category.isEmpty()?"常规类别":category,rate,cell(row,columns,"开户银行"),cell(row,columns,"银行账号"),cell(row,columns,"纳税号码"),cell(row,columns,"备注"),contacts);
        }
        if (imported == 0) throw new IllegalArgumentException("请至少填写一条供应商数据");
        ImportResultVO result=new ImportResultVO();
        result.setTotalCount(imported); result.setSuccessCount(imported); result.setFailureCount(0); result.setFailureDetails(Collections.emptyList());
        return result;
    }
}
