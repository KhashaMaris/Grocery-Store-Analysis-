"""Small helpers shared by the insight cards: p-values, evidence labels and number formatting."""

import math

import numpy as np

SEED = 42  # fixed so the page shows the same numbers on every rebuild


def p_two_sided(z):
    """Two-sided p-value from a z score (normal approximation; fine for n of about 30 or more)."""
    return math.erfc(abs(z) / math.sqrt(2))


def evidence(p):
    return 'Strong' if p < 0.01 else 'Moderate' if p < 0.05 else 'Weak' if p < 0.20 else 'Not significant'


def fmt_p(p):
    return '< 0.001' if p < 0.001 else f'{p:.3f}'


def nice(v):
    """Round a positive number to 1, 2, 2.5 or 5 times a power of ten (for bins and band edges)."""
    if v <= 0:
        return 1.0
    e = 10 ** math.floor(math.log10(v))
    return min((m * e for m in (1, 2, 2.5, 5, 10)), key=lambda c: abs(c - v))


def short_num(v):
    return f'{v / 1000:g}k' if v >= 1000 else f'{v:g}'


def r(v, d=2):
    return round(float(v), d)
