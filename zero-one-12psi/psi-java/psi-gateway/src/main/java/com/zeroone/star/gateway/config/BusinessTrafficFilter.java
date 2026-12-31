package com.zeroone.star.gateway.config;

import com.alibaba.csp.sentinel.AsyncEntry;
import com.alibaba.csp.sentinel.EntryType;
import com.alibaba.csp.sentinel.SphU;
import com.alibaba.csp.sentinel.Tracer;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeException;
import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowException;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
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
import reactor.util.retry.Retry;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

@Component
@RequiredArgsConstructor
public class BusinessTrafficFilter implements GlobalFilter, Ordered {
    private final BusinessTraffic traffic;
    private final ObjectMapper mapper;
    private final AtomicInteger waitingDrafts = new AtomicInteger();
    private final AtomicInteger waitingReviews = new AtomicInteger();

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
        // Charge each arriving request once, irrespective of how long admission takes.
        String accountResource = route.accountResource();
        if (!accountResource.equals(route.resource())) {
            try {
                SphU.entry(accountResource, EntryType.OUT, 1, arguments).exit(1, arguments);
            } catch (BlockException limited) {
                return reject(exchange, HttpStatus.TOO_MANY_REQUESTS, "操作过于频繁，请稍后重试", 1);
            }
        }
        Mono<AsyncEntry> acquire = Mono.fromCallable(() -> SphU.asyncEntry(route.resource(), EntryType.OUT, 1, arguments));
        Mono<AsyncEntry> admitted = route.isWaitForCapacity()
                ? acquire.onErrorResume(BusinessTrafficFilter::concurrencyFull,
                    busy -> waitForCapacity(acquire, operation, busy))
                : acquire;
        return admitted.onErrorResume(DegradeException.class, open ->
                    reject(exchange, HttpStatus.SERVICE_UNAVAILABLE, unavailable(operation), traffic.getOpenSeconds()).then(Mono.empty()))
                .onErrorResume(BlockException.class, limited ->
                    reject(exchange, HttpStatus.TOO_MANY_REQUESTS, "操作过于频繁，请稍后重试", 1).then(Mono.empty()))
                .flatMap(entry -> forward(exchange, chain, operation, entry, arguments))
                .doOnDiscard(AsyncEntry.class, entry -> entry.exit(1, arguments));
    }

    private static boolean concurrencyFull(Throwable error) {
        if (!(error instanceof FlowException)) return false;
        Object rule = ((FlowException) error).getRule();
        return rule instanceof FlowRule && ((FlowRule) rule).getGrade() == RuleConstant.FLOW_GRADE_THREAD;
    }

    // Only admission is retried. Once forwarded, a write is never replayed.
    private Mono<AsyncEntry> waitForCapacity(Mono<AsyncEntry> acquire, Operation operation, Throwable busy) {
        AtomicInteger waiting = operation == Operation.EDIT ? waitingDrafts : waitingReviews;
        if (waiting.incrementAndGet() > traffic.getLimits().get(operation).getConcurrent()) {
            waiting.decrementAndGet();
            return Mono.error(busy);
        }
        Duration interval = Duration.ofMillis(25);
        return Mono.delay(interval).then(acquire.retryWhen(Retry.fixedDelay(29, interval)
                    .filter(BusinessTrafficFilter::concurrencyFull)
                    .onRetryExhaustedThrow((spec, signal) -> signal.failure())))
                .doFinally(signal -> waiting.decrementAndGet());
    }

    private Mono<Void> forward(ServerWebExchange exchange, GatewayFilterChain chain, Operation operation,
                               AsyncEntry entry, Object[] arguments) {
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
        }).doFinally(signal -> entry.exit(1, arguments));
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
