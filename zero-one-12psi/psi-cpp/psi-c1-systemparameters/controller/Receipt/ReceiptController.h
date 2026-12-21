#pragma once
#include "ApiHelper.h"
#include "domain/vo/BaseJsonVO.h"
#include "domain/vo/Receipt/ReceiptVO.h"
#include "domain/query/Receipt/ReceiptQuery.h"
#include OATPP_CODEGEN_BEGIN(ApiController)
#define API_TAG ZH_WORDS_GETTER("receipt.tag")

class ReceiptController : public oatpp::web::server::api::ApiController
{
    API_ACCESS_DECLARE(ReceiptController);
public:
    API_DEF_ENDPOINT_INFO_QUERY_AUTH("Saved document numbers", documents, ReceiptQuery, ReceiptPageJsonVO::Wrapper, API_TAG);
    API_HANDLER_ENDPOINT_QUERY_AUTH(API_M_GET, "/number-type/documents", documents, ReceiptQuery,
        list(query, authObject->getPayload(), false));

    // The old standalone number table is an archive, not a source of new identifiers.
    API_DEF_ENDPOINT_INFO_QUERY_AUTH(ZH_WORDS_GETTER("receipt.query-all.summary"), queryAllDocument, ReceiptQuery, ReceiptPageJsonVO::Wrapper, API_TAG);
    API_HANDLER_ENDPOINT_QUERY_AUTH(API_M_GET, "/number-type/query-all", queryAllDocument, ReceiptQuery,
        list(query, authObject->getPayload(), true));

private:
    ReceiptPageJsonVO::Wrapper list(const ReceiptQuery::Wrapper& query, const PayloadDTO& actor, bool archive);
};
#undef API_TAG
#include OATPP_CODEGEN_END(ApiController)
