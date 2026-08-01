import json

from app.rag.prompt import NOT_FOUND_ANSWER
from benchmark.runner import QUESTIONS_PATH, REFERENCES_PATH
from benchmark.scoring import score_answer

NOTICE = [["60", "sixty"], ["day"]]


def test_full_score_when_every_fact_is_present():
    assert score_answer("Either party must give sixty days of written notice.", NOTICE) == 2


def test_half_score_when_half_of_the_facts_are_present():
    assert score_answer("The notice period is 60 units of something.", NOTICE) == 1


def test_zero_when_nothing_matches():
    assert score_answer("The agreement can be ended at any time.", NOTICE) == 0


def test_refusal_scores_zero_even_if_words_overlap():
    assert score_answer(NOT_FOUND_ANSWER, NOTICE) == 0


def test_thousands_separators_and_dashes_are_normalised():
    assert score_answer("The rent is 1,450 USD.", [["1450"]]) == 2
    assert score_answer("Three years – from purchase.", [["-"]]) == 2


def test_every_question_has_a_reference_answer():
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    references = json.loads(REFERENCES_PATH.read_text(encoding="utf-8"))

    assert {item["id"] for item in questions} == set(references)
    assert all(reference["facts"] for reference in references.values())


def test_reference_answers_score_full_marks_against_their_own_facts():
    references = json.loads(REFERENCES_PATH.read_text(encoding="utf-8"))

    for question_id, reference in references.items():
        assert score_answer(reference["answer"], reference["facts"]) == 2, question_id
