import json
from io import BytesIO
from pathlib import Path

import fitz
import pytest
import pytesseract
from docx import Document as WordDocument
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter

from modules.ai_engine import GroqEngine
from modules.chat_history import ChatHistoryStore
from modules.civic_chatbot import (
    CivicChatbot,
    NOT_FOUND,
    validate_citations,
)
from modules.document_processor import DocumentProcessor
from modules.policy_summarizer import PolicySummarizer
from modules.retriever import DocumentRetriever
from modules.sample_registry import load_sample_metadata
from modules.state_manager import DocumentState
from modules.text_chunker import TextChunker
from modules.i18n import TRANSLATIONS, ai_language_instruction, t


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CASES = [
    (
        "NCCP 2021.pdf",
        [
            "climate change adaptation",
            "agriculture and water resources",
            "vulnerable communities",
            "disaster risk reduction",
            "international cooperation",
        ],
    ),
    (
        "NEPDF 2024 (17.12.2024).pdf",
        [
            "education policy framework",
            "early childhood education",
            "teacher professional development",
            "learning outcomes assessment",
            "federal and provincial coordination",
        ],
    ),
]


@pytest.fixture(params=SAMPLE_CASES, ids=["climate-policy", "education-framework"])
def official_sample(request):
    filename, questions = request.param
    path = PROJECT_ROOT / "data" / "sample_documents" / filename
    document = DocumentProcessor().process(filename, path.read_bytes())
    return document, questions


class CapturingEngine:
    def __init__(self, response="Document-grounded test response."):
        self.response = response
        self.calls = []

    def is_configured(self):
        return True

    def generate(self, system_prompt, user_prompt):
        self.calls.append((system_prompt, user_prompt))
        return self.response


def _start_workspace(app):
    app.button(key="start_now").click().run(timeout=60)
    return app


def _select_sample_and_submit(app, filename):
    sample = next(
        widget for widget in app.selectbox if widget.key.startswith("sample_pdf_")
    )
    sample.set_value(filename).run(timeout=60)
    app.button(key="submit_document").click().run(timeout=60)
    return app


def test_official_sample_files_and_metadata_match():
    metadata = load_sample_metadata()
    assert set(metadata) == {
        "NCCP 2021.pdf",
        "NEPDF 2024 (17.12.2024).pdf",
    }
    for filename, record in metadata.items():
        path = PROJECT_ROOT / "data" / "sample_documents" / filename
        assert path.is_file()
        assert path.read_bytes().startswith(b"%PDF")
        assert record["title"]
        assert record["issuing_authority"]
        assert record["official_source_url"].startswith("https://")
        assert record["publication_date"]


def test_english_and_urdu_translation_catalog_is_complete():
    assert set(TRANSLATIONS["English"]) == set(TRANSLATIONS["Urdu"])
    assert set(TRANSLATIONS["English"]) == set(TRANSLATIONS["Roman Urdu"])
    assert t("tagline", "English") == TRANSLATIONS["English"]["tagline"]
    assert t("tagline", "Urdu") == TRANSLATIONS["Urdu"]["tagline"]
    assert t("tab_impact", "Urdu") != t("tab_impact", "English")
    assert "Urdu script" in ai_language_instruction("Urdu")
    assert "Latin letters only" in ai_language_instruction("Roman Urdu")
    assert "clear, easy-to-understand English" in ai_language_instruction("English")
    assert "citations" in ai_language_instruction("Urdu")


def test_both_official_samples_extract_pages_and_text(official_sample):
    document, _ = official_sample
    assert document["page_count"] > 0
    assert document["character_count"] > 1000
    assert document["chunks"]
    assert all(1 <= chunk["page"] <= document["page_count"] for chunk in document["chunks"])


def test_each_sample_retrieves_five_document_grounded_questions(official_sample):
    document, questions = official_sample
    retriever = DocumentRetriever(document["chunks"])
    assert len(questions) == 5
    for question in questions:
        results = retriever.retrieve(question, top_k=3)
        assert results, f"No retrieved passage for {document['source_name']}: {question}"
        assert all(result["source"] == document["source_name"] for result in results)
        assert all(1 <= result["page"] <= document["page_count"] for result in results)


