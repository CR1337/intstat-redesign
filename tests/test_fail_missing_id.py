import pytest
from mysql.connector.errors import DatabaseError
from tests.conftest import get_random_value

pytestmark = pytest.mark.order(10)

MISSING_ID: int = -1


def test_fail_delete_missing_id(database_connection, table_definition):
    connection, db_name = database_connection
    table_name = table_definition["table_name"]

    cursor = connection.cursor()
    with pytest.raises(DatabaseError) as exc_info:
        cursor.callproc(f"delete_from_{table_name}", [MISSING_ID])
    cursor.close()

    assert "Eintrag existiert nicht (mehr)" in str(exc_info.value)
    assert exc_info.value.sqlstate == "45000"


def test_fail_update_missing_id(database_connection, table_definition):
    connection, db_name = database_connection
    table_name = table_definition["table_name"]

    if table_definition["columns"]:
        column = table_definition["columns"][0]
        name, value = column["name"], get_random_value(column["type"])
    else:
        name, value = table_definition["foreign_keys"][0]["name"], 1

    cursor = connection.cursor()
    with pytest.raises(DatabaseError) as exc_info:
        cursor.callproc(f"update_value_{table_name}_{name}", [MISSING_ID, value])
    cursor.close()

    assert "Eintrag existiert nicht (mehr)" in str(exc_info.value)
    assert exc_info.value.sqlstate == "45000"
