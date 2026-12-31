package com.zeroone.star.storemanagement.config;

import com.alibaba.cloud.sentinel.SentinelProperties;
import com.alibaba.cloud.sentinel.datasource.RuleType;
import com.alibaba.cloud.sentinel.datasource.config.DataSourcePropertiesConfiguration;
import com.alibaba.cloud.sentinel.datasource.config.FileDataSourceProperties;
import com.alibaba.csp.sentinel.adapter.spring.webmvc.SentinelWebInterceptor;
import com.alibaba.csp.sentinel.adapter.spring.webmvc.config.SentinelWebMvcConfig;
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.annotation.aspectj.SentinelResourceAspect;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zeroone.star.storemanagement.controller.BatchQueryController;
import com.zeroone.star.storemanagement.controller.InventoryQueryController;
import com.zeroone.star.storemanagement.controller.OtherInController;
import com.zeroone.star.storemanagement.controller.OtherOutController;
import com.zeroone.star.storemanagement.controller.SerialQueryController;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.servlet.HandlerMapping;

import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import static com.alibaba.csp.sentinel.slots.block.RuleConstant.*;
import static org.junit.jupiter.api.Assertions.*;

class BundledSentinelRulesTest {
    private static final String BATCH = "/batch/list";
    private static final String INVENTORY = "/inventory/query/list/select";
    private static final String EXPORT = "/inventory/export";
    private final ObjectMapper mapper = new ObjectMapper();
    private final SentinelProperties properties = new SentinelProperties();
    private final BundledSentinelRules rules = new BundledSentinelRules(properties, mapper);
    private final List<FlowRule> previousFlow = FlowRuleManager.getRules();
    private final List<DegradeRule> previousDegrade = DegradeRuleManager.getRules();
    private SentinelWebInterceptor interceptor;

    @BeforeEach
    void setUp() {
        FlowRuleManager.loadRules(Collections.emptyList());
        DegradeRuleManager.loadRules(Collections.emptyList());
        SentinelWebMvcConfig config = new SentinelWebMvcConfig();
        config.setBlockExceptionHandler(new SentinelAspectConfig().warehouseBlockHandler(mapper));
        interceptor = new SentinelWebInterceptor(config);
    }

    @AfterEach
    void restoreRules() {
        FlowRuleManager.loadRules(previousFlow);
        DegradeRuleManager.loadRules(previousDegrade);
    }

    @Test
    void defaultRulesCoverWarehouseReadsAndExportsOnly() throws Exception {
        rules.load();
        Set<String> queries = new HashSet<>(Arrays.asList(INVENTORY, INVENTORY + "/detail",
                BATCH, "/batch/detail", "/serial/list"));
        Set<String> exports = new HashSet<>();
        Set<String> routes = new HashSet<>();
        for (Class<?> controller : Arrays.asList(InventoryQueryController.class, BatchQueryController.class,
                SerialQueryController.class, OtherInController.class, OtherOutController.class)) {
            String base = controller.getAnnotation(RequestMapping.class).value()[0];
            for (Method method : controller.getDeclaredMethods()) {
                GetMapping mapping = method.getAnnotation(GetMapping.class);
                if (mapping == null) continue;
                for (String path : mapping.value()) {
                    routes.add(base + path);
                    if (path.startsWith("/export")) exports.add(base + path);
                }
            }
        }
        assertTrue(routes.containsAll(queries));
        assertEquals(8, exports.size());
        Set<String> protectedPaths = new HashSet<>(queries);
        protectedPaths.addAll(exports);
        List<FlowRule> flow = FlowRuleManager.getRules();
        assertEquals(queries.size() + protectedPaths.size(), flow.size());
        for (String path : protectedPaths) {
            Map<Integer, Double> limits = flow.stream().filter(rule -> path.equals(rule.getResource()))
                    .collect(Collectors.toMap(FlowRule::getGrade, FlowRule::getCount));
            boolean export = exports.contains(path);
            assertEquals(export ? 2.0 : 6.0, limits.get(FLOW_GRADE_THREAD));
            if (!export) assertEquals(path.equals(BATCH) ? 60.0 : 30.0, limits.get(FLOW_GRADE_QPS));
        }
        FlowRule batchReads = flow.stream().filter(rule -> BATCH.equals(rule.getResource())
                && rule.getGrade() == FLOW_GRADE_QPS).findFirst().get();
        assertEquals(CONTROL_BEHAVIOR_RATE_LIMITER, batchReads.getControlBehavior());
        assertEquals(100, batchReads.getMaxQueueingTimeMs());
        List<DegradeRule> breakers = DegradeRuleManager.getRules();
        assertEquals(protectedPaths, breakers.stream().map(DegradeRule::getResource).collect(Collectors.toSet()));
        assertEquals(protectedPaths.size(), breakers.size());
        for (DegradeRule rule : breakers) {
            boolean export = exports.contains(rule.getResource());
            assertEquals(DEGRADE_GRADE_RT, rule.getGrade());
            assertEquals(export ? 8000 : 2000, rule.getCount());
            assertEquals(export ? 0.75 : 0.6, rule.getSlowRatioThreshold());
            assertEquals(export ? 4 : 20, rule.getMinRequestAmount());
            assertEquals(export ? 30000 : 10000, rule.getStatIntervalMs());
            assertEquals(export ? 15 : 10, rule.getTimeWindow());
        }
    }

