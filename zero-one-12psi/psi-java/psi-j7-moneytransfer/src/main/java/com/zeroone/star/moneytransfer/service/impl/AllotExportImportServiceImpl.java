package com.zeroone.star.moneytransfer.service.impl;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.poi.excel.ExcelReader;
import cn.hutool.poi.excel.ExcelUtil;
import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.DateUtil;
import org.apache.poi.ss.usermodel.Row;
import com.zeroone.star.moneytransfer.entity.Allot;
import com.zeroone.star.moneytransfer.entity.AllotInfo;
import com.zeroone.star.moneytransfer.mapper.AllotInfoMapper;
import com.zeroone.star.moneytransfer.mapper.AllotMapper;
import com.zeroone.star.moneytransfer.service.IAllotExportImportService;
import com.zeroone.star.project.components.easyexcel.EasyExcelComponent;
import com.zeroone.star.project.vo.j7.money.transfer.ExportAllotDetailVO;
import com.zeroone.star.project.vo.j7.money.transfer.ExportAllotVO;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import javax.annotation.Resource;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import com.zeroone.star.project.components.cash.CashLedger.Draft;
import com.zeroone.star.project.components.cash.CashLedger.Line;
import com.zeroone.star.project.components.cash.CashLedger.Kind;

@Service
public class AllotExportImportServiceImpl implements IAllotExportImportService {

    @Resource
    private AllotMapper allotMapper;

    @Resource
    private AllotInfoMapper allotInfoMapper;

    @Resource
    private EasyExcelComponent excel;
    @Resource private com.zeroone.star.project.components.cash.CashLedger cash;
    @Resource private org.springframework.jdbc.core.JdbcTemplate db;

    private static String value(List<Object> row,int column) {
        return column>=row.size() || row.get(column)==null ? "" : row.get(column).toString().trim();
    }
    private String reference(String table,String value,String frame) {
        if ("people".equals(table) && value.isEmpty()) return null;
        if (value.isEmpty()) throw new IllegalArgumentException("请填写转出和转入账户编号");
        List<String> ids=db.queryForList("SELECT id FROM "+table+" WHERE frame IN ('0',?) AND (number=? OR name=?)",
                String.class,frame,value,value);
        if (ids.size()!=1) throw new IllegalArgumentException("账户或人员不存在、重名或不属于本组织，请使用唯一编号");
        return ids.get(0);
    }

    @Override
    @org.springframework.transaction.annotation.Transactional(rollbackFor=Exception.class)
    public boolean importAllot(MultipartFile file) throws Exception {
        String frame=cash.options(Kind.TRANSFER).get("frame").toString();
        Map<String,Draft> drafts=new LinkedHashMap<>();
        try (InputStream stream=file.getInputStream(); ExcelReader reader=ExcelUtil.getReader(stream)) {
            if (reader.getSheet().getLastRowNum()>5001) throw new IllegalArgumentException("一次最多导入 5000 行");
            for (Row input:reader.getSheet()) {
                if (input.getRowNum()<2) continue;
                // Missing optional cells must never shift the account and amount columns.
                List<Object> row = new ArrayList<>(10);
                for (int col=0; col<10; col++) {
                    Cell cell = input.getCell(col,Row.MissingCellPolicy.RETURN_BLANK_AS_NULL);
                    if (cell==null) row.add(null);
                    else if (cell.getCellType()==CellType.STRING) row.add(cell.getStringCellValue());
                    else if (cell.getCellType()==CellType.NUMERIC)
                        row.add(col==0 && DateUtil.isCellDateFormatted(cell) ? cell.getDateCellValue() :
                                BigDecimal.valueOf(cell.getNumericCellValue()).stripTrailingZeros().toPlainString());
                    else throw new IllegalArgumentException("第"+(input.getRowNum()+1)+"行请填写实际值，不能使用公式或错误值");
                }
                if (row.stream().allMatch(v->v==null || v.toString().trim().isEmpty())) continue;
                String number=value(row,1);
                LocalDate day=row.get(0) instanceof java.util.Date ?
                        ((java.util.Date)row.get(0)).toInstant().atZone(java.time.ZoneId.systemDefault()).toLocalDate() :
                        LocalDate.parse(value(row,0));
                String person=reference("people",value(row,3),frame);
                BigDecimal total=new BigDecimal(value(row,2));
                Draft d=drafts.computeIfAbsent(number,key->new Draft(key,day.atStartOfDay(),frame,person,
                        null,null,total,null,null,"[]",value(row,4),new ArrayList<>()));
                if (!day.equals(d.getTime().toLocalDate()) || d.getTotal().compareTo(total)!=0 ||
                        !Objects.equals(d.getPerson(),person) || !Objects.equals(d.getNote(),value(row,4)))
                    throw new IllegalArgumentException("同一单号的日期、合计、经办人和备注必须一致");
                d.getLines().add(new Line(reference("account",value(row,5),frame),
                        reference("account",value(row,6),frame),new BigDecimal(value(row,7)),value(row,9),value(row,8)));
            }
        }
        if (drafts.isEmpty()) throw new IllegalArgumentException("没有可导入的明细");
        for (Draft draft:drafts.values()) cash.save(Kind.TRANSFER,null,draft);
        return true;
    }

