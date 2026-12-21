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
#include "ReceiptController.h"
#include "service/Receipt/ReceiptService.h"

ReceiptPageJsonVO::Wrapper ReceiptController::list(
    const ReceiptQuery::Wrapper& query, const PayloadDTO& actor, bool archive)
{
    auto response = ReceiptPageJsonVO::createShared();
    try {
        if (actor.getId().empty()) throw std::invalid_argument("No actor");
        ReceiptService service;
        response->success(service.listAll(query, actor.getId(), archive));
    } catch (const std::invalid_argument&) {
        response->code = 400;
        response->message = "Invalid document number query";
    } catch (const std::exception&) {
        response->code = 500;
        response->message = "Could not read document numbers";
    }
    return response;
}