    private MockHttpServletRequest request(String method, String path) {
        MockHttpServletRequest request = new MockHttpServletRequest(method, path);
        request.setAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE, path);
        return request;
    }

    private MockHttpServletResponse invoke(String method, String path, int durationMs) throws Exception {
        MockHttpServletRequest request = request(method, path);
        MockHttpServletResponse response = new MockHttpServletResponse();
        if (interceptor.preHandle(request, response, this)) {
            try {
                if (durationMs > 0) Thread.sleep(durationMs);
            } finally {
                interceptor.afterCompletion(request, response, this, null);
            }
        }
        return response;
    }

    private void assertBlocked(String path, int code, int wait) throws Exception {
        MockHttpServletResponse response = invoke("GET", path, 0);
        assertEquals(code, response.getStatus());
        assertEquals(String.valueOf(wait), response.getHeader("Retry-After"));
        assertEquals("no-store", response.getHeader("Cache-Control"));
        assertTrue(response.getContentType().startsWith("application/json"));
        JsonNode body = mapper.readTree(response.getContentAsByteArray());
        assertEquals(code, body.get("code").intValue());
        assertTrue(body.get("message").asText().contains("重试"));
        assertTrue(body.get("data").isNull());
    }

    @Test
    void queryRateLimitReturns429AndDoesNotBlockOtherRoutes() throws Exception {
        FlowRule rule = new FlowRule(BATCH).setGrade(FLOW_GRADE_QPS).setCount(1);
        FlowRuleManager.loadRules(Collections.singletonList(rule));
        assertEquals(200, invoke("GET", BATCH, 0).getStatus());
        assertBlocked(BATCH, 429, 1);
        assertEquals(200, invoke("GET", INVENTORY, 0).getStatus());
        assertEquals(200, invoke("POST", "/transfer/documents/audit", 0).getStatus());
    }

    @Test
    void exportReleasesCapacityAfterCompletion() throws Exception {
        FlowRule rule = new FlowRule(EXPORT).setGrade(FLOW_GRADE_THREAD).setCount(1);
        FlowRuleManager.loadRules(Collections.singletonList(rule));
        MockHttpServletRequest first = request("GET", EXPORT);
        MockHttpServletResponse response = new MockHttpServletResponse();
        assertTrue(interceptor.preHandle(first, response, this));
        try {
            assertBlocked(EXPORT, 429, 1);
        } finally {
            interceptor.afterCompletion(first, response, this, null);
        }
        assertEquals(200, invoke("GET", EXPORT, 0).getStatus());
    }

    @Test
    void slowQueryOpensCircuitAndFastProbeRestoresService() throws Exception {
        DegradeRule rule = new DegradeRule(INVENTORY).setGrade(DEGRADE_GRADE_RT).setCount(100)
                .setMinRequestAmount(1).setSlowRatioThreshold(0.6).setStatIntervalMs(10000).setTimeWindow(1);
        DegradeRuleManager.loadRules(Collections.singletonList(rule));
        assertEquals(200, invoke("GET", INVENTORY, 160).getStatus());
        assertBlocked(INVENTORY, 503, 1);
        assertEquals(200, invoke("POST", "/verify/documents", 0).getStatus());
        Thread.sleep(1100);
        assertEquals(200, invoke("GET", INVENTORY, 0).getStatus());
        assertEquals(200, invoke("GET", INVENTORY, 0).getStatus());
    }

    @Test
    void externalFlowSourceOwnsFlowEvenBeforeItsFirstUpdate() throws Exception {
        FileDataSourceProperties file = new FileDataSourceProperties();
        file.setRuleType(RuleType.FLOW);
        properties.getDatasource().put("external", new DataSourcePropertiesConfiguration(file));
        rules.load();
        assertTrue(FlowRuleManager.getRules().isEmpty());
        assertTrue(DegradeRuleManager.hasConfig(BATCH));
    }

    @Test
    void externalBreakerSourceLeavesBundledFlowRulesActive() throws Exception {
        FileDataSourceProperties file = new FileDataSourceProperties();
        file.setRuleType(RuleType.DEGRADE);
        properties.getDatasource().put("external", new DataSourcePropertiesConfiguration(file));
        rules.load();
        assertTrue(DegradeRuleManager.getRules().isEmpty());
        assertFalse(FlowRuleManager.getRules().isEmpty());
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
