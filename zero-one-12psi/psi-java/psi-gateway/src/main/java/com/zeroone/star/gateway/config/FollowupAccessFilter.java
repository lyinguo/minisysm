package com.zeroone.star.gateway.config;

import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.cloud.gateway.filter.GlobalFilter;
import org.springframework.core.Ordered;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.security.converter.RsaKeyConverters;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import java.io.IOException;
import java.io.InputStream;
import java.util.List;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

/** Follow-up users may work on their queue but cannot open business or administration APIs. */
@Component
public class FollowupAccessFilter implements GlobalFilter, Ordered {
    static final String ACTOR = FollowupAccessFilter.class.getName() + ".actor";
    private final JwtDecoder decoder;

    public FollowupAccessFilter(@Value("classpath:public.pem") Resource key) throws IOException {
        try (InputStream stream = key.getInputStream()) {
            decoder = NimbusJwtDecoder.withPublicKey(RsaKeyConverters.x509().convert(stream)).build();
        }
    }

    @Override
    public int getOrder() { return -100; }

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        String path = exchange.getRequest().getURI().getRawPath();
        HttpMethod method = exchange.getRequest().getMethod();
        if ((method == HttpMethod.GET && ("/login/current-user".equals(path) || "/login/logout".equals(path)
                || "/basic_information/tasks".equals(path)))
                || (method == HttpMethod.POST && ("/basic_information/tasks/follow".equals(path)
                || "/login/refresh-token".equals(path) || "/login/auth-login".equals(path)))) {
            return chain.filter(exchange);
        }
        // The project gateway authenticates a token without always setting a reactive Principal.
        String header = exchange.getRequest().getHeaders().getFirst("Authorization");
        if (header == null || !header.regionMatches(true, 0, "Bearer ", 0, 7)) return chain.filter(exchange);
        List<String> authorities;
        try {
            Jwt jwt = decoder.decode(header.substring(7).trim());
            authorities = jwt.getClaimAsStringList("authorities");
            Object id = jwt.getClaims().get("id");
            if (id != null) exchange.getAttributes().put(ACTOR, id.toString());
        } catch (RuntimeException invalid) {
            exchange.getResponse().setStatusCode(HttpStatus.UNAUTHORIZED);
            return exchange.getResponse().setComplete();
        }
        if (authorities == null || !authorities.contains("ROLE_PSI_FOLLOWUP")) return chain.filter(exchange);
        exchange.getResponse().setStatusCode(HttpStatus.FORBIDDEN);
        return exchange.getResponse().setComplete();
    }
}
