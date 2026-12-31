package com.zeroone.star.gateway.config;

import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.param.ParamFlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.param.ParamFlowRuleManager;
import com.zeroone.star.gateway.config.BusinessRoute.Area;
import com.zeroone.star.gateway.config.BusinessRoute.Operation;
import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;
import org.springframework.util.Assert;

import javax.annotation.PostConstruct;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

@Data
@Component
@ConfigurationProperties("psi.traffic")
public class BusinessTraffic {
    private int minSamples;
    private int windowSeconds;
    private int openSeconds;
    private double errorRatio;
    private Map<Operation, Limit> limits = new EnumMap<>(Operation.class);

    @Data
    public static class Limit {
        private int qps;
        private int concurrent;
        private int timeoutSeconds;
    }

    @PostConstruct
    void configure() {
        Assert.isTrue(minSamples > 0 && windowSeconds > 0 && openSeconds > 0
                && errorRatio > 0 && errorRatio < 1, "Invalid gateway circuit breaker settings");
        List<FlowRule> concurrency = new ArrayList<>();
        List<ParamFlowRule> accounts = new ArrayList<>();
        List<DegradeRule> circuits = new ArrayList<>();
        for (Area area : Area.values()) {
            for (Operation operation : area.operations) {
                BusinessRoute route = new BusinessRoute(area, operation);
                String name = route.resource();
                Limit limit = limits.get(operation);
                Assert.isTrue(limit != null && limit.qps > 0 && limit.concurrent > 0, "Missing limits for " + name);
                Assert.isTrue(operation.readOnly ? limit.timeoutSeconds > 0 : limit.timeoutSeconds == 0,
                        "Only read operations can have deadlines: " + name);
                concurrency.add(new FlowRule(name).setGrade(RuleConstant.FLOW_GRADE_THREAD)
                        .setCount(limit.concurrent));
                accounts.add(new ParamFlowRule(route.accountResource()).setParamIdx(0).setCount(limit.qps));
                if (operation.readOnly) {
                    circuits.add(new DegradeRule(name).setGrade(RuleConstant.DEGRADE_GRADE_EXCEPTION_RATIO)
                            .setMinRequestAmount(minSamples).setStatIntervalMs(Math.multiplyExact(windowSeconds, 1000))
                            .setCount(errorRatio).setTimeWindow(openSeconds));
                }
            }
        }
        FlowRuleManager.loadRules(concurrency);
        ParamFlowRuleManager.loadRules(accounts);
        DegradeRuleManager.loadRules(circuits);
    }
}
