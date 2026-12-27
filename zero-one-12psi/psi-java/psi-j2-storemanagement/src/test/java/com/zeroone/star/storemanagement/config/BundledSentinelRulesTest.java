package com.zeroone.star.storemanagement.config;

import com.alibaba.cloud.sentinel.SentinelProperties;
import com.alibaba.cloud.sentinel.datasource.RuleType;
import com.alibaba.cloud.sentinel.datasource.config.DataSourcePropertiesConfiguration;
import com.alibaba.cloud.sentinel.datasource.config.FileDataSourceProperties;
import com.alibaba.csp.sentinel.Entry;
import com.alibaba.csp.sentinel.SphU;
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.annotation.aspectj.SentinelResourceAspect;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeException;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.FlowException;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;

import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class BundledSentinelRulesTest {
    private static final String SAMPLE = "GET:http://localhost:8090/sample";
    private final SentinelProperties properties = new SentinelProperties();
    private final BundledSentinelRules rules = new BundledSentinelRules(properties, new ObjectMapper());
    private final List<FlowRule> previousFlow = FlowRuleManager.getRules();
    private final List<DegradeRule> previousDegrade = DegradeRuleManager.getRules();

    @BeforeEach
    void clearRules() {
        FlowRuleManager.loadRules(Collections.emptyList());
        DegradeRuleManager.loadRules(Collections.emptyList());
    }

    @AfterEach
    void restoreRules() {
        FlowRuleManager.loadRules(previousFlow);
        DegradeRuleManager.loadRules(previousDegrade);
    }

    @Test
    void packagedRulesLimitAndBreakOnlyTheirOwnResources() throws Exception {
        rules.load();
        assertEquals(2, FlowRuleManager.getRules().size());
        assertEquals(1, DegradeRuleManager.getRules().size());
        assertTrue(DegradeRuleManager.hasConfig(SAMPLE));
        SphU.entry("/cpp/query").exit();
        assertThrows(FlowException.class, () -> SphU.entry("/cpp/query").exit());
        try (Entry ignored = SphU.entry(SAMPLE)) {
            Thread.sleep(1100);
        }
        assertThrows(DegradeException.class, () -> SphU.entry(SAMPLE).exit());
        SphU.entry("/batch/list").exit();
        SphU.entry("/batch/list").exit();
    }

    @Test
    void externalFlowSourceOwnsFlowEvenBeforeItsFirstUpdate() throws Exception {
        FileDataSourceProperties file = new FileDataSourceProperties();
        file.setRuleType(RuleType.FLOW);
        properties.getDatasource().put("external", new DataSourcePropertiesConfiguration(file));
        rules.load();
        assertTrue(FlowRuleManager.getRules().isEmpty());
        assertTrue(DegradeRuleManager.hasConfig(SAMPLE));
    }

    @Test
    void startupPreservesPreviouslyInstalledRules() throws Exception {
        FlowRule existing = new FlowRule("external").setCount(80);
        FlowRuleManager.loadRules(Collections.singletonList(existing));
        rules.load();
        assertEquals(Collections.singletonList(existing), FlowRuleManager.getRules());
    }

    @Test
    void annotatedFallbackStillHandlesServiceFailures() throws Exception {
        rules.load();
        AspectJProxyFactory factory = new AspectJProxyFactory(new Probe());
        factory.addAspect(new SentinelResourceAspect());
        Probe probe = factory.getProxy();
        assertEquals("unavailable", probe.query());
    }

    public static class Probe {
        @SentinelResource(value = "test-failing-query", fallback = "fallback")
        public String query() {
            throw new IllegalStateException("test failure");
        }

        public String fallback(Throwable cause) {
            return "unavailable";
        }
    }
}
