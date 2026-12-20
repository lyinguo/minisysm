package com.zeroone.star.basic_information.controller;

import com.zeroone.star.basic_information.entity.Customer;
import com.zeroone.star.basic_information.service.ISCustomerService;
import com.zeroone.star.basic_information.service.CustomerOwnershipService;
import com.zeroone.star.basic_information.service.CustomerNumbers;
import com.zeroone.star.project.components.user.UserHolder;
import com.zeroone.star.basic_information.service.impl.MsCustomerMapper;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j6.basic_information.customer_management.CustomerAddDTO;
import com.zeroone.star.project.dto.j6.basic_information.customer_management.CustomerDTO;
import com.zeroone.star.project.j6.basic_information.customer_management.CustomerAPis;
import com.zeroone.star.project.query.j6.basic_information.customer_management.CustomerQuery;
import com.zeroone.star.project.vo.JsonVO;
import io.swagger.annotations.Api;
import io.swagger.annotations.ApiImplicitParam;
import io.swagger.annotations.ApiOperation;
import io.swagger.annotations.ApiParam;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import javax.annotation.Resource;
import java.util.List;
import java.util.Map;

/**
 * 客户， 控制器
 * @author cmanPro
 */
@RestController
@RequestMapping("/basic_information/customer")
@Api(tags = "客户管理")
@Validated
public class CustomerController implements CustomerAPis {
    @Resource
    private com.zeroone.star.basic_information.service.MasterNumberGuard numberGuard;
    @Resource
    private CustomerNumbers customerNumbers;

    @Resource
    ISCustomerService customerService;

    @Resource
    MsCustomerMapper msCustomerMapper;
    @Resource
    private CustomerOwnershipService ownership;
    @Resource
    private UserHolder userHolder;

    @GetMapping("/ownership-options")
    @ApiOperation("查询客户负责部门和跟进人")
    public JsonVO<Map<String, Object>> ownershipOptions() {
        String currentUserId;
        try {
            currentUserId = userHolder.getCurrentUser().getId();
        } catch (Exception invalidIdentity) {
            return JsonVO.create(null, 401, "请先登录");
        }
        if (currentUserId == null || currentUserId.trim().isEmpty()) return JsonVO.create(null, 401, "请先登录");
        return JsonVO.success(ownership.options(currentUserId));
    }

    @GetMapping("/query-all")
    @ApiOperation(value = "查询所有数据")
    public JsonVO<PageDTO<CustomerDTO>> queryAll(@Validated CustomerQuery condition) {
        return JsonVO.success(customerService.listAll(condition, false));
    }

    @GetMapping(value = "/query-all", params = "ownershipPending=true")
    @ApiOperation("筛选归属待核实的客户")
    public JsonVO<PageDTO<CustomerDTO>> queryPending(@Validated CustomerQuery condition) {
        return JsonVO.success(customerService.listAll(condition, true));
    }

    @Override
    @GetMapping("/query-one")
    @ApiOperation("查询客户信息")
    @ApiImplicitParam(name = "id", value = "客户ID", required = true)
    public JsonVO<CustomerDTO> queryCustomerById(String id)
    {
        return JsonVO.success(customerService.getById(id));
    }

    @PostMapping("/add-customer")
    @ApiOperation("添加客户")
    @Override
    @org.springframework.transaction.annotation.Transactional(rollbackFor = Exception.class, isolation = org.springframework.transaction.annotation.Isolation.SERIALIZABLE)
    public JsonVO<String> addCustomer(@Validated @RequestBody CustomerAddDTO customerAddDTO) {
        if (!ownership.matches(customerAddDTO.getFrame(), customerAddDTO.getUser())) {
            return JsonVO.create(null, 400, "所属组织或跟进人已变更，请刷新并选择该组织的用户");
        }
        customerAddDTO.setNumber(customerNumbers.next());
        try {
            Customer customer = msCustomerMapper.addDtoToCustomer(customerAddDTO);
            if (customer.getId() == null || customer.getId().isEmpty()) {
                // 业务单据始终引用内部 ID，客户编号修改不影响关联。
                customer.setId(java.util.UUID.randomUUID().toString().replace("-", ""));
            }
            if (customer.getPy() == null || customer.getPy().isEmpty()) {
                customer.setPy(customer.getNumber() != null ? customer.getNumber() : customer.getName());
            }
            if (customer.getCategory() == null || customer.getCategory().isEmpty()) {
                customer.setCategory("常规类别");
            }
            if (customer.getGrade() == null || customer.getGrade().isEmpty()) {
                customer.setGrade("常规等级");
            }
            if (customer.getMore() == null || customer.getMore().isEmpty()) {
                customer.setMore("{}");
            }
            if (customer.getContacts() == null || customer.getContacts().isEmpty()) {
                customer.setContacts("[]");
            }
            if (customer.getBalance() == null) {
                customer.setBalance(0.0);
            }
            if (customerService.save(customer)) {
                return JsonVO.create(customer.getId(), 10000, "新增成功，客户编号为 " + customer.getNumber());
            }
            throw new IllegalStateException("保存客户失败");
        } catch (Exception e) {
            org.springframework.transaction.interceptor.TransactionAspectSupport.currentTransactionStatus().setRollbackOnly();
            return JsonVO.create(null, 500, "保存客户失败，请重试");
        }
    }

    @PutMapping("/update-customer")
    @ApiOperation("修改客户信息")
    @Override
    @org.springframework.transaction.annotation.Transactional(rollbackFor = Exception.class, isolation = org.springframework.transaction.annotation.Isolation.SERIALIZABLE)
    public JsonVO<String> updateCustomer(@Validated @RequestBody CustomerDTO customerDTO) {
        if (!ownership.matches(customerDTO.getFrame(), customerDTO.getUser())) {
            return JsonVO.create(null, 400, "所属组织或跟进人已变更，请刷新并选择该组织的用户");
        }
        customerNumbers.lock();
        if (customerDTO.getNumber() != null) customerDTO.setNumber(customerDTO.getNumber().trim());
        try {
            numberGuard.assertAvailable("customer", customerDTO.getNumber(), customerDTO.getId());
        } catch (IllegalArgumentException e) {
            return JsonVO.create(null, 400, e.getMessage());
        }
        Customer customer = msCustomerMapper.customerDtoToCustomer(customerDTO);
        // A profile change must never post a receivable or replace extensions.
        customer.setBalance(null);
        customer.setMore(null);
        if(customerService.updateById(customer)){
            return JsonVO.success(customerDTO.getId());
        }
        return JsonVO.fail(null);
    }

    @DeleteMapping("/delete-customer-list")
    @ApiOperation("删除客户")
    @Override
    public JsonVO<List<String>> deleteCustomer( @ApiParam(value = "客户ID列表", required = true, example = "[\"1\", \"2\"]") @RequestBody List<String> ids) {
        if(customerService.removeByIds(ids)){
            return JsonVO.success(ids);
        }
        return JsonVO.fail(null);
    }
}
