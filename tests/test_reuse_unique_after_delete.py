import pytest
from tests.conftest import USER_TABLE_NAME, procedure_insert

pytestmark = pytest.mark.order(9)


def test_reuse_unique_after_delete(database_connection, table_definition):
    connection, db_name = database_connection
    table_name = table_definition["table_name"]

    if table_name == USER_TABLE_NAME:
        pytest.skip(f"No deletes for {table_name}.")

    if not table_definition["unique_sets"]:
        pytest.skip("No unique sets to test.")

    results = procedure_insert(connection, table_name)

    cursor = connection.cursor()
    cursor.callproc(f"delete_from_{table_name}", [results[-1]])
    cursor.close()

    new_results = procedure_insert(connection, table_name, arguments=results)

    assert new_results[-1] != results[-1]
