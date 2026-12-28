import re
from datetime import date

# Not a part of a longer number, a file name or a web address.
NOT_BEFORE = r"(?<![\w/\\.:=#@+-])"
NOT_AFTER = r"(?![\w/\\]|[.:@-]\w)"
YEAR_FIRST = re.compile(rf"{NOT_BEFORE}\d{{4}}([/-])\d\d\1\d\d{NOT_AFTER}")
# Only years from 1500 to 2199, so fewer phone numbers look like a date.
YEAR_LAST = re.compile(
    rf"{NOT_BEFORE}\d{{1,2}}([/.-])\d{{1,2}}\1(?:1[5-9]|2[01])\d\d{NOT_AFTER}"
)


def name_months(text: str, date_order: str) -> str:
    """As in "3 April 2026" for "03/04/2026", when the order is "dmy"."""
    # A date such as 09/15/2026 is possible in one order only.
    other_order = "mdy" if date_order == "dmy" else "dmy"
    text = YEAR_FIRST.sub(lambda match: name_month(match[0], ["ymd"]), text)
    return YEAR_LAST.sub(
        lambda match: name_month(match[0], [date_order, other_order]), text
    )


def name_month(written_date: str, orders: list[str]) -> str:
    numbers = [int(number) for number in re.findall(r"\d+", written_date)]
    for order in orders:
        parts = dict(zip(order, numbers, strict=True))
        try:
            real_date = date(parts["y"], parts["m"], parts["d"])
        except ValueError:
            continue
        return f"{real_date.day} {real_date:%B} {real_date.year}"
    return written_date  # there is no such day