def test_summary_and_impact_use_each_sample_evidence(official_sample):
    document, _ = official_sample
    retriever = DocumentRetriever(document["chunks"])
    engine = CapturingEngine()
    summarizer = PolicySummarizer(engine)

    summary = summarizer.summarize(document, "English", retriever)
    impact, impact_passages = summarizer.analyze_impact(
        document,
        retriever,
        "Urdu",
    )

    assert summary.startswith("Document-grounded test response.")
    assert impact.startswith("Document-grounded test response.")
    assert "Supporting source references" in summary
    assert "Supporting source references" in impact
    assert len(engine.calls) == 2
    for _, prompt in engine.calls:
        assert "[Source:" in prompt
        assert "Page:" in prompt
        assert any(chunk["text"][:80] in prompt for chunk in document["chunks"])
    assert "clear, easy-to-understand English" in engine.calls[0][1]
    assert "Urdu script" in engine.calls[1][1]
    assert "clear, easy-to-understand English" in engine.calls[0][0]
    assert "Urdu script" in engine.calls[1][0]
    assert impact_passages


def test_document_question_uses_sample_passages_and_page_references(official_sample):
    document, questions = official_sample
    retriever = DocumentRetriever(document["chunks"])
    engine = CapturingEngine()
    answer, passages = CivicChatbot(engine, retriever).answer(
        document,
        questions[0],
        "English",
    )
    assert passages
    assert "[Source:" in engine.calls[0][1]
    assert "Page:" in engine.calls[0][1]
    assert document["source_name"] in answer
    assert "Page" in answer


def test_switching_official_samples_replaces_retriever_and_chat():
    state = DocumentState()
    processor = DocumentProcessor()
    retrievers = []

    def make_retriever(chunks):
        result = DocumentRetriever(chunks)
        retrievers.append(result)
        return result

    for filename, _ in SAMPLE_CASES:
        path = PROJECT_ROOT / "data" / "sample_documents" / filename
        state.activate(filename, path.read_bytes(), processor.process, make_retriever)
        state.chat_messages.append({"role": "user", "content": "question for current doc"})

    assert state.active_source == SAMPLE_CASES[1][0]
    assert state.processed_document["source_name"] == SAMPLE_CASES[1][0]
    assert state.retriever is retrievers[1]
    assert state.chat_messages == [
        {"role": "user", "content": "question for current doc"}
    ]


@pytest.fixture
def text_pdf(tmp_path):
    path = tmp_path / "Pakistan_Policy.pdf"
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text(
        (72, 72),
        "Pakistan Policy on Public Services\n"
        "Citizens may submit written feedback within 30 days.\n"
        "Rural households and persons with disabilities are affected.\n"
        "Applications require a valid national identity document.",
    )
    pdf.set_metadata({"title": "Pakistan Public Services Policy", "author": "Official Authority"})
    pdf.save(path)
    pdf.close()
    return path


