"""FastAPI backend for Public Decisions, Unheard Citizens.

Serves the JSON API used by the React frontend and, when the frontend has been
built (``npm run build`` inside ``frontend/``), the compiled static site too.
"""
import hashlib
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from modules.ai_engine import GroqEngine
from modules.chat_history import ChatHistoryStore
from modules.civic_chatbot import CivicChatbot
from modules.document_processor import DocumentProcessor
from modules.i18n import TRANSLATIONS, t, translated_reference
from modules.participation_assistant import ParticipationAssistant
from modules.policy_summarizer import PolicySummarizer
from modules.retriever import DocumentRetriever
from modules.sample_registry import SAMPLE_DIRECTORY, load_sample_metadata

load_dotenv()

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"

app = FastAPI(title="Public Decisions API")
history = ChatHistoryStore()
engine = GroqEngine()
summarizer = PolicySummarizer(engine)
participation = ParticipationAssistant(engine)

# source_id -> {"document": dict, "retriever": DocumentRetriever}
_ACTIVE: dict[str, dict] = {}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _error(status: int, key: str, detail: str = "") -> JSONResponse:
    return JSONResponse(status_code=status, content={"error_key": key, "detail": detail})


def _friendly_error_key(error: Exception) -> str:
    message = str(error).casefold()
    rules = [
        (("not a valid pdf",), "invalid_pdf"),
        (("password protected", "encrypted"), "encrypted_pdf"),
        (("ocr found no readable text",), "ocr_no_text"),
        (("legacy .doc",), "unsupported_doc"),
        (("unsupported document type",), "unsupported_file_type"),
        (("word document could not be opened",), "invalid_docx"),
        (("image could not be opened",), "invalid_image"),
        (("pixel limit",), "image_too_large"),
        (("20 mb", "size limit"), "too_large"),
    ]
    if "no readable text" in message and "word document" in message:
        return "empty_docx"
    for needles, key in rules:
        if any(n in message for n in needles):
            return key
    if "no readable text" in message:
        return "extract_scanned"
    if "tesseract" in message or "ocr is unavailable" in message or (
        "ocr" in message and "language data" in message
    ):
        return "ocr_unavailable"
    if "could not be opened" in message or "damaged" in message:
        return "damaged_pdf"
    return "process_failed"


def _ai_error_key(error: Exception) -> str:
    return "api_missing" if "GROQ_API_KEY" in str(error) else "ai_error"


def _read_stored_document(record: dict) -> bytes:
    if record["source_kind"] == "sample":
        filename = Path(record["source_name"]).name
        if filename != record["source_name"]:
            raise FileNotFoundError("The sample document reference is invalid.")
        path = SAMPLE_DIRECTORY / filename
        if not path.is_file():
            raise FileNotFoundError("The sample document is no longer available.")
        return path.read_bytes()
    return history.load_document_bytes(record["source_id"])


def _activate(source_id: str, source_name: str, source_bytes: bytes, language: str) -> dict:
    """Process a document (or reuse the cached result) and index it for retrieval."""
    cached = _ACTIVE.get(source_id)
    if cached:
        return cached
    document = DocumentProcessor(language).process(source_name, source_bytes)
    if not document.get("chunks"):
        raise ValueError(
            "No readable text was found. This may be a scanned PDF or an unsupported document."
        )
    retriever = DocumentRetriever(document["chunks"])
    sample = load_sample_metadata().get(source_name)
    if sample:
        document["title"] = sample["title"]
        document["metadata"].update(
            {
                "issuing_authority": sample["issuing_authority"],
                "official_source_url": sample["official_source_url"],
                "publication_date": sample["publication_date"],
            }
        )
    _ACTIVE[source_id] = {"document": document, "retriever": retriever}
    return _ACTIVE[source_id]


def _document_payload(source_id, source_name, source_kind, entry, conversation) -> dict:
    document = entry["document"]
    return {
        "source_id": source_id,
        "source_name": source_name,
        "source_kind": source_kind,
        "title": document["title"],
        "metadata": document.get("metadata", {}),
        "page_count": document.get("page_count"),
        "reference_count": document.get("reference_count"),
        "character_count": document["character_count"],
        "text_preview": document["full_text"][:30000],
        "conversation_id": conversation["id"],
        "messages": conversation["messages"],
    }


