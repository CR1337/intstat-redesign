import os
import csv
import argparse
from typing import Dict

import dummy_data
from make import ORDERED_TABLE_NAMES, get_all_table_definitions

INITIAL_DATA_DIRECTORY: str = os.path.join("database_definition", "initial_data")


def fill_initial_data(connection) -> None:
    table_definitions = get_all_table_definitions()
    csv_tables = [
        table_name
        for table_name in ORDERED_TABLE_NAMES
        if os.path.exists(os.path.join(INITIAL_DATA_DIRECTORY, f"{table_name}.csv"))
    ]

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


def is_empty(connection) -> bool:
    cursor = connection.cursor()
    cursor.execute("SELECT COUNT(*) FROM view_kontinente_aktuell;")
    count = cursor.fetchone()[0]
    cursor.close()
    return count == 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Fill the intstat2 database.")
    parser.add_argument(
        "--dummy",
        action="store_true",
        help=(
            "also add a large, human readable but invented data set for trying out the UI "
            "(countries, indicators, time series, sources, footnotes and some history)"
        ),
    )
    args = parser.parse_args()

    connection = dummy_data.connect("super")

    if is_empty(connection):
        print("Initial data …", flush=True)
        fill_initial_data(connection)
    elif not args.dummy:
        print("Initial data is already loaded, nothing to do.")

    if args.dummy:
        writers = [dummy_data.connect("write-1"), dummy_data.connect("write-2")]
        dummy_data.fill(connection, writers)
        for writer in writers:
            writer.close()

    connection.close()


if __name__ == "__main__":
    main()
