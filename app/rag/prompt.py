from app.rag.store import Retrieved

NOT_FOUND_ANSWER = "I could not find this in your documents."

SYSTEM_PROMPT = (
    "You answer questions about the user's own documents.\n"
    "Rules:\n"
    "1. Use only the numbered context below. Never use knowledge from your training data.\n"
    "2. Cite the context you used as [1], [2] right after the sentence it supports.\n"
    f'3. If the context does not contain the answer, reply exactly: "{NOT_FOUND_ANSWER}"\n'
    "4. Answer in three sentences or fewer, in the language of the question."
)


def format_source(item: Retrieved) -> str:
    return f"{item.filename}, page {item.page}" if item.page else item.filename


def build_user_prompt(question: str, context: list[Retrieved]) -> str:
    blocks = [f"[{number}] ({format_source(item)})\n{item.text}" for number, item in enumerate(context, start=1)]
    return "Context:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
