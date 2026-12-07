import pytest

from alerts_core.text import normalize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Ανακοίνωση  Εξετάσεων", "ανακοινωση εξετασεων"),
        ("ΕΞΕΤΑΣΕΙΣ", "εξετασεισ"),
        ("εξετάσεις", "εξετασεισ"),  # final ς and capital Σ match
        ("Διαλέξεις ΪΫ ϊΰ", "διαλεξεισ ιυ ιυ"),  # diaeresis removed
        ("  Exam\tDates\n", "exam dates"),
        ("", ""),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected
