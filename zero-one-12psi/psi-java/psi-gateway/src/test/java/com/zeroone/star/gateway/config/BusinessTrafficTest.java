package com.zeroone.star.gateway.config;

import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import com.alibaba.csp.sentinel.slots.block.flow.param.ParamFlowRuleManager;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.PathContainer;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

import java.io.IOException;
import java.time.Duration;
import java.util.Collections;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static com.zeroone.star.gateway.config.BusinessRoute.Operation.*;
import static org.junit.jupiter.api.Assertions.*;

class BusinessTrafficTest {
    private static BusinessRoute match(String method, String path) {
        return BusinessRoute.match(HttpMethod.valueOf(method), PathContainer.parsePath(path));
    }

    private static BusinessTraffic settings() throws IOException {
        StandardEnvironment environment = new StandardEnvironment();
        environment.getPropertySources().addFirst(new YamlPropertySourceLoader()
                .load("gateway", new ClassPathResource("application.yaml")).get(0));
        return Binder.get(environment).bind("psi.traffic", BusinessTraffic.class).get();
    }

    @AfterEach
    void reset() {
        FlowRuleManager.loadRules(Collections.emptyList());
        ParamFlowRuleManager.loadRules(Collections.emptyList());
        DegradeRuleManager.loadRules(Collections.emptyList());
    }

    @Test
    void documentIdsAndServiceAliasesCannotCreateNewBudgets() {
        assertEquals(match("PUT", "/purchase-order/audit"), match("PUT", "/j3-purchase/purchase-order/audit/"));
        assertEquals(match("POST", "/transfer/report-documents/entry/1/audit"),
                match("POST", "/j2-store/otherin/examine"));
        assertEquals(match("POST", "/transfer/report-documents/swap/2/audit"),
                match("POST", "/j2-store/transfer/documents/audit"));
        assertEquals(match("POST", "/verify/documents/1/audit"),
                match("POST", "/j2-store/verify/documents/other/audit"));
        assertNotEquals(match("POST", "/verify/documents/1/audit"),
                match("POST", "/j2-store/transfer/documents/audit"));
        for (String path : new String[]{"/purchase-order/receive", "/purchase-note/verification",
                "/purchase-return-form/approve", "/sale/form/examine", "/sale/order/saleOrdersVerify",
                "/sale/return/return/check", "/payment-order/settle", "/fund/receipt/audit",
                "/verification-sheet/approve", "/finance/other-income/examine", "/allot/examineAllots"}) {
            assertEquals(POSTING, match("POST", path).getOperation(), path);
        }
        assertEquals(EDIT, match("PUT", "/sale/order/export-id").getOperation());
        assertEquals(UPLOAD, match("POST", "/payment-order/addmore").getOperation());
        assertEquals(UPLOAD, match("POST", "/fund/receipt/import-confirm").getOperation());
        assertEquals(EXPORT, match("POST", "/purchase-order/export/detail").getOperation());
        assertEquals(EXPORT, match("GET", "/sale/order/saleOrderExportSimple").getOperation());
        assertEquals(EXPORT, match("GET", "/batch/exportDetail").getOperation());
        assertEquals(BACKUP, match("GET", "/homepage/system/backup/download").getOperation());
    }

    @Test
    void separateLiveReadsAndIndependentPanelsFromWrites() {
        assertEquals(LIVE, match("POST", "/sale/order/stock-plan").getOperation());
        assertEquals(LIVE, match("POST", "/j3-purchase/purchase-order/supply/eligible").getOperation());
        assertEquals(LOOKUP, match("POST", "/sale/order/saleOrdersList").getOperation());
        assertEquals(LOOKUP, match("POST", "/fund/receipt/fundReceiptDetail").getOperation());
        assertNotEquals(match("GET", "/homepage/query-data-statistics"),
                match("GET", "/homepage/query-overview-sales"));
        assertNotEquals(match("GET", "/j5-reportmanagement/sales-profit"),
                match("GET", "/j5-reportmanagement/procurement-detail-form"));
        assertNull(match("GET", "/login/get-menus"));
        assertNull(match("POST", "/login/refresh-token"));
        assertNull(match("OPTIONS", "/purchase-order/receive"));
    }

