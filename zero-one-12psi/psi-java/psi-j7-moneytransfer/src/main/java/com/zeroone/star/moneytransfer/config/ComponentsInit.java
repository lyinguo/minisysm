package com.zeroone.star.moneytransfer.config;

import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@org.springframework.context.annotation.Import(com.zeroone.star.project.components.cash.CashLedger.class)
@ComponentScan({
        "com.zeroone.star.project.components.jwt",
        "com.zeroone.star.project.components.user",
        "com.zeroone.star.project.components.easyexcel",
        "com.zeroone.star.project.utils"
})
public class ComponentsInit {
}
