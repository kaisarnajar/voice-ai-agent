import re

CURRENCIES = {"$": "dollars", "€": "euros", "£": "pounds", "₹": "rupees"}
SHORT_SCALES = {
    "k": "thousand",
    "m": "million",
    "b": "billion",
    "l": "lakh",
    "cr": "crore",
}
SCALES = r"thousand|million|billion|trillion|lakh crore|lakhs?|crores?|cr|[kmbl]"
SCALE = rf" ?({SCALES})\b"
NUMBER = r"(\d+(?:,\d+)*(?:\.\d+)?)"  # as in "1,250.50"
SIGN = r"(?<![\w/=$])(?<!\w[-–])([$€£₹]) ?"  # but not in "US$5"

RUPEES = re.compile(r"(?<![\w/.])(?:Rs\.?|INR) ?(?=\d)", re.IGNORECASE)  # "Rs. 500"
PRICE = re.compile(rf"{SIGN}{NUMBER}{SCALE}(?![-–]\S)", re.IGNORECASE)  # "$5 million"
# As in "$5-10", "$5 - $10" or "$5M-$10M", but not in "$5 - 3" or "$5 - $3 = $2".
PRICE_RANGE = re.compile(
    rf"{SIGN}{NUMBER}(?:{SCALE})?(?:[-–]| [-–] (?=\1))(?:\1 ?)?{NUMBER}(?:{SCALE})?+"
    r"(?!\w|[.,–-][$€£₹]?\d| ?=)",
    re.IGNORECASE,
)
PERCENT_RANGE = re.compile(r"(\d%)(?:[-–]| [-–] )(?=[\d.]+%(?! ?=))")  # "50%-60%"


def speak_amounts(text: str) -> str:
    """Only what the voice gets wrong. It reads "$45.50" and "5%" well."""
    text = RUPEES.sub("₹", text)
    text = PRICE_RANGE.sub(speak_price_range, text)
    text = PRICE.sub(speak_price, text)
    return PERCENT_RANGE.sub(r"\1 to ", text)


def speak_price(match: re.Match[str]) -> str:
    sign, number, scale = match.groups()
    return f"{add_scale(number, scale)} {CURRENCIES[sign]}"


def speak_price_range(match: re.Match[str]) -> str:
    sign, low, low_scale, high, high_scale = match.groups()
    if low_scale or high_scale:
        low, high = add_scale(low, low_scale), add_scale(high, high_scale)
        return f"{low} to {high} {CURRENCIES[sign]}"
    return f"{sign}{low} to {sign}{high}"


def add_scale(number: str, scale: str | None) -> str:
    if scale is None:
        return number
    return f"{number} {SHORT_SCALES.get(scale.lower(), scale)}"
