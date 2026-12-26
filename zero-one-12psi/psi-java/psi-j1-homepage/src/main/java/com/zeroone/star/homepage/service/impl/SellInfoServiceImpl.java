package com.zeroone.star.homepage.service.impl;

import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.zeroone.star.homepage.entity.SellInfo;
import com.zeroone.star.homepage.mapper.AccountInfoMapper;
import com.zeroone.star.homepage.mapper.SellInfoMapper;
import com.zeroone.star.homepage.service.ISellInfoService;
import com.zeroone.star.project.dto.j1.homepage.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import javax.annotation.Resource;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;

@Service
public class SellInfoServiceImpl extends ServiceImpl<SellInfoMapper, SellInfo> implements ISellInfoService {
    @Resource
    private AccountInfoMapper accountInfoMapper;

    @Transactional(readOnly = true)
    @Override
    public DataStatisticsDTO getDataStatisticsDTO() {
        LocalDate day = LocalDate.now();
        DataStastics today = statistics(day);
        DataStastics previous = statistics(day.minusDays(1));
        return new DataStatisticsDTO(
                new DailySales(today.getSales(), ratio(today.getSales(), previous.getSales())),
                new DailyGross(today.getGross(), ratio(today.getGross(), previous.getGross())),
                new DailyCount(today.getCount(), ratio(BigDecimal.valueOf(today.getCount()),
                        BigDecimal.valueOf(previous.getCount()))),
                new DailyIncome(today.getIncome(), ratio(today.getIncome(), previous.getIncome())));
    }

    private DataStastics statistics(LocalDate day) {
        DataStastics totals = baseMapper.selectDailySales(day.toString());
        BigDecimal income = accountInfoMapper.getDailyIncome(day.toString());
        totals.setIncome(income == null ? BigDecimal.ZERO : income);
        return totals;
    }

    // The workspace displays today's value as a percentage of yesterday's.
    private static int ratio(BigDecimal current, BigDecimal previous) {
        if (current.signum() == 0) return 0;
        if (previous.signum() == 0) return 100;
        return current.movePointRight(2).divide(previous, 0, RoundingMode.HALF_UP)
                .min(BigDecimal.valueOf(Integer.MAX_VALUE)).max(BigDecimal.valueOf(Integer.MIN_VALUE)).intValue();
    }
}