def _clean_passages(passages: list[dict], language: str) -> list[dict]:
    cleaned = []
    for passage in passages or []:
        label, value = translated_reference(passage, language)
        cleaned.append(
            {
                "source": str(passage.get("source", "")),
                "reference_label": label,
                "reference_value": str(value),
                "text": str(passage.get("text", ""))[:1000],
            }
        )
    return cleaned


def _entry_for_source(source_id: str, language: str) -> dict:
    """Return the active document, re-processing it from local storage after a restart."""
    if source_id in _ACTIVE:
        return _ACTIVE[source_id]
    record = history.get_document(source_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Unknown document.")
    source_bytes = _read_stored_document(record)
    return _activate(source_id, record["source_name"], source_bytes, language)


# --------------------------------------------------------------------------
# request models
# --------------------------------------------------------------------------
class AiRequest(BaseModel):
    language: str = "English"
    consent: bool = False


class MessageRequest(AiRequest):
    question: str


class DraftRequest(AiRequest):
    topic: str


class NewConversationRequest(BaseModel):
    source_id: str


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------
@app.get("/api/i18n")
def get_translations():
    return TRANSLATIONS


@app.get("/api/status")
def get_status():
    return {"ai_configured": engine.is_configured()}


@app.get("/api/samples")
def list_samples():
    metadata = load_sample_metadata()
    files = []
    if SAMPLE_DIRECTORY.is_dir():
        files = sorted(
            p.name for p in SAMPLE_DIRECTORY.iterdir()
            if p.is_file() and p.suffix.casefold() == ".pdf"
        )
    return [{"filename": name, **metadata.get(name, {})} for name in files]


@app.post("/api/documents")
async def open_document(
    language: str = Form("English"),
    sample: str | None = Form(None),
    file: UploadFile | None = File(None),
):
    if file is not None and file.filename:
        source_name = Path(file.filename).name
        source_bytes = await file.read()
        source_kind = "upload"
        if len(source_bytes) > MAX_UPLOAD_BYTES:
            return _error(413, "too_large")
        digest = hashlib.sha256()
        digest.update(source_name.casefold().encode("utf-8"))
        digest.update(b"\0")
        digest.update(source_bytes)
        source_id = "upload:" + digest.hexdigest()
    elif sample:
        source_name = Path(sample).name
        path = SAMPLE_DIRECTORY / source_name
        if source_name != sample or not path.is_file():
            return _error(404, "sample_unavailable")
        source_bytes = path.read_bytes()
        source_kind = "sample"
        source_id = f"sample:{source_name}"
    else:
        return _error(400, "document_required_for_query")

    try:
        entry = _activate(source_id, source_name, source_bytes, language)
    except Exception as exc:  # noqa: BLE001 - mapped to a friendly message
        key = _friendly_error_key(exc)
        return _error(422, key, str(exc) if key == "process_failed" else "")

    document = entry["document"]
    history.save_document(
        source_id, source_name, source_kind, document["title"],
        document.get("metadata", {}), source_bytes,
    )
    conversation = history.latest_for_document(source_id)
    if conversation is None:
        conversation = history.get_conversation(
            history.create_conversation(source_id, document["title"])
        )
    return _document_payload(source_id, source_name, source_kind, entry, conversation)


@app.get("/api/conversations")
def list_conversations():
    return history.list_conversations()


@app.post("/api/conversations")
def new_conversation(body: NewConversationRequest):
    record = history.get_document(body.source_id)
    if record is None:
        return _error(404, "history_open_failed")
    return {"id": history.create_conversation(body.source_id, record["title"])}


@app.post("/api/conversations/{conversation_id}/open")
def open_conversation(conversation_id: str, language: str = "English"):
    conversation = history.get_conversation(conversation_id)
    if conversation is None:
        return _error(404, "history_open_failed")
    try:
        source_bytes = _read_stored_document(conversation)
        entry = _activate(
            conversation["source_id"], conversation["source_name"], source_bytes, language
        )
    except (FileNotFoundError, OSError, ValueError):
        return _error(404, "history_open_failed")
    except Exception as exc:  # noqa: BLE001
        return _error(422, _friendly_error_key(exc))
    return _document_payload(
        conversation["source_id"], conversation["source_name"],
        conversation["source_kind"], entry, conversation,
    )


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: str):
    history.delete_conversation(conversation_id)
    return {"ok": True}