def test_actual_pdf_extraction(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    assert document["page_count"] == 1
    assert document["title"] == "Pakistan Public Services Policy"
    assert "Citizens may submit" in document["full_text"]
    assert document["chunks"][0]["page"] == 1
    assert document["metadata"]["author"] == "Official Authority"


def test_docx_extraction_preserves_paragraph_and_table_references(tmp_path):
    path = tmp_path / "policy.docx"
    word_document = WordDocument()
    word_document.add_paragraph("The policy supports accessible public services.")
    table = word_document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Requirement"
    table.cell(0, 1).text = "Publish an annual report"
    word_document.save(path)

    document = DocumentProcessor().process(path.name, path.read_bytes())

    assert document["page_count"] is None
    assert document["extraction_backend"] == "python-docx"
    assert "accessible public services" in document["full_text"]
    assert any(
        chunk["reference_type"] == "Paragraph"
        and chunk["reference_value"] == 1
        for chunk in document["chunks"]
    )
    assert any(
        chunk["reference_type"] == "Table row"
        and chunk["reference_value"] == "1, row 1"
        for chunk in document["chunks"]
    )
    explained = PolicySummarizer(CapturingEngine()).summarize(
        document,
        "English",
        DocumentRetriever(document["chunks"]),
    )
    assert "[Source: policy.docx | Paragraph: 1]" in explained


def test_docx_empty_and_invalid_files_are_rejected(tmp_path):
    empty_path = tmp_path / "empty.docx"
    WordDocument().save(empty_path)
    with pytest.raises(ValueError, match="No readable text"):
        DocumentProcessor().process(empty_path.name, empty_path.read_bytes())
    with pytest.raises(ValueError, match="valid DOCX"):
        DocumentProcessor().process("invalid.docx", b"not a word file")


def test_legacy_doc_conversion_limit_is_explicit():
    with pytest.raises(ValueError, match="Legacy .doc files are not supported"):
        DocumentProcessor().process("legacy.doc", b"legacy word data")


def test_scanned_pdf_ocr_preserves_the_original_page_reference(
    tmp_path,
    monkeypatch,
):
    image = Image.new("RGB", (500, 300), "white")
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")

    path = tmp_path / "scanned-policy.pdf"
    pdf = fitz.open()
    text_page = pdf.new_page()
    text_page.insert_text((72, 72), "This is the document cover.")
    scanned_page = pdf.new_page()
    scanned_page.insert_image(scanned_page.rect, stream=image_bytes.getvalue())
    pdf.save(path)
    pdf.close()

    ocr_calls = []
    monkeypatch.setattr(
        pytesseract,
        "get_languages",
        lambda config="": ["eng"],
    )
    monkeypatch.setattr(
        pytesseract,
        "image_to_string",
        lambda image, lang: ocr_calls.append(lang)
        or "Citizens may submit written feedback by 30 June.",
    )

    document = DocumentProcessor().process(path.name, path.read_bytes())

    assert "submit written feedback by 30 June" in document["full_text"]
    assert document["page_count"] == 2
    assert {chunk["page"] for chunk in document["chunks"]} == {1, 2}
    assert any(chunk["page"] == 2 for chunk in document["chunks"])
    assert document["extraction_backend"] == (
        "PyMuPDF + Tesseract OCR (English)"
    )
    assert ocr_calls == ["eng"]


@pytest.mark.parametrize(
    ("language", "ocr_data", "expected_language", "expected_text", "backend"),
    [
        ("Urdu", ["eng", "urd"], "urd+eng", "شہری رائے", "Tesseract OCR (Urdu)"),
        (
            "Roman Urdu",
            ["eng"],
            "eng",
            "Shehri apni raye dein",
            "Tesseract OCR (English for Roman Urdu)",
        ),
    ],
)
def test_image_ocr_uses_selected_urdu_or_roman_urdu_language(
    tmp_path,
    monkeypatch,
    language,
    ocr_data,
    expected_language,
    expected_text,
    backend,
):
    image = Image.new("RGB", (500, 200), "white")
    path = tmp_path / "citizen-feedback.png"
    image.save(path)

    ocr_calls = []
    monkeypatch.setattr(
        pytesseract,
        "get_languages",
        lambda config="": ocr_data,
    )
    monkeypatch.setattr(
        pytesseract,
        "image_to_string",
        lambda image, lang: ocr_calls.append(lang) or expected_text,
    )

    document = DocumentProcessor(language).process(path.name, path.read_bytes())

    assert document["full_text"] == expected_text
    assert document["extraction_backend"] == backend
    assert ocr_calls == [expected_language]


def test_urdu_ocr_reports_missing_language_data(tmp_path, monkeypatch):
    image = Image.new("RGB", (300, 120), "white")
    path = tmp_path / "urdu-notice.png"
    image.save(path)
    monkeypatch.setattr(pytesseract, "get_languages", lambda config="": ["eng"])

    with pytest.raises(RuntimeError, match=r"Urdu.*urd\.traineddata"):
        DocumentProcessor("Urdu").process(path.name, path.read_bytes())


def test_actual_english_image_ocr_preserves_image_reference(tmp_path):
    try:
        languages = pytesseract.get_languages(config="")
    except pytesseract.TesseractNotFoundError:
        pytest.skip("Tesseract OCR is not installed")
    if "eng" not in languages:
        pytest.skip("Tesseract English language data is not installed")

    image = Image.new("RGB", (1100, 260), "white")
    draw = ImageDraw.Draw(image)
    draw.text(
        (40, 70),
        "PUBLIC POLICY CITIZEN FEEDBACK",
        fill="black",
        font=ImageFont.load_default(size=52),
    )
    path = tmp_path / "policy-notice.png"
    image.save(path)

    document = DocumentProcessor().process(path.name, path.read_bytes())

    assert "PUBLIC POLICY CITIZEN FEEDBACK" in document["full_text"]
    assert document["extraction_backend"] == "Tesseract OCR (English)"
    assert document["chunks"][0]["reference_type"] == "Image"
    assert document["chunks"][0]["reference_value"] == 1


def test_actual_roman_urdu_image_ocr_uses_latin_language_data(tmp_path):
    try:
        languages = pytesseract.get_languages(config="")
    except pytesseract.TesseractNotFoundError:
        pytest.skip("Tesseract OCR is not installed")
    if "eng" not in languages:
        pytest.skip("Tesseract English language data is not installed")

    image = Image.new("RGB", (1600, 300), "white")
    ImageDraw.Draw(image).text(
        (40, 70),
        "Shehri apni raye 30 June tak dein",
        fill="black",
        font=ImageFont.load_default(size=64),
    )
    path = tmp_path / "roman-urdu-notice.png"
    image.save(path)

    document = DocumentProcessor("Roman Urdu").process(
        path.name,
        path.read_bytes(),
    )

    assert "Shehri apni raye 30 June tak dein" in document["full_text"]
    assert document["extraction_backend"] == (
        "Tesseract OCR (English for Roman Urdu)"
    )
    assert document["chunks"][0]["reference_type"] == "Image"


def test_actual_scanned_pdf_ocr_preserves_page_two_reference(tmp_path):
    try:
        languages = pytesseract.get_languages(config="")
    except pytesseract.TesseractNotFoundError:
        pytest.skip("Tesseract OCR is not installed")
    if "eng" not in languages:
        pytest.skip("Tesseract English language data is not installed")

    image = Image.new("RGB", (1600, 300), "white")
    ImageDraw.Draw(image).text(
        (40, 70),
        "PUBLIC POLICY CITIZEN FEEDBACK",
        fill="black",
        font=ImageFont.load_default(size=64),
    )
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")

    path = tmp_path / "scanned-notice.pdf"
    pdf = fitz.open()
    pdf.new_page().insert_text((72, 72), "Document cover")
    scanned_page = pdf.new_page()
    scanned_page.insert_image(scanned_page.rect, stream=image_bytes.getvalue())
    pdf.save(path)
    pdf.close()

    document = DocumentProcessor().process(path.name, path.read_bytes())

    assert "PUBLIC POLICY CITIZEN FEEDBACK" in document["full_text"]
    assert document["page_count"] == 2
    assert any(chunk["page"] == 2 for chunk in document["chunks"])
    assert document["extraction_backend"] == (
        "PyMuPDF + Tesseract OCR (English)"
    )


def test_chat_history_reopens_uploaded_document_and_deletes_it(text_pdf, tmp_path):
    history = ChatHistoryStore(tmp_path / "history")
    source_id = "upload:policy-document"
    source_bytes = text_pdf.read_bytes()
    history.save_document(
        source_id,
        text_pdf.name,
        "upload",
        "Pakistan Public Services Policy",
        {"author": "Official Authority"},
        source_bytes,
    )
    conversation_id = history.create_conversation(
        source_id,
        "Pakistan Public Services Policy",
    )
    passages = [{"source": text_pdf.name, "page": 1, "text": "Feedback is accepted."}]
    history.append_message(conversation_id, "user", "When can I submit feedback?")
    history.append_message(
        conversation_id,
        "assistant",
        f"Within 30 days. Source: {text_pdf.name} | Page 1.",
        passages,
    )

    reopened_store = ChatHistoryStore(tmp_path / "history")
    reopened = reopened_store.get_conversation(conversation_id)
    assert reopened["title"] == "When can I submit feedback?"
    assert reopened["source_id"] == source_id
    assert reopened["messages"][1]["passages"] == passages
    assert reopened_store.load_document_bytes(source_id) == source_bytes

    reopened_store.delete_conversation(conversation_id)
    assert reopened_store.list_conversations() == []
    assert reopened_store.get_document(source_id) is None
    assert not list((tmp_path / "history" / "documents").glob("*.pdf"))


def test_conversations_are_isolated_by_document_and_retained_until_last_delete(
    text_pdf,
    tmp_path,
):
    history = ChatHistoryStore(tmp_path / "history")
    source_bytes = text_pdf.read_bytes()
    for source_id in ("upload:first-document", "upload:second-document"):
        history.save_document(
            source_id,
            text_pdf.name,
            "upload",
            source_id,
            {},
            source_bytes,
        )
    first_conversation = history.create_conversation(
        "upload:first-document",
        "First document",
    )
    second_conversation = history.create_conversation(
        "upload:first-document",
        "First document, new chat",
    )
    other_conversation = history.create_conversation(
        "upload:second-document",
        "Second document",
    )
    history.append_message(first_conversation, "user", "Question for the first PDF")
    history.append_message(other_conversation, "user", "Question for the second PDF")

    first = history.get_conversation(first_conversation)
    second = history.get_conversation(other_conversation)
    assert first["source_id"] == "upload:first-document"
    assert second["source_id"] == "upload:second-document"
    assert history.latest_for_document("upload:first-document")["id"] == first_conversation

    first_document = history.get_document("upload:first-document")
    history.delete_conversation(first_conversation)
    assert history.get_document("upload:first-document")["stored_filename"] == first_document["stored_filename"]
    assert history.load_document_bytes("upload:first-document") == source_bytes
    history.delete_conversation(second_conversation)
    assert history.get_document("upload:first-document") is None
    assert history.get_document("upload:second-document") is not None
    assert history.load_document_bytes("upload:second-document") == source_bytes


def test_empty_pdf_returns_clear_error(tmp_path):
    path = tmp_path / "empty.pdf"
    pdf = fitz.open()
    pdf.new_page()
    pdf.save(path)
    pdf.close()
    with pytest.raises(ValueError, match="No readable text"):
        DocumentProcessor().process(path.name, path.read_bytes())


def test_invalid_pdf_is_rejected():
    with pytest.raises(ValueError, match="not a valid PDF"):
        DocumentProcessor().process("invalid.pdf", b"not a pdf")


def test_damaged_pdf_returns_clear_error():
    with pytest.raises(ValueError, match="damaged"):
        DocumentProcessor().process("damaged.pdf", b"%PDF-1.4\nnot a valid xref\n")


def test_encrypted_pdf_is_rejected(tmp_path):
    path = tmp_path / "encrypted.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret")
    with open(path, "wb") as output:
        writer.write(output)
    with pytest.raises(ValueError, match="password protected"):
        DocumentProcessor().process(path.name, path.read_bytes())


