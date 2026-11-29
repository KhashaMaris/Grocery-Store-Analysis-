"""The Python side of shared/test-cases.json. tests/web/shared-rules.test.js checks the same cases in JavaScript."""
import math

import pandas as pd
import pytest

from sales_insights.insights.abc import abc_classes
from sales_insights.numbers import parse_number
from sales_insights.rules import Categoriser


@pytest.fixture(scope='module')
def categoriser():
    return Categoriser.from_file()


def test_product_types(categoriser, shared_cases):
    for title, expected in shared_cases['product_type']:
        assert categoriser.type_of(title) == expected, title


def test_fee_lines(categoriser, shared_cases):
    for title, expected in shared_cases['fee']:
        assert categoriser.is_fee(title, categoriser.type_of(title)) == expected, title


def test_total_rows(categoriser, shared_cases):
    for cell, expected in shared_cases['total_row']:
        assert categoriser.is_total_label(cell) == expected, repr(cell)


def test_numbers(shared_cases):
    for text, expected in shared_cases['number']:
        got = parse_number(text)
        if expected is None:
            assert math.isnan(got), text
        else:
            assert got == pytest.approx(expected), text


def test_abc_classes(shared_cases):
    for nets, expected in shared_cases['abc']:
        names = [f'p{i}' for i in range(len(nets))]
        got = abc_classes(pd.Series(nets, index=names, dtype=float))
        assert [got[n] for n in names] == expected, nets


def test_extra_fee_words_are_substrings(categoriser):
    assert categoriser.is_fee('Courier service', None, ['courier'])
    assert not categoriser.is_fee('Coffee beans', None, ['courier'])
