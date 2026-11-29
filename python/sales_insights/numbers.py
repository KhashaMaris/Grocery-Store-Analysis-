"""Read amounts written in any common format. Same rules as web/src/cleaning/numbers.js,
checked by both test suites against shared/test-cases.json."""
import math
import re

import pandas as pd

_THOUSANDS_COMMA = re.compile(r'^\d{1,3}(,\d{3})+$')
_THOUSANDS_DOT = re.compile(r'^\d{1,3}(\.\d{3}){2,}$')


def parse_number(value) -> float:
    """'1,234.50', '1.234,50', '(12.00)' (negative), 'USD 1,200', '€ 7,99', '15%' -> float; NaN when there is no number."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if math.isfinite(value) else math.nan
    s = '' if value is None else str(value).strip()
    if not s:
        return math.nan
    negative = bool(re.match(r'^\(.*\)$', s) or re.search(r'-\s*$', s) or re.match(r'^[^\d]*-', s))
    s = re.sub(r'[^\d.,]', '', s)
    if not s:
        return math.nan

    has_comma, has_dot = ',' in s, '.' in s
    if has_comma and has_dot:
        # whichever separator comes last is the decimal point
        s = s.replace('.', '').replace(',', '.', 1) if s.rfind(',') > s.rfind('.') else s.replace(',', '')
    elif has_comma:
        s = s.replace(',', '') if _THOUSANDS_COMMA.match(s) else s.replace(',', '.', 1)
    elif has_dot and _THOUSANDS_DOT.match(s):
        s = s.replace('.', '')  # 1.234.567
    m = re.match(r'^\d*\.?\d*', s)  # like JavaScript's parseFloat: read the leading number
    try:
        n = float(m.group(0))
    except ValueError:
        return math.nan
    return -n if negative else n


def to_number(series: pd.Series) -> pd.Series:
    return series.map(parse_number).astype(float)