def test_file_size_limit():
    with pytest.raises(ValueError, match="20 MB"):
        DocumentProcessor().process("large.pdf", b"%PDF" + b"x" * (20 * 1024 * 1024))


def test_text_chunker_preserves_page_reference():
    chunks = TextChunker(chunk_size=100, overlap=20).chunk(
        "policy.pdf",
        [{"page": 3, "text": "The policy requires annual public reporting."}],
    )
    assert chunks[0]["source"] == "policy.pdf"
    assert chunks[0]["page"] == 3


@pytest.mark.parametrize(
    "question",
    [
        "What is this policy about?",
        "How will this decision affect ordinary citizens?",
        "Who benefits from this policy?",
        "What responsibilities do citizens have?",
        "Does this document mention any deadlines?",
        "How can citizens participate?",
    ],
)
def test_realistic_retrieval_questions(text_pdf, question):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    assert retriever.retrieve(question, top_k=3)


def test_unrelated_question_is_filtered():
    retriever = DocumentRetriever(
        [{"source": "policy.pdf", "page": 1, "text": "Citizens submit feedback."}],
        relevance_threshold=0.08,
    )
    assert retriever.retrieve("Weather in London", top_k=3) == []


def test_missing_information_response():
    assert NOT_FOUND.startswith("I could not find this information")


