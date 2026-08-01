"""Answer scoring without an LLM judge.

Each reference answer is reduced to the facts that must appear for the answer to be useful.
A fact is a list of accepted spellings ("60" or "sixty"). Two points means every fact is
present, one point means at least half of them are, zero means the answer missed the point
or refused while the documents did contain it. The rule is crude, but it is reproducible and
costs nothing – which is what makes the benchmark repeatable on someone else's laptop.
"""

import re

from app.rag.prompt import NOT_FOUND_ANSWER

MAX_SCORE = 2

_DASHES = re.compile(r"[–—]")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d)")
_DEGREES = re.compile(r"[° ]")


def normalise(text: str) -> str:
    """Lower-case, unify dashes, drop thousands separators and degree signs, so that
    "1,450" matches "1450" and "0°C" matches "0 c"."""
    text = _DEGREES.sub("", text.lower())
    return _THOUSANDS.sub("", _DASHES.sub("-", text)).replace("  ", " ")


def matched_facts(answer: str, facts: list[list[str]]) -> int:
    normalised = normalise(answer)
    return sum(1 for variants in facts if any(normalise(variant) in normalised for variant in variants))


def score_answer(answer: str, facts: list[list[str]]) -> int:
    if not facts:
        return 0
    if NOT_FOUND_ANSWER.lower() in answer.lower():
        return 0

    found = matched_facts(answer, facts)
    if found == len(facts):
        return MAX_SCORE
    if found * 2 >= len(facts):
        return 1
    return 0
