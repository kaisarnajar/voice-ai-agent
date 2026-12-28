import pytest

from server.speaking.speech_text import make_speakable


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("Your order 1234", "Your order one two three four"),
        ("Order **5678**", "Order five six seven eight"),
        ("order number: A1023", "order number: A one zero two three"),
        ("Your order number is 1234", "Your order number is one two three four"),
        ("order number #1234", "order number one two three four"),
        ("ticket #5521", "ticket number five five two one"),
        ("Your code is 0471", "Your code is zero four seven one"),
        ("order ID 1200", "order ID one two zero zero"),
        ("orders 1234 and 5678", "orders one two three four and five six seven eight"),
        ("ORD-10482", "O R D one zero four eight two"),
        ("invoice INV-2024-001", "invoice I N V two zero two four zero zero one"),
    ],
)
def test_an_id_is_spoken_digit_by_digit(written, spoken):
    assert make_speakable(f"{written}.") == f"{spoken}."
    assert make_speakable(f"{written}, right?") == f"{spoken}, right?"


@pytest.mark.parametrize(
    "text",
    [
        "Order 3 pizzas, or order 500 grams.",
        "The number 1 reason, and #1 too.",
        "It was 2024, and 1500 people came.",
        "Ask GPT4 about B2B, COVID-19, MP3, H2O and ISO-9001.",
        "Your order is 1500 grams.",
        "The number 1,250 or 1250.5 is not an id.",
        "The order costs $1250.",
        "My phone number is +91 98765 43210 or 555-0142.",
        "The phone number 98765 43210 is new.",
        "Update version 2024.1.",
    ],
)
def test_other_numbers_are_not_changed(text):
    assert make_speakable(text) == text


def test_a_date_after_an_order_is_still_a_date():
    text = "Order 1234 from 03/04/2026"
    assert make_speakable(text) == "Order one two three four from 3 April 2026"
