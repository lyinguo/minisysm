package com.zeroone.star.gateway.config;

import com.alibaba.csp.sentinel.AsyncEntry;
import com.alibaba.csp.sentinel.EntryType;
import com.alibaba.csp.sentinel.SphU;
import com.alibaba.csp.sentinel.Tracer;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeException;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zeroone.star.gateway.config.BusinessRoute.Operation;
import com.zeroone.star.project.vo.JsonVO;
import lombok.RequiredArgsConstructor;
import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.cloud.gateway.filter.GlobalFilter;
import org.springframework.core.Ordered;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

@Component
@RequiredArgsConstructor
public class BusinessTrafficFilter implements GlobalFilter, Ordered {
    private final BusinessTraffic traffic;
    private final ObjectMapper mapper;
    private final ConcurrentMap<String, WriteAdmission> admissions = new ConcurrentHashMap<>();

    @Override
    public int getOrder() {
        // Authenticate and strip aliases first. Measure until the upstream returns its headers.
        return 10;
    }

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        BusinessRoute route = BusinessRoute.match(exchange.getRequest().getMethod(),
                exchange.getRequest().getPath().pathWithinApplication());
        if (route == null) return chain.filter(exchange);
        return Mono.defer(() -> protect(exchange, chain, route));
    }

    private Mono<Void> protect(ServerWebExchange exchange, GatewayFilterChain chain, BusinessRoute route) {
        Operation operation = route.getOperation();
        String actor = exchange.getAttribute(FollowupAccessFilter.ACTOR);
        if (actor == null || operation == Operation.LOGIN) {
            InetSocketAddress remote = exchange.getRequest().getRemoteAddress();
            actor = "peer:" + (remote == null ? "unknown" : remote.getHostString());
        }
        Object[] arguments = {route.rateKey(actor)};
        Mono<Void> dispatch = Mono.defer(() -> dispatch(exchange, chain, route, arguments));
        String accountResource = route.accountResource();
        if (accountResource.equals(route.resource())) return dispatch;

        // Charge the account once. An over-quota request never holds a queue slot.
        try {
            SphU.entry(accountResource, EntryType.OUT, 1, arguments).exit(1, arguments);
        } catch (BlockException limited) {
            return reject(exchange, HttpStatus.TOO_MANY_REQUESTS, "操作过于频繁，请稍后重试", 1);
        }
        WriteAdmission admission = admissions.computeIfAbsent(route.resource(), key ->
                new WriteAdmission(traffic.getLimits().get(operation).getConcurrent(),
                        Duration.ofMillis(operation == Operation.POSTING ? 1500 : 750)));
        return admission.submit(route.isWaitForCapacity(), dispatch, Mono.defer(() ->
                reject(exchange, HttpStatus.TOO_MANY_REQUESTS, "当前单据处理繁忙，请稍后重试", 1)));
    }

    private Mono<Void> dispatch(ServerWebExchange exchange, GatewayFilterChain chain, BusinessRoute route,
                                Object[] arguments) {
        AsyncEntry entry;
        try {
            entry = SphU.asyncEntry(route.resource(), EntryType.OUT, 1, arguments);
        } catch (DegradeException open) {
            return reject(exchange, HttpStatus.SERVICE_UNAVAILABLE, unavailable(route.getOperation()), traffic.getOpenSeconds());
        } catch (BlockException limited) {
            return reject(exchange, HttpStatus.TOO_MANY_REQUESTS, "操作过于频繁，请稍后重试", 1);
        }
        // Eager cleanup returns Sentinel capacity before the next waiter is dispatched.
        return Mono.using(() -> entry, acquired -> forward(exchange, chain, route.getOperation(), acquired),
                acquired -> acquired.exit(1, arguments));
    }

    private Mono<Void> forward(ServerWebExchange exchange, GatewayFilterChain chain, Operation operation,
                               AsyncEntry entry) {
        Mono<Void> forward = Mono.defer(() -> chain.filter(exchange));
        if (operation.readOnly) {
            int seconds = traffic.getLimits().get(operation).getTimeoutSeconds();
            forward = forward.timeout(Duration.ofSeconds(seconds));
        }
        return forward.doOnSuccess(ignored -> {
            HttpStatus status = exchange.getResponse().getStatusCode();
            if (status != null && status.is5xxServerError()) {
                Tracer.traceEntry(new ResponseStatusException(status), entry);
            }
        }).onErrorResume(error -> {
            if (error instanceof ResponseStatusException &&
                    !((ResponseStatusException) error).getStatus().is5xxServerError()) return Mono.error(error);
            Tracer.traceEntry(error, entry);
            if (exchange.getResponse().isCommitted() || !isUnavailable(error)) return Mono.error(error);
            return reject(exchange, HttpStatus.SERVICE_UNAVAILABLE, unavailable(operation),
                    operation.readOnly ? 1 : 0);
        });
    }

    private static boolean isUnavailable(Throwable error) {
        return error instanceof IOException || error instanceof TimeoutException ||
                error instanceof ResponseStatusException;
    }

    private static String unavailable(Operation operation) {
        switch (operation) {
            case PANEL: return "该面板暂时无法加载，请稍后刷新";
            case EXPORT: return "导出服务暂时不可用，请稍后重新导出";
            case PREVIEW: return "导入预览暂时不可用，请稍后重新预览";
            case LOOKUP: case REPORT: return "暂时无法查询，请稍后重试";
            case LIVE: return "实时数据暂时无法核实，请重新查询后再操作";
            case LOGIN: return "登录服务暂时不可用，请稍后重试";
            case BACKUP: return "备份服务暂时不可用，请稍后重试";
            default: return "操作结果暂时无法确认，请先查询原单或记录，避免重复提交";
        }
    }

    private Mono<Void> reject(ServerWebExchange exchange, HttpStatus status, String message, int retrySeconds) {
        ServerHttpResponse response = exchange.getResponse();
        response.setStatusCode(status);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl("no-store");
        if (retrySeconds > 0) response.getHeaders().set(HttpHeaders.RETRY_AFTER, String.valueOf(retrySeconds));
        try {
            byte[] json = mapper.writeValueAsBytes(JsonVO.create(null, status.value(), message));
            return response.writeWith(Mono.just(response.bufferFactory().wrap(json)));
        } catch (JsonProcessingException ex) {
            return Mono.error(ex);
        }
    }
}
