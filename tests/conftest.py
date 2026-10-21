import os
import json
from random import random, randint, choice
from string import ascii_letters
import pytest
import json
import mysql.connector
from mysql.connector import Error
from typing import Any, Dict, List

USERNAME: str = "super"

DATABASES: List[Dict[str, str | int]] = [
    {
        "host": "127.0.0.1",
        "port": 3306,
        "user": USERNAME,
        "password": "password",
        "database": "intstat2",
    }
]

USER_TABLE_NAME: str = "nutzer"

TABLE_DEFINITIONS_DIRECTORY: str = os.path.join("database_definition", "tables")

USED_RADNOM_VALUES_FILENAME: str = os.path.join("tests", "tmp", "used_random_values.json")

CREATED_IDS_FILENAME: str = os.path.join("tests", "tmp", "created_ids.json")


def existing_texts() -> List[str]:
    """Text values already in the database (e.g. ISO codes of loaded countries), so random ones avoid them."""
    connection = mysql.connector.connect(**DATABASES[0])
    values = set()
    for definition in get_table_definitions():
        for column in definition["columns"]:
            if column["type"].startswith("VARCHAR"):
                rows = fetch(connection, f"SELECT DISTINCT {column['name']} FROM view_{definition['table_name']}_aktuell;")
                values.update(str(r[0]).lower() for r in rows if r[0] is not None)
    connection.close()
    return sorted(values)


def pytest_sessionstart(session):
    used_random_values = {
        "INTEGER": [],
        "DATE": [],
        "DOUBLE": [],
        "VARCHAR": existing_texts(),
        "TINYINT UNSIGNED": []
    }
    with open(USED_RADNOM_VALUES_FILENAME, 'w') as f:
        json.dump(used_random_values, f, indent=4)

    with open(CREATED_IDS_FILENAME, 'w') as f:
        json.dump([], f)


def pytest_sessionfinish(session, exitstatus):
    # Only rows created during this session are deleted, never pre-existing data.
    with open(CREATED_IDS_FILENAME, 'r') as f:
        created_ids = json.load(f)

    connection = mysql.connector.connect(**DATABASES[0])

    for table_name, id_ in created_ids:
        is_active = fetch(
            connection,
            f"SELECT 1 FROM view_{table_name}_aktuell WHERE {table_name}_id = {id_};",
        )
        if not is_active:
            continue
        cursor = connection.cursor()
        cursor.callproc(f"delete_from_{table_name}", [id_])
        cursor.close()

    connection.commit()
    connection.close()


def fetch(connection, statement) -> Any:
    cursor = connection.cursor()
    cursor.execute(statement)
    result = cursor.fetchall()
    cursor.close()
    return result


def run(connection, statement) -> None:
    cursor = connection.cursor()
    cursor.execute(statement)
    cursor.close()


@pytest.fixture(params=DATABASES, ids=[db["database"] for db in DATABASES])
def database_connection(request):
    database_config = request.param
    connection = None

    try:
        connection = mysql.connector.connect(**database_config)
        print(f"Connected to {database_config['database']}.")
    except Error as e:
        print(f"The error {e} occurred for {database_config['database']}.")
        pytest.fail(f"Failed to connect to {database_config['database']}.")

    yield connection, database_config["database"]

    if connection and connection.is_connected():
        connection.close()
        print(f"Connection to {database_config['database']} closed.")


def get_table_definitions():
    filenames = [
        fn for fn in os.listdir(TABLE_DEFINITIONS_DIRECTORY) if fn.endswith(".json")
    ]

    table_definitions = []
    for fn in filenames:
        with open(os.path.join(TABLE_DEFINITIONS_DIRECTORY, fn), "r") as file:
            table_definitions.append(json.load(file))

    return table_definitions


@pytest.fixture(
    params=get_table_definitions(),
    ids=[d["table_name"] for d in get_table_definitions()],
)
def table_definition(request):
    definition = request.param
    yield definition

def get_random_value(type_: str = "INTEGER", quote_text: bool = False) -> Any:
    with open(USED_RADNOM_VALUES_FILENAME, 'r') as f:
        used_random_values = json.load(f)

    result = None

    match type_:
        case "INTEGER":
            while (v := randint(-(2**31), -1)) in used_random_values["INTEGER"]:
                pass
            used_random_values["INTEGER"].append(v)
            result = v

        case "DATE":
            v = None
            while v is None or v in used_random_values["DATE"]:
                year = randint(1970, 2000)
                month = randint(1, 12)
                day = randint(1, 28)
                v = f"{year:04}-{month:02}-{day:02}"
                if quote_text:
                    v = f"'{v}'"
            used_random_values["DATE"].append(v.replace("'", ""))
            result = v

        case "DOUBLE":
            while (v := random()) in used_random_values["DOUBLE"]:
                pass
            used_random_values["DOUBLE"].append(v)
            result = v

        case _ if type_.startswith("VARCHAR(") and type_.endswith(")"):
            v = None
            # MySQL compares strings case-insensitively, so deduplicate in lower case
            while v is None or v.replace("'", "").lower() in used_random_values["VARCHAR"]:
                length = int(type_[8:-1])
                v = "".join(choice(ascii_letters) for _ in range(length))
                if quote_text:
                    v = f"'{v}'"
            used_random_values["VARCHAR"].append(v.replace("'", "").lower())
            result = v

        case "TINYINT UNSIGNED":
            while (v := randint(0, 255)) in used_random_values["TINYINT UNSIGNED"]:
                pass
            used_random_values["TINYINT UNSIGNED"].append(v)
            result = v

        case "BOOL" | "BOOLEAN":
            result = randint(0, 1)

        case _:
            raise ValueError(f"Unknown type: {type_}")

    with open(USED_RADNOM_VALUES_FILENAME, 'w') as f:
        json.dump(used_random_values, f, indent=4)

    return result


def procedure_insert(connection, table_name, arguments=None) -> List[Any]:
    table_definition = list(
        filter(lambda d: d["table_name"] == table_name, get_table_definitions())
    )[0]

    if arguments is None:
        fk_values = []
        for fk in table_definition["foreign_keys"]:
            if not fk["not_null"]:
                fk_values.append(None)
                continue
            fk_values.append(procedure_insert(connection, fk["references"])[-1])

        table_name = table_definition["table_name"]

        column_values = [
            str(get_random_value(c["type"], quote_text=False))
            for c in table_definition["columns"]
        ]

        arguments = column_values + fk_values + [0]

    cursor = connection.cursor()
    print(f"{arguments=}")
    result = cursor.callproc(f"insert_into_{table_name}", arguments)
    print(f"{result=}")
    cursor.close()

    with open(CREATED_IDS_FILENAME, 'r') as f:
        created_ids = json.load(f)
    created_ids.append([table_name, result[-1]])
    with open(CREATED_IDS_FILENAME, 'w') as f:
        json.dump(created_ids, f)

    return result
