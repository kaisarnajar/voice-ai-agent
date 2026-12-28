import re

DIGIT_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
]
KIND = r"(?:order|ticket|invoice|booking|tracking|reference|account|customer)s?"
LABEL = rf"\b(?i:{KIND} numbers?(?: is)?|(?:id|code)s?(?: is)?|{KIND}|numbers?)"
ID = r"(?:[A-Z]{1,5}-?)?\d{4,}(?:-\d+)*(?![\w@]|[.,/:-]\w| \d)"

HASH = re.compile(rf"(?:\bnumber )?#(?={ID})")  # as in "order #5521"
# As in "order 1234", "Order number: A1023" or "orders 1234 and 5678".
IDS_AFTER_LABEL = re.compile(rf"{LABEL}:? {ID}(?:(?:,| and| or) {ID})*")
CLEAR_ID = re.compile(
    r"\b[A-Z]{2,5}-?\d{5,}(?:-\d+)*(?![\w@]|[.,/:-]\w)"
)  # "ORD-10482"


def speak_ids(text: str) -> str:
    text = HASH.sub("number ", text)
    text = IDS_AFTER_LABEL.sub(lambda match: re.sub(ID, spell_id, match[0]), text)
    return CLEAR_ID.sub(spell_id, text)


def spell_id(match: re.Match[str]) -> str:
    letters_and_digits = match[0].replace("-", "")
    return " ".join(
        DIGIT_WORDS[int(character)] if character.isdecimal() else character
        for character in letters_and_digits
    )
