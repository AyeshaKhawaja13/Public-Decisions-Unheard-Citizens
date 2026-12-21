from modules.i18n import ai_language_instruction
from modules.source_references import format_source_reference


class ParticipationAssistant:
    """Drafts citizen feedback from retrieved document passages."""

    def __init__(self, engine):
        self.engine = engine

    @staticmethod
    def procedure_passages(retriever) -> list[dict]:
        return retriever.retrieve(
            "public consultation feedback submission procedure deadline",
            top_k=4,
        )

    def draft_feedback(self, retriever, topic: str, language: str) -> str:
        """Return a feedback draft. Raises LookupError when no evidence is found
        and RuntimeError when the AI service fails."""
        passages = retriever.retrieve(topic, top_k=4)
        context = "\n\n".join(
            f"{format_source_reference(p)}\n{p['text']}" for p in passages
        )
        if not context:
            raise LookupError("no relevant evidence")
        system_prompt = (
            f"{ai_language_instruction(language)} "
            "Draft respectful citizen feedback only from document passages. "
            "Clearly distinguish facts from the citizen's opinion. "
            "Do not submit feedback, claim a deadline, invent a link, or present "
            "interpretations as official policy. "
            "Ask the citizen to verify details against the official source."
        )
        user_prompt = (
            f"{ai_language_instruction(language)}\n"
            f"Citizen concern: {topic}\n\n"
            f"Document passages:\n{context}"
        )
        return self.engine.generate(system_prompt, user_prompt)
