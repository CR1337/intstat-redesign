import pytest
from tests.conftest import USER_TABLE_NAME, procedure_insert, get_random_value, fetch

pytestmark = pytest.mark.order(11)


def test_procedure_update_all(database_connection, table_definition):
    connection, db_name = database_connection
    table_name = table_definition["table_name"]

    if table_name == USER_TABLE_NAME:
        pytest.skip(f"No updates for {table_name}.")

    columns = table_definition["columns"]
    if len(columns) == 0:
        pytest.skip("No columns to test.")

    results = procedure_insert(connection, table_name)
    id_ = results[-1]
    fk_values = list(results[len(columns):-1])
    new_values = [get_random_value(c["type"], False) for c in columns]

    result_pre = fetch(
        connection,
        f"SELECT gueltig_seit FROM tab_{table_name} WHERE {table_name}_id = {id_};",
    )

    cursor = connection.cursor()
    cursor.callproc(f"update_{table_name}", [id_] + new_values + fk_values)
    cursor.close()

    result_post = fetch(
        connection,
        f"SELECT gueltig_seit FROM tab_{table_name} WHERE {table_name}_id = {id_};",
    )
    assert len(result_post) == len(result_pre) + 1

    stored = fetch(
        connection,
        f"SELECT {', '.join(c['name'] for c in columns)} "
        f"FROM view_{table_name}_aktuell WHERE {table_name}_id = {id_};",
    )[0]
    for column, new_value, stored_value in zip(columns, new_values, stored):
        if column["type"] == "DATE":
            assert str(stored_value) == new_value
        elif column["type"] == "DOUBLE":
            assert stored_value == pytest.approx(new_value)
        else:
            assert stored_value == new_value
