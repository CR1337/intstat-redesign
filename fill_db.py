import os
import csv
import mysql.connector
from typing import Dict

from make import ORDERED_TABLE_NAMES, get_all_table_definitions

INITIAL_DATA_DIRECTORY: str = os.path.join("database_definition", "initial_data")

table_definitions = get_all_table_definitions()
csv_tables = [
    table_name
    for table_name in ORDERED_TABLE_NAMES
    if os.path.exists(os.path.join(INITIAL_DATA_DIRECTORY, f"{table_name}.csv"))
]

connection = mysql.connector.connect(**{
    "host": "127.0.0.1",
    "port": 3306,
    "user": "super",
    "password": "password",
    "database": "intstat2"
})

# pseudo_id from the csv -> real id in the database, per table
id_translation: Dict[str, Dict[str, int]] = {}

for table_name in csv_tables:
    id_translation[table_name] = {}
    references = {
        f"{fk['name']}_id": fk["references"]
        for fk in table_definitions[table_name]["foreign_keys"]
    }

    csv_file = os.path.join(INITIAL_DATA_DIRECTORY, f"{table_name}.csv")
    with open(csv_file, newline="", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter=";")
        header = next(reader)[1:]

        for row in reader:
            cursor = connection.cursor()

            pseudo_id = row[0]
            arguments = []
            for column_name, value in zip(header, row[1:]):
                if not value:
                    arguments.append(None)
                elif column_name in references:
                    arguments.append(id_translation[references[column_name]][value])
                else:
                    arguments.append(value)

            result = cursor.callproc(f"insert_into_{table_name}", arguments + [0])
            id_translation[table_name][pseudo_id] = result[-1]

            cursor.close()

connection.commit()
connection.close()