    @Test
    void postingStepsShareConcurrencyButHaveIndependentRateLimits() {
        BusinessRoute order = match("PUT", "/purchase-order/audit");
        BusinessRoute receipt = match("POST", "/purchase-order/receive");
        BusinessRoute check = match("POST", "/purchase-note/verification");
        BusinessRoute post = match("POST", "/purchase-note/audit");
        assertEquals(order.resource(), receipt.resource());
        assertEquals(order.resource(), post.resource());
        assertNotEquals(order.rateKey("user"), post.rateKey("user"));
        assertNotEquals(receipt.rateKey("user"), post.rateKey("user"));
        assertNotEquals(check.rateKey("user"), post.rateKey("user"));
        assertEquals(match("POST", "/payment-order/for-purchase/a").rateKey("user"),
                match("POST", "/payment-order/for-purchase/b").rateKey("user"));
        assertEquals(PREVIEW, match("POST", "/payment-order/import-preview").getOperation());
        assertEquals(PREVIEW, match("POST", "/fund/receipt/import-preview").getOperation());
    }

    @Test
    void onlyReadsHaveBreakersAndTimeouts() throws Exception {
        BusinessTraffic traffic = settings();
        traffic.configure();
        assertTrue(DegradeRuleManager.hasConfig(match("GET", "/inventory/query/list/select").resource()));
        assertFalse(DegradeRuleManager.hasConfig(match("POST", "/payment-order/settle").resource()));
        traffic.getLimits().get(POSTING).setTimeoutSeconds(1);
        assertThrows(IllegalArgumentException.class, traffic::configure);
    }

    private static MockServerWebExchange query(String path, String actor) {
        MockServerWebExchange call = MockServerWebExchange.from(MockServerHttpRequest.get(path));
        call.getAttributes().put(FollowupAccessFilter.ACTOR, actor);
        return call;
    }

    @Test
    void cancellationReleasesCapacityAndDoesNotBlockAnotherDomain() throws Exception {
        BusinessTraffic traffic = settings();
        traffic.getLimits().get(LOOKUP).setConcurrent(1);
        traffic.configure();
        BusinessTrafficFilter filter = new BusinessTrafficFilter(traffic, new ObjectMapper());
        Disposable held = filter.filter(query("/batch/list", "a"), e -> Mono.never()).subscribe();
        try {
            MockServerWebExchange other = query("/batch/list", "b");
            filter.filter(other, e -> Mono.error(new AssertionError("overloaded"))).block();
            assertEquals(HttpStatus.TOO_MANY_REQUESTS, other.getResponse().getStatusCode());
            filter.filter(query("/sale/order/detail", "b"), e -> Mono.empty()).block();
        } finally {
            held.dispose();
        }
        MockServerWebExchange next = query("/batch/list", "b");
        filter.filter(next, e -> Mono.empty()).block();
        assertNull(next.getResponse().getStatusCode());
    }

    @Test
    void shipmentBurstsWaitBeforeDispatchAndKeepTheWaitListBounded() throws Exception {
        BusinessTraffic traffic = settings();
        traffic.getLimits().get(POSTING).setConcurrent(1);
        traffic.getLimits().get(POSTING).setQps(1);
        traffic.configure();
        BusinessTrafficFilter filter = new BusinessTrafficFilter(traffic, new ObjectMapper());
        AtomicInteger writes = new AtomicInteger();
        String path = "/sale/form/examine";
        Disposable held = filter.filter(shipment(path, "a"), e -> Mono.never()).subscribe();
        try {
            CompletableFuture<Void> cancelled = filter.filter(shipment(path, "b"), e -> {
                fail("Cancelled admission must not dispatch");
                return Mono.empty();
            }).toFuture();
            cancelled.cancel(false);
            CompletableFuture<Void> queued = filter.filter(shipment(path, "c"), e -> {
                writes.incrementAndGet();
                return Mono.empty();
            }).toFuture();
            MockServerWebExchange excess = shipment(path, "d");
            filter.filter(excess, e -> Mono.error(new AssertionError("Excess write dispatched"))).block();
            assertEquals(HttpStatus.TOO_MANY_REQUESTS, excess.getResponse().getStatusCode());
            assertEquals(0, writes.get());
            assertFalse(queued.isDone());
            held.dispose();
            queued.get(2, TimeUnit.SECONDS);
            assertEquals(1, writes.get());
            MockServerWebExchange repeat = shipment(path, "c");
            filter.filter(repeat, e -> Mono.error(new AssertionError("Account quota bypassed"))).block();
            assertEquals(HttpStatus.TOO_MANY_REQUESTS, repeat.getResponse().getStatusCode());
        } finally {
            held.dispose();
        }
    }