def test_citation_validation_accepts_source_and_page():
    passages = [{"source": "policy.pdf", "page": 2, "text": "The deadline is 30 days."}]
    assert validate_citations(
        "According to policy.pdf on Page 2, the deadline is 30 days.",
        passages,
    )


def test_citation_validation_accepts_word_paragraph_references():
    passages = [
        {
            "source": "policy.docx",
            "reference_type": "Paragraph",
            "reference_value": 3,
            "text": "The authority must publish an annual report.",
        }
    ]
    assert validate_citations(
        "The authority publishes a report. Source: policy.docx | Paragraph: 3.",
        passages,
    )


def test_citation_validation_rejects_missing_citation():
    passages = [{"source": "policy.pdf", "page": 2, "text": "The deadline is 30 days."}]
    assert not validate_citations("The deadline is 30 days.", passages)


class MockEngine:
    def __init__(self, response=None, error=None, configured=True):
        self.response = response
        self.error = error
        self.configured = configured
        self.calls = []

    def is_configured(self):
        return self.configured

    def generate(self, system_prompt, user_prompt):
        self.calls.append((system_prompt, user_prompt))
        if self.error:
            raise RuntimeError(self.error)
        if self.response is None:
            raise RuntimeError("The AI service returned an empty response.")
        return self.response


