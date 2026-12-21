package com.zeroone.star.basic_information.controller;

import com.zeroone.star.basic_information.service.WorkTaskService;
import com.zeroone.star.project.vo.JsonVO;
import org.springframework.web.bind.annotation.*;
import java.util.Map;

@RestController
@RequestMapping("/basic_information/tasks")
public class WorkTaskController {
    private final WorkTaskService service;
    public WorkTaskController(WorkTaskService service) { this.service = service; }

    @GetMapping
    public JsonVO<Map<String,Object>> list(@RequestParam(defaultValue="") String owner,
            @RequestParam(defaultValue="") String kind, @RequestParam(defaultValue="all") String state,
            @RequestParam(defaultValue="") String keyword, @RequestParam(defaultValue="1") int page,
            @RequestParam(defaultValue="20") int size) {
        return JsonVO.success(service.list(owner,kind,state,keyword,page,size));
    }

    @PostMapping("/follow")
    public JsonVO<Boolean> follow(@RequestBody Map<String,String> body) {
        service.change(body,false);
        return JsonVO.success(true);
    }

    @PostMapping("/assign")
    public JsonVO<Boolean> assign(@RequestBody Map<String,String> body) {
        service.change(body,true);
        return JsonVO.success(true);
    }

    @ExceptionHandler(SecurityException.class)
    public JsonVO<Object> forbidden() {
        return JsonVO.create(null,403,"只能查看和跟进本人的任务，转交需要超级管理员权限");
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public JsonVO<Object> invalid(IllegalArgumentException problem) {
        return JsonVO.create(null,400,problem.getMessage());
    }
}
