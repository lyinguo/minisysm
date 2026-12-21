package com.zeroone.star.basic_information.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerNumbers extends MasterNumbers {
    public CustomerNumbers(JdbcTemplate db) {
        super(db, "customer");
    }
}
