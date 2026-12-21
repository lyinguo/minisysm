package com.zeroone.star.moneytransfer.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.zeroone.star.project.components.cash.CashLedger;
import static com.zeroone.star.project.components.cash.CashLedger.Kind.TRANSFER;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.zeroone.star.moneytransfer.entity.Allot;
import com.zeroone.star.moneytransfer.entity.AllotInfo;
import com.zeroone.star.moneytransfer.mapper.AllotInfoMapper;
import com.zeroone.star.moneytransfer.mapper.AllotMapper;
import com.zeroone.star.moneytransfer.service.IAllotService;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j7.money.transfer.*;
import com.zeroone.star.project.query.j7.money.transfer.AllotExamineQuery;
import com.zeroone.star.project.query.j7.money.transfer.AllotQuery;
import lombok.SneakyThrows;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import javax.annotation.Resource;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * <p>
 * 转账单 服务实现类
 * </p>
 *
 * @author hh
 * @since 2025-10-23
 */
@Service
public class AllotServiceImpl extends ServiceImpl<AllotMapper, Allot> implements IAllotService {
     @Resource
     MsAllotMapper msAllotMapper;
    @Resource
    CashLedger cash;
     @Resource
     MsAllotInfoMapper msAllotInfoMapper;
    @Resource
    AllotMapper allotMapper;

    @Resource
    AllotInfoMapper allotInfoMapper;


    @SneakyThrows
    @Override
    public PageDTO<AllotListDTO> listAllot(AllotQuery query) {
        //要联合frame,people,user，alloInfo查询
        // 构建分页查询对象
        Page<Allot> page = new Page<>(query.getPageIndex(), query.getPageSize());
        // 构建查询条件对象
        QueryWrapper<Allot> queryWrapper = new QueryWrapper<>();

        QueryWrapper<AllotInfo> queryWrapper1=new QueryWrapper<>();
        //查询条件

        //单据编号
        queryWrapper.like(!StringUtils.isEmpty(query.getNumber()),"number",query.getNumber());

        //资金账户
        //根据allotinfo找到账户对应的pid从而定位到allot的id
        //可能是转出账户也可能是转入账户
        if(!StringUtils.isEmpty(query.getAccount())){
            queryWrapper1.eq("account",query.getAccount()).or()
                    .eq("tat",query.getAccount());
            List<AllotInfo> allotInfoList=allotInfoMapper.selectList(queryWrapper1);
            Set<String> pids=new HashSet<>();//去重
            if (allotInfoList.isEmpty())
                return PageDTO.create(new Page<AllotListDTO>(query.getPageIndex(),query.getPageSize()));
            if(allotInfoList.size()!=0){
                for(AllotInfo allotInfo:allotInfoList){
                    pids.add(allotInfo.getPid());
                }
                if(pids.size()!=0){
                    queryWrapper.in("id",pids);
                }
            }
        }



        if (query.getTime() != null) {
            queryWrapper.ge("time", query.getTime());
        }

// 结束时间：如果endTime不为null，才添加 time <= endTime
        if (query.getLeaveTime() != null) {
            queryWrapper.lt("time", query.getLeaveTime().plusDays(1));
        }
        //制单人
        queryWrapper.eq(!StringUtils.isEmpty(query.getUser()),"user",query.getUser());
        //审核状态
        queryWrapper.eq(query.getExamine()!=null,"examine",query.getExamine());
        //制单人
        queryWrapper.eq(!StringUtils.isEmpty(query.getPeople()),"people",query.getPeople());
        //备注信息
        queryWrapper.like(!StringUtils.isEmpty(query.getData()),"data",query.getData());
        // 分页查询
        Page<Allot> allotPage = baseMapper.selectPage(page, queryWrapper.orderByDesc("time","id"));

        //因为涉及联表返回值不能直接映射

        List<Allot> allotList=allotPage.getRecords();
        List<AllotListDTO> dtoList=new ArrayList<>();
        for(Allot allot:allotList){
            //先把对应字段转换了
            AllotListDTO dto=msAllotMapper.allotToAllotListDto(allot);
            dto.setFrame(allotMapper.getFrameName(allot));
            dto.setPeople(allotMapper.getPeopleName(allot));
            dto.setUser(allotMapper.getUserName(allot));
            dtoList.add(dto);
        }
        Page<AllotListDTO> pageRes = new Page<>(query.getPageIndex(), query.getPageSize());
        pageRes.setTotal(allotPage.getTotal());
        pageRes.setRecords(dtoList);
        return PageDTO.create(pageRes);

    }
    @Override
    public String saveAllot(AddAllotDTO d) {
        if (d.getTime()==null || d.getAllotInfoList()==null) throw new IllegalArgumentException("请填写日期和转账明细");
        return cash.save(TRANSFER,null,new CashLedger.Draft(d.getNumber(),d.getTime().atStartOfDay(),d.getFrame(),
                d.getPeople(),null,null,d.getTotal(),null,null,d.getFile(),d.getData(),
                d.getAllotInfoList().stream().map(l->new CashLedger.Line(l.getAccount(),l.getTat(),
                        l.getMoney(),l.getData(),l.getSettle())).collect(Collectors.toList())));
    }

    @Transactional
    @Override
    public AllotDetailDTO getAllotdetail(String id ) {

        Allot allot=baseMapper.selectById(id);
        if(allot==null)return  null;
        AllotDetailDTO allotDetailDTO=msAllotMapper.allotToAllotDetailDTO(allot);
      List<AllotInfo> list=allotMapper.getAllotInfoList(id);
      List<AllotInfoDTO> targetList=new ArrayList<>();
      for (AllotInfo allotInfo:list){
          AllotInfoDTO allotInfoDTO=msAllotInfoMapper.allotInfoToAllotInfoDto(allotInfo);
          //返回可读性数据
          allotInfoDTO.setAccount(allotInfoMapper.getAccountName(allotInfo.getAccount()));
          allotInfoDTO.setTat(allotInfoMapper.getAccountName(allotInfo.getTat()));
          targetList.add(allotInfoDTO);
      }

      allotDetailDTO.setAllotInfoDTOList(targetList);
        return allotDetailDTO;
    }

    @Override
    public List<String> removeAllots(List<String> ids) {
        return cash.delete(TRANSFER,ids);
    }

    @Override
    public List<String> examine(AllotExamineQuery query, List<String> ids) {
        Integer state=query.getExamine();
        if (state==null || (state!=0 && state!=1)) throw new IllegalArgumentException("审核状态无效");
        return cash.review(TRANSFER,ids,state==1,null);
    }

    @Override
    public boolean updateAllot(AllotModifyDTO d) {
        if (d.getId()==null || d.getId().trim().isEmpty() || d.getTime()==null || d.getAllotList()==null)
            throw new IllegalArgumentException("请填写单据、日期和明细");
        cash.save(TRANSFER,d.getId(),new CashLedger.Draft(d.getNumber(),d.getTime().atStartOfDay(),null,
                d.getPeople(),null,null,d.getTotal(),null,null,null,d.getData(),
                d.getAllotList().stream().map(l->new CashLedger.Line(l.getAccount(),l.getTat(),
                        l.getMoney(),l.getData(),l.getSettle())).collect(Collectors.toList())));
        return true;
    }
}
