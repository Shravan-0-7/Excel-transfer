import pytest
from app import parse_pasted_data, quote_identifier, infer_mysql_type


def test_quote_identifier_valid():
    assert quote_identifier("Students") == "`Students`"


def test_quote_identifier_invalid():
    with pytest.raises(ValueError):
        quote_identifier("student table")


def test_parse_valid_data():
    headers, rows = parse_pasted_data(
        "Name\tAge\nShravan\t21\nRahul\t22"
    )

    assert headers == ["Name", "Age"]
    assert len(rows) == 2


def test_parse_empty_data():
    with pytest.raises(ValueError):
        parse_pasted_data("")


def test_parse_duplicate_columns():
    with pytest.raises(ValueError):
        parse_pasted_data("Name\tname\nShravan\t21")


def test_infer_integer_type():
    assert infer_mysql_type(["10", "20"]) == "BIGINT"


def test_infer_decimal_type():
    assert infer_mysql_type(["10.5", "20.5"]) == "DECIMAL(18,4)"


def test_infer_text_type():
    assert infer_mysql_type(["Apple", "Orange"]) == "TEXT"  