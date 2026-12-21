#pragma once
#include "../../../lib-mysql/include/BaseDAO.h"
#include "domain/do/Receipt/ReceiptDO.h"

struct NumberPage {
    int64_t total = 0;
    std::list<DocumentNumberRow> entries;
};
class ReceiptDAO : public BaseDAO
{
public:
    NumberPage findNumbers(const std::string& type, const std::string& table,
        const std::string& actor, bool archive, const std::string& keyword, uint64_t offset, uint64_t limit);
};