@app.post("/api/conversations/{conversation_id}/messages")
def send_message(conversation_id: str, body: MessageRequest):
    conversation = history.get_conversation(conversation_id)
    if conversation is None:
        return _error(404, "history_open_failed")
    question = body.question.strip()
    if not question:
        return _error(400, "chat_placeholder")
    entry = _entry_for_source(conversation["source_id"], body.language)
    previous = list(conversation["messages"])
    history.append_message(conversation_id, "user", question)

    passages: list[dict] = []
    error_detail = None
    if not body.consent:
        answer = t("consent_chat", body.language)
    elif not engine.is_configured():
        answer = t("api_missing", body.language)
    else:
        try:
            answer, passages = CivicChatbot(engine, entry["retriever"]).answer(
                entry["document"], question, body.language, history=previous
            )
        except RuntimeError as exc:
            answer = t("ai_error", body.language)
            error_detail = str(exc)
    history.append_message(conversation_id, "assistant", answer, passages=passages)
    return {
        "answer": answer,
        "passages": _clean_passages(passages, body.language),
        "error_detail": error_detail,
    }


def _consent_guard(body: AiRequest):
    if not body.consent:
        return _error(400, "consent_required")
    return None


@app.post("/api/documents/{source_id:path}/summary")
def summarize(source_id: str, body: AiRequest):
    if (blocked := _consent_guard(body)):
        return blocked
    entry = _entry_for_source(source_id, body.language)
    try:
        result = summarizer.summarize(entry["document"], body.language, entry["retriever"])
    except RuntimeError as exc:
        return _error(502, _ai_error_key(exc), str(exc))
    return {"markdown": result}


@app.post("/api/documents/{source_id:path}/impact")
def impact(source_id: str, body: AiRequest):
    if (blocked := _consent_guard(body)):
        return blocked
    entry = _entry_for_source(source_id, body.language)
    try:
        result, passages = summarizer.analyze_impact(
            entry["document"], entry["retriever"], body.language
        )
    except RuntimeError as exc:
        return _error(502, _ai_error_key(exc), str(exc))
    return {"markdown": result, "passages": _clean_passages(passages, body.language)}


@app.get("/api/documents/{source_id:path}/procedure")
def procedure(source_id: str, language: str = "English"):
    entry = _entry_for_source(source_id, language)
    return {
        "passages": _clean_passages(
            participation.procedure_passages(entry["retriever"]), language
        )
    }


@app.post("/api/documents/{source_id:path}/feedback")
def draft_feedback(source_id: str, body: DraftRequest):
    if not body.topic.strip():
        return _error(400, "topic_required")
    if (blocked := _consent_guard(body)):
        return blocked
    if not engine.is_configured():
        return _error(503, "api_missing")
    entry = _entry_for_source(source_id, body.language)
    try:
        draft = participation.draft_feedback(entry["retriever"], body.topic, body.language)
    except LookupError:
        return _error(404, "no_relevant_evidence")
    except RuntimeError as exc:
        return _error(502, "ai_error", str(exc))
    return {"markdown": draft}


# --------------------------------------------------------------------------
# Built React frontend (production)
# --------------------------------------------------------------------------
if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404)
        candidate = (FRONTEND_DIST / path).resolve()
        if path and candidate.is_file() and FRONTEND_DIST in candidate.parents:
            return FileResponse(candidate)
        if "." in Path(path).name:  # missing static file, e.g. an optional court_bg.jpg
            raise HTTPException(status_code=404)
        return FileResponse(FRONTEND_DIST / "index.html")
