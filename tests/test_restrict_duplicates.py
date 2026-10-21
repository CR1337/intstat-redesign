import pytest
from mysql.connector.errors import DatabaseError
from tests.conftest import USER_TABLE_NAME, procedure_insert, run

pytestmark = pytest.mark.order(8)


def test_restrict_duplicates(database_connection, table_definition):
    connection, db_name = database_connection
    table_name = table_definition["table_name"]

    if table_name == USER_TABLE_NAME:
        pytest.skip(f"No INSERT procedure for {table_name}.")

    if not table_definition["unique_sets"]:
        return

    results = procedure_insert(connection, table_name)
    with pytest.raises(DatabaseError) as exc_info:
        procedure_insert(connection, table_name, arguments=results)

    assert "Einfuegen (INSERT) von Duplikaten (" in str(exc_info.value)
    assert exc_info.value.sqlstate == "45000"

    # the failed procedure must not leave direct inserts unlocked
    with pytest.raises(DatabaseError) as exc_info:
        run(connection, f"INSERT INTO tab_{table_name}({table_name}_id) VALUES (-1);")

    assert (
        "Einfuegen (INSERT) ist nur von der entsprechenden PROCEDURE aus erlaubt!"
        in str(exc_info.value)
    )
