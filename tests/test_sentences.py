import pytest

from server.speaking.sentences import MAX_LENGTH, SentenceSplitter


def split(*pieces):
    splitter = SentenceSplitter()
    sentences = []
    for piece in pieces:
        sentences += splitter.add(piece)
    rest = splitter.finish()
    if rest:
        sentences.append(rest)
    return sentences


def test_a_sentence_comes_out_as_soon_as_it_is_complete():
    splitter = SentenceSplitter()
    assert splitter.add("The capital of France is Pa") == []
    assert splitter.add("ris.") == []  # more may follow, as in "3.14"
    assert splitter.add(" It is") == ["The capital of France is Paris."]
    assert splitter.add(" big.") == []
    assert splitter.finish() == "It is big."


@pytest.mark.parametrize(
    ("text", "sentences"),
    [
        ("Pi is 3.14 today.", ["Pi is 3.14 today."]),
        ("Hi! How are you? Good.", ["Hi!", "How are you?", "Good."]),
        ("Really?! Wait... Yes.", ["Really?!", "Wait...", "Yes."]),
        ('He said "Yes." Then he left.', ['He said "Yes."', "Then he left."]),
        ("(It is old.) Very old.", ["(It is old.)", "Very old."]),
        ("One.\nTwo.", ["One.", "Two."]),
        ("No mark at the end", ["No mark at the end"]),
        ("One. ", ["One."]),
        ("", []),
        ("Ask Dr. Smith. He knows.", ["Ask Dr. Smith.", "He knows."]),
        ("It costs Rs. 500. Buy it.", ["It costs Rs. 500.", "Buy it."]),
        ("Eat fruit (e.g. apples). Drink.", ["Eat fruit (e.g. apples).", "Drink."]),
        ("1. Sit down. 2. Rest.", ["1. Sit down.", "2. Rest."]),
        ("It was 1969. Then it ended.", ["It was 1969.", "Then it ended."]),
        ("I have 12. You have 3.", ["I have 12.", "You have 3."]),
        ("Two tips:\n\n- Drink\n- Sleep", ["Two tips:", "- Drink", "- Sleep"]),
        ("Ask the Dr.\nThen rest.", ["Ask the Dr.", "Then rest."]),
        ("Hi:\n\n```py\na. b\n\nc\n```\nOk.", ["Hi:", "```py\na. b\n\nc\n```", "Ok."]),
        ("Hi: ```\na\n```\n", ["Hi:", "```\na\n```"]),
        ("Hi. ~~~ sh\n```\na\n~~~ \nOk.", ["Hi.", "~~~ sh\n```\na\n~~~", "Ok."]),
        ("````\n```\na\n```\n````\nOk.", ["````\n```\na\n```\n````", "Ok."]),
        (
            "1. Run:\n   ```\n   a\n   ```\n2. Ok",
            ["1. Run:", "```\n   a\n   ```", "2. Ok"],
        ),
        ("```\na\n```\n```\nb\n```\n", ["```\na\n```", "```\nb\n```"]),
        ("```\nIt never. Ends", ["```\nIt never. Ends"]),
        ("Use ```a``` here.\nOk.", ["Use ```a``` here.", "Ok."]),
        ("Use ``` for code. Ok.", ["Use ``` for code.", "Ok."]),
    ],
)
def test_the_size_of_the_pieces_does_not_matter(text, sentences):
    assert split(text) == sentences
    assert split(*text) == sentences  # one letter at a time


def test_it_can_be_used_again_after_finish():
    splitter = SentenceSplitter()
    splitter.add("First answer")
    splitter.finish()
    assert splitter.add("Second answer. ") == ["Second answer."]


def test_a_long_sentence_is_cut_at_the_last_comma():
    first = "word " * 25 + "word,"
    second = "more " * 25 + "end."
    text = f"{first} {second}"
    assert split(text) == [first, second]
    assert split(*text) == [first, second]


def test_without_a_good_comma_it_is_cut_at_a_space():
    text = "Yes, " + "word " * 80 + "end."
    sentences = split(text)
    assert split(*text) == sentences
    assert " ".join(sentences) == text
    assert all(len(sentence) <= MAX_LENGTH for sentence in sentences)
    assert sentences[0] != "Yes,"


def test_text_without_any_space_is_cut_too():
    text = "a" * (MAX_LENGTH * 2 + 10)
    sentences = split(text)
    assert split(*text) == sentences
    assert [len(sentence) for sentence in sentences] == [MAX_LENGTH, MAX_LENGTH, 10]


def test_a_long_code_block_is_not_cut():
    code = "```python\n" + "print(1). \n" * 200 + "```"
    text = f"Here it is: {code}\nDone."
    assert split(text) == split(*text) == ["Here it is:", code, "Done."]


def test_an_address_is_not_cut():
    link = f"https://example.com/{'long_path/' * 50}?id=5"
    text = f"Write to a.b@example.com. Open {link} now. Bye."
    sentences = split(text)
    assert split(*text) == sentences
    assert sentences == ["Write to a.b@example.com.", "Open", link, "now.", "Bye."]
