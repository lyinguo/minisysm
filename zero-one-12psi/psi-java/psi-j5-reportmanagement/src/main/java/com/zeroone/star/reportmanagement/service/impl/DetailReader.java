package com.zeroone.star.reportmanagement.service.impl;

import com.zeroone.star.project.components.user.UserDTO;
import com.zeroone.star.project.components.user.UserHolder;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

/** The mapper resolves the current organization from this authenticated account for both reads and exports. */
@Component
class DetailReader {
    private final UserHolder users;

    DetailReader(UserHolder users) {
        this.users = users;
    }

    String accountId() {
        try {
            UserDTO actor = users.getCurrentUser();
            if (actor != null && actor.getId() != null && !actor.getId().isEmpty()) return actor.getId();
        } catch (Exception error) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "请重新登录", error);
        }
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "请重新登录");
    }
}
