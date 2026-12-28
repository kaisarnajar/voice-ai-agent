import pytest

from server.speaking.money import speak_amounts
from server.speaking.speech_text import make_speakable


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("$5 million", "5 million dollars"),
        ("$1.5 billion", "1.5 billion dollars"),
        ("€ 2 trillion", "2 trillion euros"),
        ("£1,250 thousand", "1,250 thousand pounds"),
        ("₹2 lakh", "2 lakh rupees"),
        ("₹2.5 Crore", "2.5 Crore rupees"),
        ("₹1 lakh crore", "1 lakh crore rupees"),
        ("₹2L", "2 lakh rupees"),
        ("₹3 Cr", "3 crore rupees"),
        ("$5M", "5 million dollars"),
        ("-₹2 lakh", "-2 lakh rupees"),
        ("Rs. 500", "₹500"),
        ("Rs.500", "₹500"),
        ("INR 1,25,000", "₹1,25,000"),
        ("Rs 2 lakh", "2 lakh rupees"),
        ("$5-10", "$5 to $10"),
        ("$1.50 – $2.50", "$1.50 to $2.50"),
        ("$5-10 million", "5 to 10 million dollars"),
        ("₹50,000-₹1 lakh", "50,000 to 1 lakh rupees"),
        ("$5M-$10M", "5 million to 10 million dollars"),
        ("$5M–10M", "5 million to 10 million dollars"),
        ("₹2 lakh-₹3 lakh", "2 lakh to 3 lakh rupees"),
        ("Rs. 2 lakh - Rs. 3 lakh", "2 lakh to 3 lakh rupees"),
        ("$5 million – $10 million", "5 million to 10 million dollars"),
        ("$500K-$1.5M", "500 thousand to 1.5 million dollars"),
        ("$5 - $10", "$5 to $10"),
        ("50%-60%", "50% to 60%"),
        ("50% – 60%", "50% to 60%"),
    ],
)
def test_an_amount_is_spoken_in_the_right_order(written, spoken):
    assert speak_amounts(f"It is {written}.") == f"It is {spoken}."
    assert speak_amounts(f"({written}, or more)") == f"({spoken}, or more)"


@pytest.mark.parametrize(
    "text",
    [
        "It costs $1, $45.50, $0.99, $1,250, £20, € 20 or ₹500.",
        "It grew by 5%, 5 %, 3.5% or 50-60%.",
        "Use $HOME, $1 and ${2}, or s/a/$1-b/.",
        "It costs US$5 million or A$5-10.",
        "Open https://a.b/$5-10 or https://a.b/?price=$5-10&off=100%25.",
        "Print %d and 100%25.",
        "It is $5-10-2026.",
        "$5 - 3 = 2, $5-3 = 2 and $10 - $3 = $7.",
        "50% - 20% = 30%.",
        "It costs US$5M-$10M.",
        "The $5 lakeside tour takes 5 hrs 20.",
    ],
)
def test_other_text_is_not_changed(text):
    assert speak_amounts(text) == text


def test_the_voice_gets_the_amount_without_markdown():
    assert make_speakable("- **$5 million**") == "5 million dollars."


def test_a_calculation_is_not_a_range():
    text = "$10 million - $3 million = $7 million"
    spoken = "10 million dollars - 3 million dollars = 7 million dollars"
    assert speak_amounts(text) == spoken
