package com.zeroone.star.sysconfig.service.impl;

import com.alibaba.cloud.commons.lang.StringUtils;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.zeroone.star.project.components.fastdfs.FastDfsClientComponent;
import com.zeroone.star.project.components.fastdfs.FastDfsFileInfo;
import com.zeroone.star.project.dto.PageDTO;
import com.zeroone.star.project.dto.j1.sysconfig.TemplateAddDTO;
import com.zeroone.star.project.dto.j1.sysconfig.TemplateUpdateDTO;
import com.zeroone.star.project.query.j1.sysconfig.TempImportQuery;
import com.zeroone.star.project.vo.j1.sysconfig.TempImportDownloadVO;
import com.zeroone.star.project.vo.j1.sysconfig.TempImportVO;
import com.zeroone.star.sysconfig.entity.TmplImport;
import com.zeroone.star.sysconfig.enums.TemplateStatus;
import com.zeroone.star.sysconfig.mapper.TmplImportMapper;
import com.zeroone.star.sysconfig.service.ITmplImportService;
import com.zeroone.star.sysconfig.service.BusinessTemplate;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;
import java.util.UUID;

@Slf4j
@Service
@Transactional
public class TmplImportServiceImpl extends ServiceImpl<TmplImportMapper, TmplImport> implements ITmplImportService {

    private static final String LOCAL_PREFIX = "local:";

    @Autowired
    TmplImportMapper tmplImportMapper;
    @Autowired
    FastDfsClientComponent fastDfsClientComponent;
    @Value("${fastdfs.nginx-servers:}")
    private String fileServerUrl;
    @Value("${fastdfs.http-secret-key:}")
    private String httpSecretKey;

    @Override
    public int importTemplate(TemplateAddDTO templateAddDTO) {
        MultipartFile file = templateAddDTO.getFile();
        if (file == null || file.isEmpty()) {
            return 0;
        }
        String templateName = templateAddDTO.getTemplateName();
        if (templateName == null || templateName.trim().isEmpty()) {
            return 0;
        }

        TmplImport tmplImport = new TmplImport();
        tmplImport.setId(UUID.randomUUID().toString().replace("-", ""));
        tmplImport.setName(templateName.trim());
        tmplImport.setRemark(templateAddDTO.getRemark());
        tmplImport.setStatus(templateAddDTO.getStatus() == null ? TemplateStatus.DISABLE.getValue() : checkedStatus(templateAddDTO.getStatus()));
        tmplImport.setCode(BusinessTemplate.bind(UUID.randomUUID().toString(), templateAddDTO.getBusinessType()));
        saveToLocal(file, tmplImport);
        return tmplImportMapper.insert(tmplImport);
    }

    private int checkedStatus(int status) {
        if (status != 0 && status != 1) throw new IllegalArgumentException("请选择启用或停用");
        return status;
    }

