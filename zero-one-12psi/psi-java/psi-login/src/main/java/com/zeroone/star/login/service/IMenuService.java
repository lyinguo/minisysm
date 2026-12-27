package com.zeroone.star.login.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.zeroone.star.login.entity.Menu;
import com.zeroone.star.project.vo.login.MenuTreeVO;

import java.util.List;

/**
 * <p>
 * 菜单 服务类
 * </p>
 * @author 阿伟
 */
public interface IMenuService extends IService<Menu> {
    /**
     * 按当前账号已启用的功能和所属目录返回菜单
     * @return 返回菜单列表
     */
    List<MenuTreeVO> listMenuForUser(String userId);
    boolean isAdministrator(String userId);
}
