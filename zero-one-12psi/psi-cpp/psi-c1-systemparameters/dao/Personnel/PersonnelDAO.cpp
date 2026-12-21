#include "stdafx.h"
#include "PersonnelDAO.h"
#include "domain/query/Personnel/PersonnelQuery.h"
#include "PersonnelMapper.h"
#include "id/UuidFacade.h"

std::string PersonnelDAO::queryConditionBuilder(const PersonnelQuery::Wrapper& query, SqlParams& params)
{
    stringstream sqlCondition;
    sqlCondition << " WHERE 1=1";
    if (query->name) {

        sqlCondition << " AND `name`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->name.getValue(""));
    }
    if (query->py) {

        sqlCondition << " AND `py`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->py.getValue(""));
    }
    if (query->number) {

        sqlCondition << " AND `number`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->number.getValue(""));
    }
    if (query->frame) {

        sqlCondition << " AND `frame`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->frame.getValue(""));
    }
    if (query->sex) {

        sqlCondition << " AND sex=?";
        SQLPARAMS_PUSH(params, "i", std::string, query->sex.getValue(0));
    }
    if (query->tel) {

        sqlCondition << " AND `tel`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->tel.getValue(""));
    }
    if (query->add) {

        sqlCondition << " AND `add`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->add.getValue(""));
    }
    if (query->card) {

        sqlCondition << " AND `card`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->card.getValue(""));
    }
    if (query->data) {

        sqlCondition << " AND `data`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->data.getValue(""));
    }
    /*if (query->more) {

        sqlCondition << " AND `more`=?";
        SQLPARAMS_PUSH(params, "s", std::string, query->more.getValue(""));
    }*/
    return sqlCondition.str();
}


namespace {
    // All writes, including Excel rows carrying a legacy code, use the same counter lock.
    std::string personnelNumber(SqlSession& session, const std::string& supplied) {
        session.executeUpdate("INSERT INTO psi_customer_number_sequence(sequence_key,last_issued) "
            "VALUES ('people',0) ON DUPLICATE KEY UPDATE last_issued=last_issued");
        auto sequence = session.executeQueryNumerical(
            "SELECT GREATEST(last_issued, CAST(DATE(UTC_TIMESTAMP() + INTERVAL 8 HOUR) AS UNSIGNED)*1000000) "
            "FROM psi_customer_number_sequence WHERE sequence_key='people' FOR UPDATE");
        if (sequence < 20000101000000ULL || sequence > 99991231999999ULL) return {};
        auto first = supplied.find_first_not_of(" \t\r\n");
        const bool automatic = first == std::string::npos;
        std::string code;
        if (!automatic) code = supplied.substr(first, supplied.find_last_not_of(" \t\r\n") - first + 1);
        for (;;) {
            if (automatic) {
                if (sequence % 1000000 == 999999) return {};
                const auto digits = std::to_string(++sequence);
                code = "RY" + digits.substr(0, 8) + "-" + digits.substr(8);
            }
            SqlParams key;
            SQLPARAMS_PUSH(key, "s", std::string, code);
            if (session.executeQueryNumerical("SELECT COUNT(*) FROM people WHERE TRIM(number)=?", key) == 0) break;
            if (!automatic) return {};
        }
        if (automatic && session.executeUpdate("UPDATE psi_customer_number_sequence SET last_issued=" +
                std::to_string(sequence) + " WHERE sequence_key='people'") != 1) return {};
        return code;
    }
}

bool PersonnelDAO::insert(const PersonnelFileDO& one)
{
    SqlSession session;
    session.beginTransaction();
    try {
        const std::string code = personnelNumber(session, one.getNumber());
        if (code.empty()) {
            session.rollbackTransaction();
            return false;
        }
        // Forms send a frame ID. Legacy workbooks use a unique organization name.
        std::string sql = R"(
            INSERT INTO people
            (`id`,`name`,`py`,`number`,`frame`,`sex`,`tel`,`add`,`card`,`data`,`more`)
            SELECT ?, ?, ?, ?, f.id, ?, ?, ?, ?, ?, ?
            FROM frame f WHERE f.id=? OR f.name=?
        )";
        SqlParams params;
        SQLPARAMS_PUSH(params, "s", std::string, one.getId());
        SQLPARAMS_PUSH(params, "s", std::string, one.getName());
        SQLPARAMS_PUSH(params, "s", std::string, one.getPy());
        SQLPARAMS_PUSH(params, "s", std::string, code);
        SQLPARAMS_PUSH(params, "i", int, static_cast<int>(one.getSex()));
        SQLPARAMS_PUSH(params, "s", std::string, one.getTel());
        SQLPARAMS_PUSH(params, "s", std::string, one.getAdd());
        SQLPARAMS_PUSH(params, "s", std::string, one.getCard());
        SQLPARAMS_PUSH(params, "s", std::string, one.getData());
        SQLPARAMS_PUSH(params, "s", std::string, one.getMore());
        SQLPARAMS_PUSH(params, "s", std::string, one.getFrame());
        SQLPARAMS_PUSH(params, "s", std::string, one.getFrame());
        if (session.executeUpdate(sql, params) != 1) {
            session.rollbackTransaction();
            return false;
        }
        session.commitTransaction();
        return true;
    } catch (...) {
        session.rollbackTransaction();
        throw;
    }
}

