package com.zeroone.star.storemanagement.config;

import com.alibaba.cloud.sentinel.SentinelProperties;
import com.alibaba.cloud.sentinel.datasource.RuleType;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleUtil;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

import javax.annotation.PostConstruct;
import java.io.IOException;
import java.io.InputStream;
import java.util.Collections;
import java.util.List;
import java.util.function.Predicate;

/** Sentinel's watched file source needs a physical file. Bundled defaults are read once at startup. */
@Slf4j
@Component
@ConditionalOnProperty(prefix = "spring.cloud.sentinel", name = "enabled", havingValue = "true", matchIfMissing = true)
class BundledSentinelRules {
    private final SentinelProperties properties;
    private final ObjectMapper mapper;

    BundledSentinelRules(SentinelProperties properties, ObjectMapper mapper) {
        this.properties = properties;
        this.mapper = mapper;
    }

    @PostConstruct
    void load() throws IOException {
        // Validate both lists before changing either global manager.
        List<FlowRule> flow = hasSource(RuleType.FLOW) || !FlowRuleManager.getRules().isEmpty()
                ? Collections.emptyList() : read("flowrule.json", FlowRule.class, FlowRuleUtil::isValidRule);
        List<DegradeRule> degrade = hasSource(RuleType.DEGRADE) || !DegradeRuleManager.getRules().isEmpty()
                ? Collections.emptyList() : read("degraderule.json", DegradeRule.class, DegradeRuleManager::isValidRule);
        if (!flow.isEmpty()) {
            FlowRuleManager.loadRules(flow);
        }
        if (!degrade.isEmpty()) {
            DegradeRuleManager.loadRules(degrade);
        }
        log.info("Loaded bundled Sentinel rules: flow={}, degrade={}", flow.size(), degrade.size());
    }

    private boolean hasSource(RuleType type) {
        return properties.getDatasource().values().stream()
                .anyMatch(source -> source.getValidDataSourceProperties().getRuleType() == type);
    }

    private <T> List<T> read(String path, Class<T> type, Predicate<T> valid) throws IOException {
        try (InputStream input = new ClassPathResource(path).getInputStream()) {
            List<T> rules = mapper.readValue(input, mapper.getTypeFactory().constructCollectionType(List.class, type));
            if (rules == null || rules.stream().anyMatch(rule -> rule == null || !valid.test(rule))) {
                throw new IOException("Invalid Sentinel rules in " + path);
            }
            return rules;
        }
    }
}