    @Override
    public byte[] exportAllotDetail(List<String> ids) throws Exception{
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        // 生成Excel
        List<AllotInfo> allotInfos = allotInfoMapper.selectBatchPids(ids);
        if (allotInfos==null || allotInfos.isEmpty()) {
            throw new RuntimeException("没有数据");
        }
        List<ExportAllotDetailVO> allotDetailVOList = new ArrayList<>();
        for (int i = 0; i < allotInfos.size(); i++) {
            AllotInfo allotInfo = allotInfos.get(i);
            if (allotInfo==null) continue;
            ExportAllotDetailVO allotDetailVO = BeanUtil.copyProperties(allotInfo, ExportAllotDetailVO.class);
            String pid = allotInfo.getPid();
            Allot allot = allotMapper.selectById(pid);
            BeanUtil.copyProperties(allot, allotDetailVO);
            allotDetailVO.setInName(allotInfoMapper.getAccountName(allotInfo.getTat()));
            allotDetailVO.setOutName(allotInfoMapper.getAccountName(allotInfo.getAccount()));
            allotDetailVO.setRemark(allotInfo.getData());
            allotDetailVO.setPeopleName(allotMapper.getPeopleName(allot));

            allotDetailVOList.add(allotDetailVO);
        }
        try {
            excel.export("转账单信息", out, ExportAllotDetailVO.class,allotDetailVOList);
        }catch (Exception e){
            throw new RuntimeException("导出失败,错误原因为"+e.getMessage());
        }

        return out.toByteArray();
    }

    @Override
    public byte[] exportAllot(List<String> ids) throws Exception{

        ByteArrayOutputStream out = new ByteArrayOutputStream();
        // 生成Excel
        List<Allot> allotVOList = allotMapper.selectBatchIds(ids);
        if (allotVOList==null || allotVOList.isEmpty()) {
            throw new RuntimeException("没有数据");
        }
        List<ExportAllotVO> exportAllotVOS = new ArrayList<>();
        BigDecimal sumMoney = BigDecimal.valueOf(0);
        int count = 0;
        for (int i = 0; i < allotVOList.size(); i++) {
            count++;
            Allot allot = allotVOList.get(i);
            if (allot== null) continue;
            ExportAllotVO exportAllotVO = new ExportAllotVO();
            BeanUtil.copyProperties(allot, exportAllotVO);
            exportAllotVO.setPeopleName(allotMapper.getPeopleName(allot));
            exportAllotVO.setFrameName(allot.getFrame());
            exportAllotVO.setUserName(allotMapper.getUserName(allot));
            sumMoney = sumMoney.add(exportAllotVO.getTotal());
            exportAllotVOS.add(exportAllotVO);
            if(i==allotVOList.size()-1){
                ExportAllotVO lastRow=new ExportAllotVO();
                lastRow.setSumMoney(sumMoney);
                lastRow.setCount(count);
                exportAllotVOS.add(new ExportAllotVO());
                exportAllotVOS.add(lastRow);
            }
        }
        try {
            excel.export("转账单信息", out, ExportAllotVO.class,exportAllotVOS);
        }catch (Exception e){
            throw new RuntimeException(e);
        }

        return out.toByteArray();
    }

}
