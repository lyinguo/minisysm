#pragma once
#include "domain/do/Receipt/ReceiptDO.h"
#include "Mapper.h"

class ReceiptMapper : public Mapper<DocumentNumberRow>
{
public:
    DocumentNumberRow mapper(ResultSet* result) const override
    {
        DocumentNumberRow row;
        row.receipt = result->getString("receipt");
        row.date = result->getString("doc_date");
        row.serial = result->getInt("serial_no");
        return row;
    }
};
