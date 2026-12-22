/*
 Copyright Zero One Star. All rights reserved.
 @Author: awei
 @Date: 2025/10/13 21:38:24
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
#include "OrganizationController.h"
#include "../../service/Organization/OrganizationService.h"
#include "domain/vo/BaseJsonVO.h"
#include "id/UuidFacade.h"

OrganizationListJsonVO::Wrapper OrganizationController::executeQueryAll() {
    auto vo = OrganizationListJsonVO::createShared();
    vo->success(OrganizationService().listOrganization());
    return vo;
}

OrganizationDetailJsonVO::Wrapper OrganizationController::executeQueryOne(const String& id) {
    auto vo = OrganizationDetailJsonVO::createShared();
    auto data = OrganizationService().detailOrganization(id);
    if (data) vo->success(data);
    else vo->fail({});
    return vo;
}

OrganizationTreeJsonVO::Wrapper OrganizationController::executeQueryTree() {
    auto vo = OrganizationTreeJsonVO::createShared();
    vo->success(OrganizationService().treeOrganization());
    return vo;
}

namespace {
    template<typename DTO>
    StringJsonVO::Wrapper saveOrganization(const std::string& id, const DTO& dto, bool creating) {
        auto result = StringJsonVO::createShared();
        if (!dto || id.empty()) {
            result->init(nullptr, RS_PARAMS_INVALID);
            return result;
        }
        auto error = OrganizationService().save(id, creating, dto->name, dto->pid, dto->sort, dto->remark);
        if (error.empty()) result->success(id);
        else {
            result->init(nullptr, RS_PARAMS_INVALID);
            result->message = error;
        }
        return result;
    }
}

StringJsonVO::Wrapper OrganizationController::execAdd(const OrganizationAddDTO::Wrapper& dto) {
    return saveOrganization(UuidFacade().genUuid(), dto, true);
}

StringJsonVO::Wrapper OrganizationController::execcha(const String& id, const OrganizationUpdateDTO::Wrapper& dto) {
    return saveOrganization(id.getValue(""), dto, false);
}

BooleanJsonVO::Wrapper OrganizationController::execdel(const String& id) {
    auto result = BooleanJsonVO::createShared();
    auto error = OrganizationService().remove(id);
    if (error.empty()) result->success(true);
    else {
        result->init(false, RS_PARAMS_INVALID);
        result->message = error;
    }
    return result;
}
