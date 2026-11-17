import pytest
from mysql.connector.errors import DatabaseError
from tests.conftest import procedure_insert

pytestmark = pytest.mark.order(12)


def test_one_value_per_breakdown_value(database_connection):
    """daten is unique per (land, indikator, datum, ugl_werte): an indicator with a breakdown has one value
    per breakdown value, one without a breakdown (ugl_werte_id NULL) only one value."""
    connection, db_name = database_connection
    country = procedure_insert(connection, "laender")[-1]
    indicator = procedure_insert(connection, "indikatoren")[-1]
    partner_a = procedure_insert(connection, "ugl_werte")[-1]
    partner_b = procedure_insert(connection, "ugl_werte")[-1]

    def value(breakdown):
        return procedure_insert(connection, "daten", ["2023-12-31", 1.5, 0, country, indicator, breakdown, 0])

    value(partner_a)
    value(partner_b)
    value(None)

    for breakdown in (partner_a, None):
        with pytest.raises(DatabaseError) as exc_info:
            value(breakdown)
        assert "Einfuegen (INSERT) von Duplikaten (" in str(exc_info.value)
