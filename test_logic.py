"""Run with:  python -m pytest   (or just:  python test_logic.py)"""

import pytest

from logic import calculate


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("2+3×4", "14"),
        ("10÷4", "2.5"),
        ("0.1+0.2", "0.3"),
        ("−5+2", "-3"),
        ("50%", "0.5"),
        ("(2+3)%", "0.05"),
        ("2^10", "1024"),
        ("√(16)", "4"),
        ("√(16", "4"),  # missing bracket is closed for you
        ("2π", "6.28318530718"),
        ("2(3+4)", "14"),
        ("(1+2)(3+4)", "21"),
        ("sin(30)", "0.5"),
        ("cos(60)", "0.5"),
        ("sin(180)", "0"),
        ("ln(1)", "0"),
        ("log(1000)", "3"),
        ("007+1", "8"),
    ],
)
def test_good_expressions(expression, expected):
    assert calculate(expression) == expected


def test_radians():
    assert calculate("sin(0)", degrees=False) == "0"
    assert calculate("cos(π)", degrees=False) == "-1"


@pytest.mark.parametrize(
    "expression, error",
    [
        ("1÷0", ZeroDivisionError),
        ("√(−4)", ValueError),
        ("ln(0)", ValueError),
        ("tan(90)", ValueError),
        ("2^99999", OverflowError),
        ("2+", SyntaxError),
        ("__import__('os')", ValueError),
        ("abs(3)", ValueError),
    ],
)
def test_bad_expressions(expression, error):
    with pytest.raises(error):
        calculate(expression)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
