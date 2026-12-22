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
#include "OrganizationDAO.h"
#include "OrganizationMapper.h"
#include <algorithm>
#include <unordered_map>
#include <unordered_set>

namespace {
    const std::string columns = "SELECT id,pid,name,sort,data FROM frame";
    const std::string failed = u8"组织未保存，请刷新后重试";

    bool topLevel(const std::string& pid) {
        return pid.empty() || pid == "0";
    }

    // A name may also arrive from a legacy spreadsheet. Do not accept a
    // collision with another organization's ID, even if its name differs.
    bool nameAvailable(SqlSession& db, const std::string& id, const std::string& name) {
        std::string key;
        for (char ch : name) if (ch != ' ') key += ch;
        return db.executeQueryNumerical(
            "SELECT NOT EXISTS (SELECT 1 FROM frame WHERE id <> ? AND "
            u8"(CONVERT(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(name,' ',''),'　',''),CHAR(9),''),CHAR(10),''),CHAR(13),'') USING utf8) COLLATE utf8_general_ci=? "
            "OR id=? OR name=?))", "%s%s%s%s", id, key, name, id) == 1;
    }

    bool unused(SqlSession& db, const std::string& id) {
        // A missing table or a failed query must not give permission to delete.
        static const char* tables[] = {
            "user", "people", "customer", "supplier", "warehouse", "account",
            "psi_goods_supplier", "psi_inventory_count", "bor", "buy", "bre", "sor",
            "sell", "sre", "entry", "extry", "swap", "allot", "bill", "ice", "imy", "oce", "omy"
        };
        std::string query = "SELECT NOT EXISTS (SELECT 1 FROM role WHERE JSON_SEARCH("
            "IF(JSON_VALID(auth),auth,'[]'),'one',?) IS NOT NULL)";
        SqlParams params;
        SQLPARAMS_PUSH(params, "s", std::string, id);
        for (const auto table : tables) {
            query += " AND NOT EXISTS (SELECT 1 FROM `" + std::string(table) + "` WHERE frame=?)";
            SQLPARAMS_PUSH(params, "s", std::string, id);
        }
        return db.executeQueryNumerical(query, params) == 1;
    }
}

std::list<PtrOrganizationDO> OrganizationDAO::selectAll() {
    return sqlSession->executeQuery<PtrOrganizationDO>(columns + " ORDER BY sort,id", OrgMapper());
}

PtrOrganizationDO OrganizationDAO::selectById(const std::string& id) {
    return sqlSession->executeQueryOne<PtrOrganizationDO>(columns + " WHERE id=?", OrgMapper(), "%s", id);
}

std::string OrganizationDAO::save(const OrganizationDO& row, bool creating) {
    return change(row, creating, false);
}

std::string OrganizationDAO::remove(const std::string& id) {
    OrganizationDO row;
    row.setId(id);
    return change(row, false, true);
}

std::string OrganizationDAO::change(const OrganizationDO& row, bool creating, bool deleting) {
    const auto id = row.getId();
    auto& db = *getSqlSession();
    db.beginTransaction();
    try {
        // Serialize organization edits, including concurrent moves and renames.
        // Lock in primary-key order before inspecting names and ancestry.
        const auto rows = db.executeQuery<PtrOrganizationDO>(columns + " ORDER BY id FOR UPDATE", OrgMapper());
        auto reject = [&](const std::string& reason) {
            db.rollbackTransaction();
            return reason;
        };
        if (rows.empty() && db.executeQueryNumerical("SELECT NOT EXISTS(SELECT 1 FROM frame)") != 1)
            return reject(failed);
        std::unordered_map<std::string, PtrOrganizationDO> byId;
        for (const auto& item : rows) byId.emplace(item->getId(), item);
        const auto found = byId.find(id);
        if (creating != (found == byId.end())) return reject(u8"组织已变化，请刷新后重试");
        if (deleting) {
            if (id == "0" || id == "root_organization_id" || topLevel(found->second->getPid()))
                return reject(u8"顶级组织或系统保留组织不能删除");
            for (const auto& item : rows)
                if (item->getPid() == id) return reject(u8"请先调整下级组织的归属");
            if (!unused(db, id)) return reject(u8"组织仍被账号、档案、权限或单据引用，不能删除");
            if (db.executeUpdate("DELETE FROM frame WHERE id=?", "%s", id) != 1) return reject(failed);
        } else {
            const auto pid = row.getPid();
            const auto name = row.getName();
            if (!nameAvailable(db, id, name)) return reject(u8"组织名称已存在或与其他组织标识重复，请换一个名称");
            const bool existingRoot = !creating && topLevel(found->second->getPid());
            if (topLevel(pid)) {
                if (!existingRoot && !rows.empty()) return reject(u8"请选择已有的上级组织，不能重复创建顶级组织");
            } else {
                if (existingRoot && rows.size() && std::none_of(rows.begin(), rows.end(),
                    [&](const PtrOrganizationDO& item) { return item->getId() != id && topLevel(item->getPid()); }))
                    return reject(u8"唯一的顶级组织不能移到下级");
                std::unordered_set<std::string> seen{id};
                auto current = pid;
                while (!topLevel(current)) {
                    if (!seen.insert(current).second) return reject(u8"不能将组织移到自己或下级组织中");
                    const auto parent = byId.find(current);
                    if (parent == byId.end()) return reject(u8"上级组织不存在，请重新选择");
                    current = parent->second->getPid();
                }
            }
            const auto sort = row.getSort();
            const auto remark = row.getData();
            const auto parentId = existingRoot && topLevel(pid) ? found->second->getPid() : pid;
            if (!creating && found->second->getName() == name && found->second->getPid() == parentId &&
                found->second->getSort() == sort && found->second->getData() == remark) {
                db.commitTransaction();
                return {};
            }
            const auto affected = db.executeUpdate(creating
                ? "INSERT INTO frame(name,pid,sort,data,id) VALUES(?,NULLIF(?,''),?,?,?)"
                : "UPDATE frame SET name=?,pid=NULLIF(?,''),sort=?,data=? WHERE id=?",
                "%s%s%i%s%s", name, parentId, sort, remark, id);
            if (affected != 1) return reject(failed);
        }
        db.commitTransaction();
        return {};
    } catch (...) {
        db.rollbackTransaction();
        return failed;
    }
}
