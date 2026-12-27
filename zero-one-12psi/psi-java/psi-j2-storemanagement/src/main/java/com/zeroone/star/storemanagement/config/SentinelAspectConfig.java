package com.zeroone.star.storemanagement.config;

import com.alibaba.csp.sentinel.adapter.spring.webmvc.callback.BlockExceptionHandler;
import com.alibaba.csp.sentinel.annotation.aspectj.SentinelResourceAspect;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeException;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.boot.autoconfigure.condition.ConditionalOnMissingBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;

@Configuration
public class SentinelAspectConfig {

    @Bean
    public SentinelResourceAspect sentinelResourceAspect() {
        return new SentinelResourceAspect();
    }

    @Bean
    @ConditionalOnMissingBean(BlockExceptionHandler.class)
    public BlockExceptionHandler warehouseBlockHandler(ObjectMapper mapper) {
        return (request, response, cause) -> {
            boolean open = cause instanceof DegradeException;
            DegradeRule breaker = open ? ((DegradeException) cause).getRule() : null;
            int retrySeconds = breaker == null ? 1 : Math.max(1, breaker.getTimeWindow());
            int status = (open ? HttpStatus.SERVICE_UNAVAILABLE : HttpStatus.TOO_MANY_REQUESTS).value();
            response.setStatus(status);
            response.setHeader(HttpHeaders.RETRY_AFTER, Integer.toString(retrySeconds));
            response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
            response.setContentType(MediaType.APPLICATION_JSON_VALUE);
            response.setCharacterEncoding("UTF-8");
            String message = open ? "仓库服务暂时繁忙，请稍后重试" : "仓库请求过于频繁，请稍后重试";
            mapper.writeValue(response.getOutputStream(), mapper.createObjectNode()
                    .put("code", status).put("message", message).putNull("data"));
        };
    }
}
