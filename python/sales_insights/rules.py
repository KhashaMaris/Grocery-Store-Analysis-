"""Product types, fee lines and total rows, from shared/category_rules.json.

The browser dashboard (web/src/cleaning/categorise.js) reads the same file with the same rules,
and both are checked against shared/test-cases.json. See the "_about" note in the rules file.
"""
import json
import re
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path


def _built_in_rules():
    """shared/category_rules.json. An installed package carries it as sales_insights.shared
    (see pyproject.toml); when running from the repository it is read from shared/ directly."""
    try:
        return files('sales_insights.shared') / 'category_rules.json'
    except ModuleNotFoundError:
        return Path(__file__).resolve().parents[2] / 'shared' / 'category_rules.json'


BUILT_IN_RULES = _built_in_rules()

# letters and digits only (Python's \w also counts "_")
_NOT_WORD_BEFORE = r'(?<![^\W_])'
_NOT_WORD_AFTER = r'(?![^\W_])'


def keyword_pattern(keyword: str) -> re.Pattern:
    """'bun' matches "bun" and "buns" but not "bunch"; 'tooth*' matches any word starting "tooth"."""
    k = keyword.strip().lower()
    if k.endswith('*'):
        body = re.escape(k[:-1])
    else:
        body = re.escape(k) + r'(?:e?s)?' + _NOT_WORD_AFTER
    return re.compile(_NOT_WORD_BEFORE + body)


def _compile(rules):
    return [(name, [(len(k.rstrip('*')), keyword_pattern(k)) for k in words]) for name, words in rules]


def _best_match(title: str, compiled) -> str | None:
    """The longest matching keyword wins ('sweet potato' beats 'sweet'); on a tie, the earlier type."""
    best, best_len = None, 0
    for name, patterns in compiled:
        for length, pattern in patterns:
            if length > best_len and pattern.search(title):
                best, best_len = name, length
    return best


@dataclass
class Categoriser:
    default_type: str
    fee_type: str
    total_labels: frozenset
    _rules: list
    _fee_rule: list

    @classmethod
    def from_file(cls, path=None) -> 'Categoriser':
        """The built-in rules, or a rules file of the same format."""
        source = BUILT_IN_RULES if path is None else Path(path)
        data = json.loads(source.read_text(encoding='utf-8'))
        compiled = _compile(data['rules'])
        return cls(
            default_type=data['default'],
            fee_type=data['fee_type'],
            total_labels=frozenset(t.lower() for t in data['total_labels']),
            _rules=compiled,
            _fee_rule=[r for r in compiled if r[0] == data['fee_type']],
        )

    def type_of(self, title) -> str:
        return _best_match(str(title).lower(), self._rules) or self.default_type

    def is_fee(self, title, product_type=None, extra_words=()) -> bool:
        """Fee or service line: its type is the fee type, its name matches a fee keyword,
        or it contains one of the extra words (plain substrings, e.g. a shop's own service names)."""
        s = str(title).lower()
        return (product_type == self.fee_type
                or _best_match(s, self._fee_rule) is not None
                or any(w in s for w in extra_words))

    def is_total_label(self, cell) -> bool:
        """Only a cell that is exactly a total label counts, so "Total Wash detergent" is a product."""
        if cell is None:
            return False
        s = re.sub(r'\s+', ' ', re.sub(r'[:\s]+$', '', str(cell).lower())).strip()
        return s != '' and s in self.total_labels
