"""Behavioral coverage for CoralNet CSV input."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from preprocessor.core.serialization.coralnet_labelset_csv_reader import CoralNetLabelsetRow, read_coralnet_labelset

MINIMAL = (
    "Label ID,Short Code\n2798,Aca\n8116,Ace_ace\n11677,Acr\n11599,AF\n1799,AF_Hyd\n"
    "11600,AF_Maa\n1252,AF_Mac\n2143,Ana_ste\n218,Asp\n2486,Asp_arm\n1869,Asp_tax\n11603,BB\n11604,BBB" + " \n"
)
EXTENDED = (
    "CoralNet Functional Group,Morpho-Functional - Level 1,Morpho-Functional - Level 2,Genus/family level,"
    'Species level,"On CoralNet (Label present, Code adjusted, Existing label, manually Verified)",'
    "Label ID,Added to CoralNet,IORL Short code,Short Code,CoralNet Name,CoralNet Existing Name,"
    "CoralNet Description,CoralNet Existing Link\n"
    "Other Invertebrates,Encrusting sponge,,,,LCE,147,,,ES,Encrusting sponge,Encrusting sponge,"
    "Encrusting sponge,https://coralnet.ucsd.edu/label/147/\n"
    "Other Invertebrates,Encrusting sponge,encrusting sponge orange,,,LC,11586,,,ESO,"
    "Encrusting sponge orange,-,Encrusting sponge,https://coralnet.ucsd.edu/label/11586/\n"
    "Other Invertebrates,Encrusting sponge,encrusting sponge orange,,Scopalina lophiropoda,LC,11587,,,"
    "ESO_Sco,Scopalina lophiropoda,-,Encrusting sponge,https://coralnet.ucsd.edu/label/11587/\n"
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            MINIMAL,
            list(
                zip(
                    [2798, 8116, 11677, 11599, 1799, 11600, 1252, 2143, 218, 2486, 1869, 11603, 11604],
                    [
                        "Aca",
                        "Ace_ace",
                        "Acr",
                        "AF",
                        "AF_Hyd",
                        "AF_Maa",
                        "AF_Mac",
                        "Ana_ste",
                        "Asp",
                        "Asp_arm",
                        "Asp_tax",
                        "BB",
                        "BBB",
                    ],
                    [None] * 13,
                    strict=False,
                )
            ),
        ),
        (
            EXTENDED,
            [
                (147, "ES", "Encrusting sponge"),
                (11586, "ESO", "Encrusting sponge orange"),
                (11587, "ESO_Sco", "Scopalina lophiropoda"),
            ],
        ),
        (
            (
                '\ufeff Name ,Short Code,Label ID,CoralNet Name\r\n" é,\r\ntext ", A ,0,Fallback\r\n'
                " , B ,-1,Fallback\r\n , C ,2, \r\n"
            ),
            [(0, "A", " é,\r\ntext "), (-1, "B", "Fallback"), (2, "C", None)],
        ),
        ("Name,Label ID,Short Code\nOnly,7,Seven\n", [(7, "Seven", "Only")]),
        ("Label ID,Short Code\n\n , \n", []),
    ],
)
def test_should_normalize_rows_when_reading_valid_layouts(
    tmp_path: Path, text: str, expected: list[tuple[int, str, str | None]]
) -> None:
    """Should normalize rows when reading valid layouts."""
    # Arrange
    path = tmp_path / "labels.csv"
    path.write_bytes(text.encode("utf-8"))
    # Act
    rows = read_coralnet_labelset(path)
    # Assert
    assert [(row.coralnet_id, row.coralnet_short_code, row.name) for row in rows] == expected


INVALID = [
    ("", "headers"),
    ("Label ID,Name\n", "Required headers"),
    ("Label ID,Short Code, Short Code \n", "Duplicate headers"),
    ("Label ID,Short Code,\n", "empty headers"),
    ("Label ID,Short Code\n7,A\n,B\n", "line 3"),
    ("Label ID,Short Code\n7,A\n ,B\n", "integer"),
    ("Label ID,Short Code\n7,A\nx,B\n", "integer"),
    ("Label ID,Short Code\n7,A\n8, \n", "line 3"),
    ("Label ID,Short Code\n7,A\n8\n", "Expected 2 cells"),
    ("Label ID,Short Code\n7,A\n8,B,C\n", "Expected 2 cells"),
    ('Label ID,Short Code\n7,A\n8,"unterminated', "line 3"),
    ("Label ID,Short Code\n007,A\n7,B\n", "Duplicate Label ID: 7"),
]


@pytest.mark.parametrize(("text", "detail"), INVALID)
def test_should_reject_entire_file_when_input_is_invalid(tmp_path: Path, text: str, detail: str) -> None:
    """Should reject entire file when input is invalid."""
    # Arrange
    path = tmp_path / "labels.csv"
    path.write_text(text)
    # Act / Assert
    with pytest.raises(ValueError, match=detail) as error:
        read_coralnet_labelset(path)
    assert error.value.__cause__ is not None


def test_should_require_strict_integer_when_constructing_row() -> None:
    """Should require strict integer when constructing row."""
    # Arrange / Act / Assert
    with pytest.raises(ValidationError):
        CoralNetLabelsetRow.model_validate({"coralnet_id": "7", "coralnet_short_code": "A"})
