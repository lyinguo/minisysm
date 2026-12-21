#include "ReceiptDAO.h"
#include "ReceiptMapper.h"

NumberPage ReceiptDAO::findNumbers(const std::string& type, const std::string& table,
    const std::string& actor, bool archive, const std::string& keyword, uint64_t offset, uint64_t limit)
{
    SqlParams params;
    std::string fields, from, ordering;
    if (archive) {
        fields = "CONCAT(number_type,COALESCE(create_time,''),number) AS receipt,"
                 "COALESCE(create_time,'') AS doc_date,number AS serial_no";
        from = " FROM `number` WHERE number_type=? AND number>0";
        SQLPARAMS_PUSH(params, "s", std::string, type);
        ordering = " ORDER BY create_time DESC,number DESC,id DESC";
    } else {
        fields = "d.number AS receipt,COALESCE(DATE_FORMAT(d.time,'%Y%m%d'),'') AS doc_date,0 AS serial_no";
        // The warehouse service creates its optional count table on first use.
        const bool counting = table == "psi_inventory_count";
        if (counting) {
            SqlParams empty;
            if (!sqlSession->executeQueryNumerical("SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema=DATABASE() AND table_name='psi_inventory_count'", empty)) return {};
        }
        const std::string author = counting ? "d.creator" : "d.`user`";
        // Only administrators can see other staff's document numbers.
        from = " FROM `" + table + "` d JOIN `user` u ON u.id=?"
               " WHERE (u.role='0' OR (" + author + "=u.id AND d.frame=u.frame)) AND d.number<>''";
        SQLPARAMS_PUSH(params, "s", std::string, actor);
        ordering = " ORDER BY d.time DESC,d.number DESC,d.id DESC";
    }
    if (!keyword.empty()) {
        from += archive ? " AND LOCATE(LOWER(?),LOWER(CONCAT(number_type,COALESCE(create_time,''),number)))>0"
                        : " AND LOCATE(LOWER(?),LOWER(d.number))>0";
        SQLPARAMS_PUSH(params, "s", std::string, keyword);
    }
    NumberPage result;
    result.total = sqlSession->executeQueryNumerical("SELECT COUNT(*)" + from, params);
    if (result.total <= 0 || offset >= static_cast<uint64_t>(result.total)) return result;
    const auto sql = "SELECT " + fields + from + ordering + " LIMIT " + std::to_string(limit)
        + " OFFSET " + std::to_string(offset);
    ReceiptMapper mapper;
    result.entries = sqlSession->executeQuery<DocumentNumberRow>(sql, mapper, params);
    return result;
}
