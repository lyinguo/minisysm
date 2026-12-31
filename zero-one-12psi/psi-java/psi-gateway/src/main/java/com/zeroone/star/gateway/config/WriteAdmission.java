package com.zeroone.star.gateway.config;

import reactor.core.publisher.Mono;
import reactor.core.publisher.MonoProcessor;

import java.time.Duration;
import java.util.ArrayDeque;
import java.util.Deque;

/** One FIFO per module and operation. Only requests awaiting dispatch have a deadline. */
final class WriteAdmission {
    private final int capacity;
    private final Duration maxWait;
    private final Deque<MonoProcessor<Boolean>> pending = new ArrayDeque<>();
    private int active;

    WriteAdmission(int capacity, Duration maxWait) {
        this.capacity = capacity;
        this.maxWait = maxWait;
    }

    Mono<Void> submit(boolean mayWait, Mono<Void> forward, Mono<Void> reject) {
        return Mono.defer(() -> {
            MonoProcessor<Boolean> ticket;
            synchronized (this) {
                if (active < capacity) {
                    active++;
                    ticket = null;
                } else {
                    if (!mayWait || pending.size() >= capacity) return reject;
                    ticket = MonoProcessor.create();
                    pending.addLast(ticket);
                }
            }
            Mono<Void> result = ticket == null ? forward : ticket.timeout(maxWait, Mono.just(false))
                    .flatMap(admitted -> admitted ? forward : reject);
            return result.doFinally(signal -> release(ticket));
        });
    }

    private void release(MonoProcessor<Boolean> ticket) {
        MonoProcessor<Boolean> next;
        synchronized (this) {
            // A cancelled or expired waiter only owns a slot if it was already dequeued.
            if (ticket != null && pending.remove(ticket)) return;
            next = pending.pollFirst();
            if (next == null) active--;
        }
        // Never invoke downstream application code under the queue lock.
        if (next != null) next.onNext(true);
    }
}