    // 新文件使用独立路径，事务提交后才清理原文件。保存失败时保留原绑定和文件。
    private void saveToLocal(MultipartFile file, TmplImport template) {
        String ext = getExt(file.getOriginalFilename());
        if (!"xlsx".equalsIgnoreCase(ext) && !"xls".equalsIgnoreCase(ext)) {
            throw new IllegalArgumentException("请选择 .xls 或 .xlsx 文件");
        }
        if (file.getSize() > 5 * 1024 * 1024) throw new IllegalArgumentException("模板不能超过 5 MiB");
        try {
            byte[] bytes = file.getBytes();
            BusinessTemplate business = BusinessTemplate.fromCode(template.getCode());
            if (business != null) business.validate(bytes);
            Path dir = Paths.get(System.getProperty("user.home"), ".psi-uploads", "tmpl-import");
            Files.createDirectories(dir);
            Path target = Files.createTempFile(dir, template.getId() + "-", "." + ext);
            String next = LOCAL_PREFIX + target;
            String previous = template.getSavePath();
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCompletion(int status) {
                    if (status == STATUS_COMMITTED) deleteStoredFile(previous);
                    if (status == STATUS_ROLLED_BACK) deleteStoredFile(next);
                }
            });
            Files.write(target, bytes);
            template.setSavePath(next);
            template.setSaveType("local");
        } catch (IOException e) {
            throw new IllegalStateException("模板文件保存失败", e);
        }
    }

    @Override
    public int deleteTemplate(String id) {
        TmplImport template = tmplImportMapper.selectById(id);
        if (template == null || tmplImportMapper.deleteById(id) == 0) return 0;
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                deleteStoredFile(template.getSavePath());
            }
        });
        return 1;
    }

    @Override
    public int updateTemplate(TemplateUpdateDTO dto) {
        TmplImport template = tmplImportMapper.selectOne(new QueryWrapper<TmplImport>()
                .eq("id", dto.getId()).last("FOR UPDATE"));
        if (template == null) return 0;
        if (dto.getTemplateName() != null) {
            if (dto.getTemplateName().trim().isEmpty()) throw new IllegalArgumentException("请填写模板名称");
            template.setName(dto.getTemplateName().trim());
        }
        if (dto.getRemark() != null) template.setRemark(dto.getRemark().trim());
        if (dto.getStatus() != null) template.setStatus(checkedStatus(dto.getStatus()));
        String oldCode = template.getCode();
        template.setCode(BusinessTemplate.bind(oldCode, dto.getBusinessType()));
        BusinessTemplate business = BusinessTemplate.fromCode(template.getCode());
        MultipartFile file = dto.getFile();
        if (file != null && !file.isEmpty()) {
            saveToLocal(file, template);
        } else if (business != null && (!oldCode.equals(template.getCode()) || Integer.valueOf(1).equals(dto.getStatus()))) {
            byte[] bytes;
            try {
                bytes = readTemplateBytes(template.getId());
            } catch (Exception e) {
                throw new IllegalArgumentException("原文件不可用，请更换模板文件");
            }
            business.validate(bytes);
        }
        if (tmplImportMapper.updateById(template) != 1) throw new IllegalStateException("模板保存失败");
        return 1;
    }

    private void deleteStoredFile(String savePath) {
        if (savePath == null) {
            return;
        }
        if (savePath.startsWith(LOCAL_PREFIX)) {
            try {
                Files.deleteIfExists(Paths.get(savePath.substring(LOCAL_PREFIX.length())));
            } catch (IOException e) {
                log.warn("Delete local template file failed: {}", savePath);
            }
            return;
        }
        try {
            String[] parts = savePath.split(",", 2);
            if (parts.length == 2) {
                FastDfsFileInfo info = FastDfsFileInfo.builder().group(parts[0]).storageId(parts[1]).build();
                fastDfsClientComponent.deleteFile(info);
            }
        } catch (Exception e) {
            log.warn("Delete FastDFS file failed: {}", savePath);
        }
    }

    private String getExt(String name) {
        if (name == null) {
            return "";
        }
        int index = name.lastIndexOf(".");
        if (index == -1) {
            return "";
        }
        return name.substring(index + 1);
    }

    @Override
    public PageDTO<TempImportVO> queryTemplateList(TempImportQuery query) {
        Page<TmplImport> mpPage = new Page<>(query.getPageIndex(), query.getPageSize());

        QueryWrapper<TmplImport> wrapper = new QueryWrapper<>();
        wrapper.like(StringUtils.isNotBlank(query.getTemplateName()), "name", query.getTemplateName());
        wrapper.eq(StringUtils.isNotBlank(query.getTemplateCode()), "code", query.getTemplateCode());
        wrapper.eq(StringUtils.isNotBlank(query.getSaveType()), "save_type", query.getSaveType());
        wrapper.eq(query.getStatus() != null, "status", query.getStatus());
        String type = query.getBusinessType();
        if ("linked".equals(type)) {
            wrapper.and(group -> {
                for (BusinessTemplate item : BusinessTemplate.values()) group.or().likeRight("code", item.prefix());
            });
        } else if (StringUtils.isNotBlank(type)) {
            wrapper.likeRight("code", BusinessTemplate.find(type).prefix());
        }
        wrapper.orderByDesc("id");
        Page<TmplImport> pageResult = tmplImportMapper.selectPage(mpPage, wrapper);

        return PageDTO.create(pageResult, this::entityToVO);
    }

    private TempImportVO entityToVO(TmplImport entity) {
        TempImportVO vo = new TempImportVO();
        vo.setId(entity.getId());
        vo.setTemplateName(entity.getName());
        vo.setTemplateCode(entity.getCode());
        vo.setSaveType(entity.getSaveType());
        vo.setRemark(entity.getRemark());
        vo.setStatus(entity.getStatus());
        return vo;
    }

    @Override
    public TempImportDownloadVO getDownloadInfoById(String id) {
        TempImportDownloadVO vo = tmplImportMapper.selectDownloadInfoById(id);
        if (vo == null) {
            throw new RuntimeException("未找到模板，ID: " + id);
        }

        String savedPath = vo.getDownloadUrl();
        if (savedPath == null || savedPath.isEmpty()) {
            throw new RuntimeException("无效的文件存储路径");
        }

        if (savedPath.startsWith(LOCAL_PREFIX) || savedPath.contains(",")) {
            // 统一走本服务代理下载，避免 FastDFS 外网地址不可访问
            vo.setDownloadUrl("/import-template/file/" + id);
            return vo;
        }

        throw new RuntimeException("无效的文件存储路径: " + savedPath);
    }

    public Path resolveLocalFile(String id) {
        TmplImport tmplImport = tmplImportMapper.selectById(id);
        if (tmplImport == null || tmplImport.getSavePath() == null) {
            return null;
        }
        if (!tmplImport.getSavePath().startsWith(LOCAL_PREFIX)) {
            return null;
        }
        return Paths.get(tmplImport.getSavePath().substring(LOCAL_PREFIX.length()));
    }

    /**
     * 读取模板文件字节（支持本地与 FastDFS）
     */
    public byte[] readTemplateBytes(String id) throws Exception {
        TmplImport tmplImport = tmplImportMapper.selectById(id);
        if (tmplImport == null || tmplImport.getSavePath() == null) {
            return null;
        }
        String savePath = tmplImport.getSavePath();
        if (savePath.startsWith(LOCAL_PREFIX)) {
            Path path = Paths.get(savePath.substring(LOCAL_PREFIX.length()));
            if (!Files.exists(path)) {
                return null;
            }
            return Files.readAllBytes(path);
        }
        if (savePath.contains(",")) {
            String[] parts = savePath.split(",", 2);
            FastDfsFileInfo info = FastDfsFileInfo.builder()
                    .group(parts[0])
                    .storageId(parts[1])
                    .build();
            try {
                return fastDfsClientComponent.downloadFile(info);
            } catch (Exception e) {
                log.error("FastDFS download failed for {}: {}", id, e.getMessage());
                throw new RuntimeException("历史模板文件存储在 FastDFS，当前无法访问。请重新编辑并上传该模板后再下载。");
            }
        }
        return null;
    }

    public String resolveDownloadFileName(String id) {
        TmplImport tmplImport = tmplImportMapper.selectById(id);
        if (tmplImport == null) {
            return id;
        }
        String savePath = tmplImport.getSavePath();
        if (savePath != null && savePath.startsWith(LOCAL_PREFIX)) {
            String ext = getExt(savePath);
            String name = tmplImport.getName();
            return ext.isEmpty() || name.toLowerCase(java.util.Locale.ROOT).endsWith("." + ext.toLowerCase(java.util.Locale.ROOT))
                    ? name : name + "." + ext;
        }
        String name = tmplImport.getName() == null ? "template" : tmplImport.getName();
        String ext = tmplImport.getSaveType();
        if (ext != null && !ext.isEmpty() && !ext.equals("local") && !ext.contains("/")) {
            return name + "." + ext;
        }
        if (savePath != null && savePath.contains(".")) {
            return name + savePath.substring(savePath.lastIndexOf('.'));
        }
        return name;
    }
}
