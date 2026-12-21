def source_reference(passage: dict) -> tuple[str, str]:
    reference_type = passage.get("reference_type")
    reference_value = passage.get("reference_value")
    if reference_type and reference_value is not None:
        return str(reference_type), str(reference_value)
    if passage.get("page") is not None:
        return "Page", str(passage["page"])
    return "Reference", "not specified"


def format_source_reference(passage: dict) -> str:
    reference_type, reference_value = source_reference(passage)
    return (
        f"[Source: {passage['source']} | "
        f"{reference_type}: {reference_value}]"
    )


def append_source_references(answer: str, passages: list[dict]) -> str:
    answer_lower = answer.casefold()
    citations = [
        citation
        for citation in dict.fromkeys(
            format_source_reference(passage) for passage in passages
        )
        if citation[1:-1].casefold() not in answer_lower
    ]
    if not citations:
        return answer
    return (
        f"{answer.rstrip()}\n\n**Supporting source references:**\n"
        + "\n".join(f"- {citation}" for citation in citations)
    )
