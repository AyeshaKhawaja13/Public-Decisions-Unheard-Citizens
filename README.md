# Public Decisions, Unheard Citizens

An accessible Python (FastAPI) and React MVP that turns government and user-provided documents into plain-language explanations, grounded question answering, and citizen participation drafts.

## Features

- PDF text extraction with PyMuPDF, DOCX extraction with python-docx, and local Tesseract OCR for scanned PDF pages and images
- Separate selection for verified local government sample PDFs and user-uploaded documents
- Local, persistent chat history with per-document conversation isolation
- Groq-hosted instruction-following LLM responses
- Lightweight retrieval using TF-IDF document chunks
- Relevance filtering and source-document/page-aware citations
- Follow-up questions grounded in retrieved passages from the active document
- English, Urdu (RTL), and Roman Urdu (LTR) interface and AI explanations
- Explicit consent before external AI processing
- Participation feedback drafting
- React interface with a 3D entrance page, court-themed background, a uniform
  sidebar, and a mobile-responsive layout (FastAPI backend)

## Architecture

The application is organized into document processing, chunking, retrieval, AI, summarization, chatbot, participation, and UI modules.

```text
server.py            FastAPI backend (JSON API + serves the built React app)
frontend/            React (Vite) user interface
  public/court_bg.svg  background image (replace with your own court photo)
modules/             document processing, retrieval, AI, chat history, i18n
data/sample_documents/
tests/
```

```mermaid
flowchart LR
    U[Citizen] --> S[React UI + FastAPI]
    S --> P[PDF, DOCX, and image validation and local extraction]
    P --> C[Text chunking]
    C --> R[TF-IDF retrieval]
    R --> G[Grounding and consent checks]
    G --> A[Groq instruction-following model]
    A --> V[Citations and supporting passages]
    V --> S
    S --> H[Local SQLite chat history and uploaded document archive]
    H --> S
```

## Setup

Requirements: Python 3.10 or newer.

OCR requires the Tesseract engine in addition to the Python packages. English
and Roman Urdu OCR use Tesseract's English (`eng`) data. Urdu OCR uses the
Urdu (`urd`) data and combines it with English data when both are installed.
Install `urd.traineddata` into Tesseract's `tessdata` directory to enable Urdu
OCR. If the required engine or language data is missing, the app reports that
clearly instead of pretending OCR succeeded. On Windows, the app detects the
standard `C:\Program Files\Tesseract-OCR\tesseract.exe` installation. If
Tesseract is installed elsewhere, set `TESSERACT_CMD` to its executable path.

```powershell
cd "C:\Users\localuser\Desktop\ai cvis"
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

Add a Groq API key to `.env`:

```text
GROQ_API_KEY=your_key_here
GROQ_MODEL=qwen/qwen3.8-27b
# Optional when Tesseract is not installed in its standard Windows location:
# TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

Run:

```powershell
python -m uvicorn server:app --port 8000
```

Open `http://localhost:8000`. The compiled React app in `frontend/dist` is
served by the same server, so Node.js is only needed if you change the UI.

### Developing the React interface

```powershell
cd frontend
npm install
npm run dev      # http://localhost:5173, proxies /api to the backend on :8000
npm run build    # rebuilds frontend/dist
```

### Changing the court background

Put your own photo in `frontend/public/` named `court_bg.jpg` (or `.png` /
`.webp`). It is picked up automatically and wins over the bundled
`court_bg.svg`. Rebuild with `npm run build` for the production server.

## Demo walkthrough

1. The welcome page offers English, Urdu, and Roman Urdu. Choose **Start Now**
   to enter the document workspace.
2. Select an official sample PDF, upload a PDF/DOCX/image, type a question, or
   combine a document with a question. Submit to process it.
3. Review the document title, processing details, and extracted-text preview.
4. Give consent before any relevant passages are sent to Groq.
5. Generate a plain-language explanation or use the Policy Impact and
   participation sections.
6. Open **AI Civic Chatbot** in the sidebar to ask grounded questions and
   review page, paragraph, table-row, or image references.
7. Use **Chat History** to reopen or delete conversations. **New Chat** returns
   to the welcome screen and keeps previous conversations.
8. Switch documents and languages; each conversation retains its own document
   and retrieval context.

## Responsible use

The app extracts documents locally. It stores chat transcripts and uploaded
PDF/DOCX/image files needed to reopen those conversations in local application
storage; deleting the last conversation for a document removes its stored
file. On Windows, history defaults to
`%LOCALAPPDATA%\PublicDecisions\history`; set
`PUBLIC_DECISIONS_HISTORY_DIR` to use another local folder. Do not use shared
or synced folders for sensitive material.

The app does not send document text to Groq unless the user consents and makes an AI request. Do not place sensitive information in uploaded documents. The system retrieves document passages before generation and instructs the model not to invent missing facts. Answers are AI-generated and must be checked against the original source.

Scanned PDF pages that contain embedded page images are OCR-processed locally
with Tesseract. Images use the OCR language selected in the interface: English
and Roman Urdu use English language data; Urdu requires Tesseract's `urd`
language data. OCR accuracy depends on scan clarity and can be imperfect.
Legacy `.doc` files cannot be processed directly; convert them to `.docx` in
Microsoft Word or LibreOffice, or export them as PDF. The app explains this
limitation when a `.doc` file is submitted.
DOCX source references use paragraph/table-row numbers, and image references
identify the image rather than a page. Urdu and Roman Urdu AI quality depends
on the selected model and should be checked by a fluent speaker.

Uploads are capped at 20 MB. Chat-history persistence is local to the machine
and is not encrypted or synchronized; users of a shared computer should delete
conversations containing sensitive information.

## Sample documents

Two authentic government documents are available in `data/sample_documents/`:

- **National Climate Change Policy 2021** — Ministry of Climate Change,
  Government of Pakistan; October 2021.
- **National Education Policy Development Framework 2024** — Ministry of
  Federal Education & Professional Training, Government of Pakistan;
  December 2024.

The official source URLs and filenames are recorded in
`data/sample_documents/metadata.json`. The app displays those records when a
sample is selected. Sample PDFs are extracted locally; relevant passages are
sent to Groq only after explicit user consent.

## OCR and language limitations

PyMuPDF extracts text from text-based PDFs and Tesseract OCR can extract text
from image-based PDF pages. Standalone PNG, JPG, JPEG, and WEBP images are also
processed locally with Tesseract. English and Roman Urdu use `eng`; Urdu uses
`urd` (and `eng` when available). Urdu OCR is available only when that language
data is installed. OCR can miss or misread content, especially in low-quality
scans. Legacy `.doc` files require conversion to DOCX or PDF.

The interface supports English, Urdu with RTL layout, and Roman Urdu with LTR
layout. Generated explanations depend on the selected Groq model; review
translations and factual claims against the original document.

## Provider acknowledgements

The app uses Groq-hosted instruction-following models configured through
`GROQ_MODEL`. It does not claim Groq or the model provider is affiliated with
any Pakistani government authority. Groq API terms and privacy controls apply
when consent is granted.
=======

>>>>>>> 14777a9c717c3c72a7bea55dd7df845dd52a18ec