    @Test
    void ordersWaitForCapacityAndRemainIsolatedByModule() throws Exception {
        BusinessTraffic traffic = settings();
        traffic.getLimits().get(POSTING).setConcurrent(1);
        traffic.configure();
        BusinessTrafficFilter filter = new BusinessTrafficFilter(traffic, new ObjectMapper());
        for (String path : new String[]{"/purchase-order/split", "/j3-purchase/purchase-order/audit",
                "/sale/order/draft", "/sale/order/saleOrdersVerify", "/sale/form/addSale",
                "/sale/form/check", "/sale/form/examine"}) {
            assertTrue(match("POST", path).isWaitForCapacity(), path);
        }
        assertFalse(match("POST", "/purchase-note/audit").isWaitForCapacity());
        Disposable held = filter.filter(shipment("/purchase-order/audit", "a"), e -> Mono.never()).subscribe();
        try {
            AtomicInteger writes = new AtomicInteger();
            CompletableFuture<Void> queued = filter.filter(shipment("/j3-purchase/purchase-order/audit", "b"),
                    e -> Mono.fromRunnable(writes::incrementAndGet)).toFuture();
            assertFalse(queued.isDone());
            filter.filter(shipment("/sale/order/saleOrdersVerify", "c"),
                    e -> Mono.fromRunnable(writes::incrementAndGet)).block(Duration.ofSeconds(1));
            assertEquals(1, writes.get());
            held.dispose();
            queued.get(2, TimeUnit.SECONDS);
            assertEquals(2, writes.get());
        } finally {
            held.dispose();
        }
    }

    @Test
    void orderSlotsGoToOldestWaitingRequestAndTimeoutNeverReplays() {
        WriteAdmission queue = new WriteAdmission(2, Duration.ofMillis(300));
        AtomicInteger sequence = new AtomicInteger();
        Mono<Void> rejected = Mono.error(new AssertionError("Unexpected rejection"));
        Disposable first = queue.submit(true, Mono.never(), rejected).subscribe();
        Disposable second = queue.submit(true, Mono.never(), rejected).subscribe();
        try {
            CompletableFuture<Void> older = queue.submit(true, Mono.fromRunnable(() ->
                    assertEquals(0, sequence.getAndIncrement())), rejected).toFuture();
            CompletableFuture<Void> newer = queue.submit(true, Mono.fromRunnable(() ->
                    assertEquals(1, sequence.getAndIncrement())), rejected).toFuture();
            first.dispose();
            older.join();
            newer.join();
            assertEquals(2, sequence.get());
        } finally {
            first.dispose();
            second.dispose();
        }
        WriteAdmission shortQueue = new WriteAdmission(1, Duration.ofMillis(40));
        Disposable held = shortQueue.submit(true, Mono.never(), rejected).subscribe();
        try {
            shortQueue.submit(true, Mono.fromRunnable(sequence::incrementAndGet), Mono.empty())
                    .block(Duration.ofSeconds(2));
        } finally {
            held.dispose();
        }
        shortQueue.submit(true, Mono.empty(), rejected).block();
        assertEquals(2, sequence.get());
    }

    private static MockServerWebExchange shipment(String path, String actor) {
        MockServerWebExchange request = MockServerWebExchange.from(MockServerHttpRequest.post(path));
        request.getAttributes().put(FollowupAccessFilter.ACTOR, actor);
        return request;
    }

    @Test
    void deadlineReturnsAnExplicitFailureInsteadOfInventingStock() throws Exception {
        BusinessTraffic traffic = settings();
        traffic.getLimits().get(LIVE).setTimeoutSeconds(1);
        traffic.configure();
        BusinessTrafficFilter filter = new BusinessTrafficFilter(traffic, new ObjectMapper());
        MockServerWebExchange request = query("/inventory/query/list/select", "a");
        filter.filter(request, e -> Mono.never()).block(Duration.ofSeconds(5));
        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, request.getResponse().getStatusCode());
        assertTrue(request.getResponse().getBodyAsString().block().contains("实时数据"));
    }
}
