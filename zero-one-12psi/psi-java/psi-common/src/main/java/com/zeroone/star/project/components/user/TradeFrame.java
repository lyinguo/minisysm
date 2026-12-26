package com.zeroone.star.project.components.user;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;
import org.springframework.web.server.ResponseStatusException;

/** Only the live database administrator can select a different issuing organization.
 * The choice applies to this HTTP request. No user profile or token is modified. */
public final class TradeFrame {
    private TradeFrame() {}

    public static void apply(UserDTO actor, JdbcTemplate db, boolean admin) {
        Object attrs = RequestContextHolder.getRequestAttributes();
        if (!(attrs instanceof ServletRequestAttributes)) return;
        String selected = ((ServletRequestAttributes) attrs).getRequest().getHeader("X-PSI-Frame");
        if (selected == null) return;
        if (!admin) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "只有系统管理员能切换制单组织");
        try {
            selected = java.net.URLDecoder.decode(selected, "UTF-8");
        } catch (Exception badEncoding) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "制单组织格式无效");
        }
        if (selected.isEmpty() || selected.length() > 64 || "0".equals(selected)
                || db.queryForObject("SELECT COUNT(*) FROM frame WHERE id=?", Integer.class, selected) != 1)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "制单组织不存在，请重新选择");
        actor.setFrameId(selected);
    }
}
