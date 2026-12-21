#pragma once
#include "domain/dto/Receipt/ReceiptDTO.h"
#include "domain/query/Receipt/ReceiptQuery.h"
class ReceiptService
{
public:
    ReceiptPageDTO::Wrapper listAll(const ReceiptQuery::Wrapper& query, const std::string& actor, bool archive);
};
