#include "stdafx.h"
#include "ReceiptService.h"
#include "dao/Receipt/ReceiptDAO.h"
#include <map>

ReceiptPageDTO::Wrapper ReceiptService::listAll(
    const ReceiptQuery::Wrapper& query, const std::string& actor, bool archive)
{
    // Table identifiers must come exclusively from this allowlist.
    static const std::map<std::string, std::string> tables = {
        {"CGDD","bor"}, {"CGD","buy"}, {"CGTHD","bre"},
        {"XSDD","sor"}, {"XSD","sell"}, {"XSTHD","sre"},
        {"DBD","swap"}, {"QTRKD","entry"}, {"QTCKD","extry"}, {"KCPD","psi_inventory_count"},
        {"SKD","imy"}, {"FKD","omy"}, {"HXD","bill"}, {"ZZD","allot"}, {"QTSRD","ice"}, {"QTZCD","oce"}
    };
    const auto type = query->NumberType.getValue("");
    const auto table = tables.find(type);
    const auto page = query->pageIndex.getValue(1);
    const auto size = query->pageSize.getValue(10);
    const auto keyword = query->keyword.getValue("");
    if (table == tables.end() || page < 1 || page > 1000000000 || size < 1 || size > 100 || keyword.size() > 192)
        throw std::invalid_argument("Invalid numbering filter");

    ReceiptDAO dao;
    auto result = ReceiptPageDTO::createShared();
    result->pageIndex = page;
    result->pageSize = size;
    const auto rows = dao.findNumbers(type, table->second, actor, archive, keyword, (page-1)*size, size);
    result->total = rows.total;
    result->calcPages();
    for (const auto& row : rows.entries) {
        auto dto = ReceiptgetDTO::createShared();
        dto->numberType = type;
        dto->receipt = row.receipt;
        dto->create_time = row.date;
        if (archive) dto->number = row.serial;
        result->addData(dto);
    }
    return result;
}