def test_chatbot_missing_evidence_does_not_call_api(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.8)
    engine = MockEngine(response="irrelevant")
    answer, passages = CivicChatbot(engine, retriever).answer(
        document,
        "Moon travel funding",
        "English",
    )
    assert answer == NOT_FOUND
    assert passages == []


def test_chatbot_missing_evidence_uses_urdu_fallback(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.8)
    answer, passages = CivicChatbot(MockEngine(), retriever).answer(
        document,
        "Moon travel funding",
        "Urdu",
    )
    assert answer == t("not_found", "Urdu")
    assert passages == []


def test_chatbot_returns_answer_and_passages(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    engine = MockEngine(
        response="Citizens may submit feedback. Source: Pakistan_Policy.pdf | Page 1."
    )
    answer, passages = CivicChatbot(engine, retriever).answer(
        document,
        "How can citizens participate?",
        "English",
    )
    assert "Page" in answer
    assert passages


def test_chatbot_passes_roman_urdu_instruction_to_model(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    engine = MockEngine(
        response="Shehri 30 din ke andar raye jama kar sakte hain. "
        "Source: Pakistan_Policy.pdf | Page 1."
    )
    answer, passages = CivicChatbot(engine, retriever).answer(
        document,
        "When can citizens submit feedback?",
        "Roman Urdu",
    )

    assert "do not answer in English" in engine.calls[0][0]
    assert "Translate factual meaning" in engine.calls[0][1]
    assert "Shehri 30 din" in answer
    assert passages


def test_chatbot_follow_up_receives_previous_conversation_context(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    engine = MockEngine(response="The document states 30 days. Source: Pakistan_Policy.pdf | Page 1.")
    CivicChatbot(engine, retriever).answer(
        document,
        "How many days does that allow?",
        "English",
        history=[{"role": "user", "content": "When may citizens submit written feedback?"}],
    )
    prompt = engine.calls[0][1]
    assert "When may citizens submit written feedback?" in prompt
    assert "How many days does that allow?" in prompt


def test_placeholder_api_key_is_rejected(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "your_groq_api_key_here")
    assert not GroqEngine().is_configured()


def test_empty_api_key_is_rejected(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    assert not GroqEngine().is_configured()


def test_state_clear_removes_all_document_data():
    state = DocumentState(
        processed_document={"source_name": "old.pdf"},
        retriever=object(),
        chat_messages=[{"role": "user", "content": "old question"}],
        active_source="old.pdf",
        privacy_consent=True,
    )
    state.clear()
    assert state.processed_document is None
    assert state.retriever is None
    assert state.chat_messages == []
    assert state.active_source is None
    assert not state.privacy_consent


def test_document_switch_resets_chat_and_consent():
    state = DocumentState(
        processed_document={"source_name": "old.pdf"},
        retriever=object(),
        chat_messages=[{"role": "assistant", "content": "old answer"}],
        active_source="old.pdf",
        privacy_consent=True,
    )
    state.clear()
    assert state.chat_messages == []
    assert state.should_process("new.pdf")


def test_summary_generation_with_mock_api(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    engine = MockEngine(
        response="Document fact: Citizens may submit written feedback. Source: Pakistan_Policy.pdf | Page 1."
    )
    result = PolicySummarizer(engine).summarize(document, "English", retriever)
    assert "Document fact" in result


def test_impact_generation_with_mock_api(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    engine = MockEngine(
        response="Policy objectives\nDocument fact: Public services policy.\nAffected groups\nDocument fact: Rural households."
    )
    result, passages = PolicySummarizer(engine).analyze_impact(
        document,
        retriever,
        "English",
    )
    assert "Policy objectives" in result
    assert passages


def test_api_error_is_reported(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    engine = MockEngine(error="provider unavailable")
    with pytest.raises(RuntimeError, match="provider unavailable"):
        CivicChatbot(engine, retriever).answer(
            document,
            "What is this policy about?",
            "English",
        )


def test_empty_model_response_is_reported(text_pdf):
    document = DocumentProcessor().process(text_pdf.name, text_pdf.read_bytes())
    retriever = DocumentRetriever(document["chunks"], relevance_threshold=0.01)
    engine = MockEngine(response=None)
    with pytest.raises(RuntimeError, match="empty response"):
        CivicChatbot(engine, retriever).answer(
            document,
            "What is this policy about?",
            "Urdu",
        )