bool PersonnelDAO::updateById(const std::shared_ptr<PersonnelFileDO>& po)
{
    SqlSession session;
    std::string sql = R"(
        UPDATE people
        SET name=?, frame=(SELECT id FROM frame WHERE id=? OR name=?), sex=?, tel=?, `add`=?, card=?, data=?
        WHERE id=?
    )";

    SqlParams params;
    SQLPARAMS_PUSH(params, "s", std::string, po->getName());
    SQLPARAMS_PUSH(params, "s", std::string, po->getFrame());
    SQLPARAMS_PUSH(params, "s", std::string, po->getFrame());
    SQLPARAMS_PUSH(params, "i", int, static_cast<int>(po->getSex()));
    SQLPARAMS_PUSH(params, "s", std::string, po->getTel());
    SQLPARAMS_PUSH(params, "s", std::string, po->getAdd());
    SQLPARAMS_PUSH(params, "s", std::string, po->getCard());
    SQLPARAMS_PUSH(params, "s", std::string, po->getData());
    SQLPARAMS_PUSH(params, "s", std::string, po->getId());

    int result = session.executeUpdate(sql, params);
    return result > 0;
}

bool PersonnelDAO::existsByNumber(const oatpp::String& number)
{
    if (!number || number->empty()) return false;
    SqlSession session;
    std::string sql = "SELECT COUNT(*) FROM people WHERE `number`=?";

    SqlParams params;
    SQLPARAMS_PUSH(params, "s", std::string, number->c_str());
    uint64_t count = session.executeQueryNumerical(sql, params);
    return count > 0;
}

PtrPersonnelFileDO PersonnelDAO::selectById(const string& id)
{
    SqlSession session;
    std::string sql = R"(
        SELECT
            p.`id`,
            p.`name`,
            p.`py`,
            p.`number`,
            p.`frame` AS `frame`,
            p.`sex`,
            p.`tel`,
            p.`add`,
            p.`card`,
            p.`data`,
            p.`more`
        FROM people p
        LEFT JOIN frame f ON p.`frame` = f.`id`
        WHERE p.`id` = ?
    )";
    return session.executeQueryOne<PtrPersonnelFileDO>(sql, PtrPersonnelFileMapper(), "%s", id);
}


bool PersonnelDAO::deleteById(const string& id)
{
    SqlSession session;
    string sql = "DELETE FROM people WHERE `id`=?";
    return session.executeUpdate(sql, "%s", id);
}

bool PersonnelDAO::insert(const std::shared_ptr<PersonnelFileDO>& po)
{
    if (!po) return false;
    return insert(*po); // �������������
}

bool PersonnelDAO::existsById(const oatpp::String& id)
{
    if (!id || id->empty()) return false;
    SqlSession session;
    std::string sql = "SELECT COUNT(*) FROM people WHERE `id`=?";

    SqlParams params;
    SQLPARAMS_PUSH(params, "s", std::string, id->c_str());
    uint64_t count = session.executeQueryNumerical(sql, params);
    return count > 0;
}

bool PersonnelDAO::isFrameExist(const oatpp::String& frame)
{
    if (!frame || frame->empty()) return false;
    SqlSession session;
    std::string sql = "SELECT COUNT(*) FROM frame WHERE `id`=? OR `name`=?";

    SqlParams params;
    SQLPARAMS_PUSH(params, "s", std::string, frame->c_str());
    SQLPARAMS_PUSH(params, "s", std::string, frame->c_str());
    uint64_t count = session.executeQueryNumerical(sql, params);
    return count == 1;
}

uint64_t PersonnelDAO::count(const PersonnelQuery::Wrapper& query)
{
    SqlSession session;
    SqlParams params;
    string sql = "SELECT COUNT(*) FROM people ";
    // ������ѯ����
    sql += queryConditionBuilder(query, params);
    // ִ�в�ѯ
    return session.executeQueryNumerical(sql, params);
}

// DAO�㣺��ҳ��ѯ
// ���ܣ����ݲ�ѯ������ҳ��ѯpeople��������
// DAO�㣺��ҳ��ѯ
// ���ܣ����ݲ�ѯ������ҳ��ѯpeople��������
std::list<PersonnelFileDO> PersonnelDAO::selectWithPage(const PersonnelQuery::Wrapper& query)
{
    SqlSession session;
    SqlParams params;
    string sql = "SELECT id,name,py,number,frame,sex,tel,`add`,card,data,more FROM people ";
    // ������ѯ����
    sql += queryConditionBuilder(query, params);
    // �����������
    // sql += " ORDER BY IFNULL(`update_time`, `create_time`) DESC, `id` DESC ";
    // ������ҳ����
    //sql += " LIMIT " + std::to_string(((query->pageIndex.getValue(1) - 1) * query->pageSize.getValue(10)) + "," + std::to_string(query->pageSize.getValue(10)));
    // �����ҳ����
    int offset = (query->pageIndex.getValue(1) - 1) * query->pageSize.getValue(10);
    int count = query->pageSize.getValue(10);

    // ��ȷƴ�� LIMIT �Ӿ�
    sql += " LIMIT " + std::to_string(offset) + ", " + std::to_string(count);
    // ִ�в�ѯ
    return session.executeQuery<PersonnelFileDO>(sql, PersonnelMapper(), params);
}

//std::list<PersonnelFileDO> PersonnelDAO::selectByName(const string& name)
//{
//	string sql = "SELECT id,name,sex,age FROM sample WHERE `name` LIKE CONCAT('%',?,'%')";
//	return sqlSession->executeQuery<PersonnelFileDO>(sql, PersonnelMapper(), "%s", name);
//}



std::list<PersonnelFileDO> PersonnelDAO::selectByName(const string& name)
{
    SqlSession session;
    // ��ʽ1��ʹ��CONCAT����
    string sql = "SELECT id, name, py, number, frame, sex, tel, add, card, data, more FROM people "
        "WHERE `name` LIKE CONCAT('%', ?, '%')";

    return session.executeQuery<PersonnelFileDO>(sql, PersonnelMapper(), "%s", name);
    // ������ʽ��"%s" ��ʾһ���ַ�������
}
