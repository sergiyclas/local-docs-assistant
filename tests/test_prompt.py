from app.rag.prompt import NOT_FOUND_ANSWER, SYSTEM_PROMPT, build_user_prompt, format_source
from app.rag.store import Retrieved

LEASE = Retrieved(text="Sixty days written notice.", filename="lease.pdf", page=4, distance=0.2)
POLICY = Retrieved(text="Logs are kept for 90 days.", filename="policy.txt", page=None, distance=0.3)


def test_source_label_includes_the_page_only_when_there_is_one():
    assert format_source(LEASE) == "lease.pdf, page 4"
    assert format_source(POLICY) == "policy.txt"


def test_context_blocks_are_numbered_for_citation():
    prompt = build_user_prompt("How much notice?", [LEASE, POLICY])

    assert "[1] (lease.pdf, page 4)" in prompt
    assert "[2] (policy.txt)" in prompt
    assert prompt.rstrip().endswith("Question: How much notice?")


def test_system_prompt_pins_the_refusal_wording():
    assert NOT_FOUND_ANSWER in SYSTEM_PROMPT
    assert "only the numbered context" in SYSTEM_PROMPT.lower()
