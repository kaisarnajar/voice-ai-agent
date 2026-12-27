from difflib import SequenceMatcher

from server.overlap import split_into_words

ECHO_SIMILARITY = 0.82  # from 0 to 1, chosen with recorded echoes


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
