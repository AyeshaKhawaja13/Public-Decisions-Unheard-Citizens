from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class DocumentState:
    processed_document: Optional[dict] = None
    retriever: Optional[object] = None
    chat_messages: list = None
    active_source: Optional[str] = None
    privacy_consent: bool = False

    def __post_init__(self):
        if self.chat_messages is None:
            self.chat_messages = []

    def clear(self) -> None:
        self.processed_document = None
        self.retriever = None
        self.chat_messages = []
        self.active_source = None
        self.privacy_consent = False

    def activate(
        self,
        source_name: str,
        source_bytes: bytes,
        processor: Callable,
        retriever_factory: Callable,
    ) -> dict:
        candidate = processor(source_name, source_bytes)
        if not candidate.get("chunks"):
            raise ValueError(
                "No readable text was found. This may be a scanned PDF or an unsupported document."
            )
        new_retriever = retriever_factory(candidate["chunks"])
        self.processed_document = candidate
        self.retriever = new_retriever
        self.chat_messages = []
        self.active_source = source_name
        self.privacy_consent = False
        return candidate

    def should_process(self, source_name: Optional[str]) -> bool:
        if not source_name:
            return False
        if self.processed_document is None:
            return True
        return (
            self.processed_document.get("source_name") != source_name
            or self.active_source != source_name
        )
