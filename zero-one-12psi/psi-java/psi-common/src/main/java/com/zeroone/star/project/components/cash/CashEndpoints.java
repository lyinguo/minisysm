package com.zeroone.star.project.components.cash;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.*;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Supplier;

/** The same preview and guarded transition contract under each existing document URL. */
public abstract class CashEndpoints {
    @Autowired protected CashLedger cash;
    protected abstract CashLedger.Kind kind();

    private Map<String,Object> response(Supplier<?> operation) {
        Map<String,Object> result=new LinkedHashMap<>();
        try {
            result.put("data",operation.get());
            result.put("code",10000);
        } catch (IllegalArgumentException rejected) {
            result.put("code",400);
            result.put("message",rejected.getMessage());
        }
        return result;
    }

    @GetMapping("/cash-options")
    public Map<String,Object> options() {
        return response(()->cash.options(kind()));
    }

    @GetMapping("/cash-state")
    public Map<String,Object> state(@RequestParam("id") String id) {
        return response(()->cash.status(kind(),id));
    }

    @PostMapping("/cash-discard")
    public Map<String,Object> discard(@RequestParam("id") String id,
                                      @RequestParam("revision") String revision) {
        return response(()->cash.delete(kind(),Collections.singletonList(id),revision));
    }

    @PostMapping("/cash-review")
    public Map<String,Object> reviewCash(@RequestParam("id") String id,
                                         @RequestParam("approve") boolean approve,
                                         @RequestParam("revision") String revision) {
        return response(()->cash.review(kind(),Collections.singletonList(id),approve,revision));
    }
}
