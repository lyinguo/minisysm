/*
 Copyright Zero One Star. All rights reserved.
 @Author: awei
 @Date: 2025/10/18 19:25:14
 Licensed under the Apache License, Version 2.0 (the "License");
 you may not use this file except in compliance with the License.
 You may obtain a copy of the License at
      https://www.apache.org/licenses/LICENSE-2.0
 Unless required by applicable law or agreed to in writing, software
 distributed under the License is distributed on an "AS IS" BASIS,
 WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 See the License for the specific language governing permissions and
 limitations under the License.
*/

#include "stdafx.h"
#include "OrganizationService.h"
#include "TreeOrganizationMapper.h"
#include <unordered_map>

namespace {
    // Keep historical orphans visible, without changing their stored parent.
    template<class Node, class Mapper>
    oatpp::List<typename Node::Wrapper> buildTree(const Mapper& mapper) {
        auto roots = oatpp::List<typename Node::Wrapper>::createShared();
        const auto rows = OrganizationDAO().selectAll();
        std::unordered_map<std::string, std::shared_ptr<TreeNode>> nodes;
        std::unordered_map<std::string, std::string> attached;
        for (const auto& row : rows) nodes.emplace(row->getId(), mapper.objectMapper(row));
        for (const auto& row : rows) {
            const auto id = row->getId();
            const auto pid = row->getPid();
            auto parent = nodes.find(pid);
            auto current = pid;
            while (attached.count(current)) current = attached.at(current);
            if (pid.empty() || pid == "0" || parent == nodes.end() || current == id) {
                roots->push_back(typename Node::Wrapper(std::dynamic_pointer_cast<Node>(nodes.at(id)),
                    Node::Wrapper::Class::getType()));
            } else {
                parent->second->addChild(nodes.at(id));
                attached.emplace(id, pid);
            }
        }
        return roots;
    }

    std::string trim(std::string value) {
        const std::string wideSpace = u8"　";
        for (auto pos = value.find(wideSpace); pos != std::string::npos; pos = value.find(wideSpace, pos + 1))
            value.replace(pos, wideSpace.size(), " ");
        const auto start = value.find_first_not_of(" \r\n\t");
        if (start == std::string::npos) return {};
        return value.substr(start, value.find_last_not_of(" \r\n\t") - start + 1);
    }

    bool fits(const std::string& value, size_t limit) {
        size_t size = 0;
        for (const unsigned char ch : value) {
            if (ch == 0 || ch >= 0xf0) return false; // frame uses utf8mb3
            if ((ch & 0xc0) != 0x80 && ++size > limit) return false;
        }
        return true;
    }
}

oatpp::List<OrganizationListDTO::Wrapper> OrganizationService::listOrganization() {
    return buildTree<OrganizationListDTO>(TreeOrganizationMapper());
}

oatpp::List<OrganizationTreeDTO::Wrapper> OrganizationService::treeOrganization() {
    return buildTree<OrganizationTreeDTO>(TreeOrganizationMapper1());
}

OrganizationDetailDTO::Wrapper OrganizationService::detailOrganization(const oatpp::String& id) {
    auto data = OrganizationDAO().selectById(id.getValue(""));
    if (!data) return nullptr;
    auto dto = OrganizationDetailDTO::createShared();
    ZO_STAR_DOMAIN_DO_TO_DTO_1(dto, data, id, Id, pid, Pid, name, Name, sort, Sort, remark, Data);
    dto->children = treeOrganization();
    return dto;
}

std::string OrganizationService::save(const std::string& id, bool creating, const oatpp::String& rawName,
    const oatpp::String& pid, const oatpp::Int64& sort, const oatpp::String& remark) {
    const auto name = trim(rawName.getValue(""));
    const auto parent = trim(pid.getValue(""));
    const auto note = remark.getValue("");
    if (id.empty() || !fits(id, 32) || !fits(parent, 32)) return u8"组织标识无效";
    if (name.empty() || !fits(name, 32) || name.find_first_of("\t\r\n") != std::string::npos)
        return u8"请填写 1 至 32 个字符的组织名称，不支持换行或表情";
    if (!fits(note, 256)) return u8"备注最多 256 个字符，不支持表情";
    const auto order = sort.getValue(0);
    if (order < 0 || order > 9999) return u8"排序请输入 0 至 9999 的整数";
    OrganizationDO row;
    row.setId(id);
    row.setName(name);
    row.setPid(parent);
    row.setSort(static_cast<int>(order));
    row.setData(note);
    return OrganizationDAO().save(row, creating);
}

std::string OrganizationService::remove(const oatpp::String& id) {
    if (!id || id->empty()) return u8"缺少组织标识";
    return OrganizationDAO().remove(id.getValue(""));
}
