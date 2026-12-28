from difflib import SequenceMatcher

from server.hearing.overlap import is_only_stop, split_into_words

ECHO_SIMILARITY = 0.82  # from 0 to 1, chosen with recorded echoes
FEWEST_ECHO_WORDS = 3  # in front of the user's own words


def remove_echo(heard_text: str, agent_text: str) -> str:
    """The microphone may hear the agent first, and then the user."""
    heard_words = split_into_words(heard_text.lower())
    agent_words = split_into_words(agent_text.lower())
    for end in reversed(find_shared_ends(heard_words, agent_words)):
        first_part = " ".join(heard_words[:end])
        if end >= FEWEST_ECHO_WORDS and is_echo(first_part, agent_text):
            last_part = " ".join(heard_words[end:])
            is_more_echo = is_echo(last_part, agent_text) or is_odd_word(last_part)
            return "" if is_more_echo else last_part

    if is_echo(heard_text, agent_text):
        return ""
    return heard_text


def find_shared_ends(heard_words: list[str], agent_words: list[str]) -> list[int]:
    """Where does each group of words end that the agent said too?"""
    matcher = SequenceMatcher(None, heard_words, agent_words, autojunk=False)
    groups = matcher.get_matching_blocks()
    return [group.a + group.size for group in groups if group.size >= 2]


def is_odd_word(text: str) -> bool:
    # Flux often mishears the last word of an echo, so it is not the user.
    return len(text.split()) == 1 and not is_only_stop(text)


def is_echo(heard_text: str, agent_text: str) -> bool:
    return find_similarity(heard_text, agent_text) >= ECHO_SIMILARITY


def find_similarity(heard_text: str, agent_text: str) -> float:
    """How well does the best matching part of the agent's text fit?"""
    heard_words = split_into_words(heard_text.lower())
    agent_words = split_into_words(agent_text.lower())
    if not heard_words or not agent_words:
        return 0.0

    matcher = SequenceMatcher(autojunk=False)
    matcher.set_seq2(" ".join(heard_words))
    best_similarity = 0.0
    last_start = max(0, len(agent_words) - len(heard_words))
    for start in range(last_start + 1):
        agent_part = agent_words[start : start + len(heard_words)]
        matcher.set_seq1(" ".join(agent_part))
        if matcher.quick_ratio() > best_similarity:  # skips most of the slow work
            best_similarity = max(best_similarity, matcher.ratio())
    return best_similarity
