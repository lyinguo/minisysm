package com.zeroone.star.storemanagement.controller;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class SerialQueryControllerTest {
    @Test
    void normalizesTinyIntWithoutTreatingEveryNonzeroValueAsSold() {
        assertEquals(Integer.valueOf(0), SerialQueryController.normalizeState(false));
        assertEquals(Integer.valueOf(1), SerialQueryController.normalizeState(true));
        assertEquals(Integer.valueOf(2), SerialQueryController.normalizeState(2L));
        assertEquals(Integer.valueOf(3), SerialQueryController.normalizeState(" 3 "));
    }

    @Test
    void unknownStateCannotBeReportedAsUnsold() {
        assertNull(SerialQueryController.normalizeState(null));
        assertNull(SerialQueryController.normalizeState("invalid"));
    }
}
