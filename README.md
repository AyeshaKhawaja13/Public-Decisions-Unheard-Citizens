# 🌍 Public Decisions, Unheard Citizens

<h3 align="center">Making Public Decisions Understandable for Everyone.</h3>

<p align="center">
  <b>AI-Powered Platform for Understanding Public Policies and Strengthening Citizen Participation</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/AI-Powered-purple?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Streamlit-Application-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" />
  <img src="https://img.shields.io/badge/Status-Prototype-success?style=for-the-badge" />
</p>

---

## 💡 About the Project

**Public Decisions, Unheard Citizens** is an AI-powered civic information platform designed to make complex government documents, public policies, and official reports easier for everyone to understand.

Government decisions affect people's everyday lives, but official documents are often difficult to read because of complex terminology, lengthy explanations, and language barriers.

Our platform uses Artificial Intelligence to transform complicated public information into simple, accessible, and multilingual explanations.

The goal is simple:

> Because being affected by a decision should never mean being excluded from understanding it.

## 🎯 The Problem

Many citizens struggle to understand public decisions because of:

- Complex government language and technical terminology.
- Limited access to information in local languages.
- Long and difficult-to-understand policy documents.
- Limited awareness of citizens' rights and responsibilities.
- Barriers faced by rural communities and people with low digital literacy.
- Limited opportunities to participate in informed public consultations.

## 🚀 Our Solution

We provide an accessible AI-powered platform where users can upload government documents, ask questions, and explore public decisions in simple language.

The system processes documents, retrieves relevant information, and generates explanations grounded in the provided content.

## ✨ Key Features

### 📄 Document Understanding
- Upload PDF and Word documents.
- Extract and process document content.
- Understand lengthy and complex public documents.
- View simplified explanations and summaries.

### 🤖 AI Civic Chatbot
- Ask questions about uploaded documents.
- Get answers in everyday language.
- Retrieve relevant information from document content.
- Receive source-grounded responses with references where available.

### 🌐 Multilingual Accessibility
- English language support.
- Urdu language support.
- Roman Urdu language support.
- Language-aware interface and responses.

### 📊 Policy Impact Understanding
Explore policy information such as:
- Who may be affected?
- What benefits are mentioned?
- What responsibilities or requirements are described?
- What important deadlines are included?

The platform only presents information supported by the available document.

### 🗂️ Chat History
- Start a new conversation.
- Access previous document-related conversations.
- Keep conversations organized around their documents.

### ♿ Accessible Interface
Designed with accessibility and usability in mind, including multilingual interaction and appropriate text direction.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Streamlit | Interactive web application |
| Groq API | AI-powered response generation |
| PyMuPDF | PDF text extraction |
| Python-docx | Word document processing |
| RAG | Document-grounded question answering |
| FAISS / Retriever | Relevant information retrieval |
| python-dotenv | Environment configuration |
| Pytest | Automated testing |

*Technology descriptions should be adjusted to match the actual installed dependencies and implementation.*

## 🏗️ Project Structure

```text
Public-Decisions-Unheard-Citizens/
│
├── app.py
│
├── components/
│   ├── landing_page.py
│   ├── upload_section.py
│   ├── summary_view.py
│   ├── chatbot_ui.py
│   └── accessibility.py
│
├── modules/
│   ├── document_processor.py
│   ├── text_chunker.py
│   ├── retriever.py
│   ├── ai_engine.py
│   ├── policy_summarizer.py
│   ├── civic_chatbot.py
│   └── participation_assistant.py
│
├── data/
│   └── sample_documents/
│       └── metadata.json
│
├── tests/
│   └── test_project.py
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## ⚙️ Installation & Setup

### 1. Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

```bash
cd YOUR_PROJECT_FOLDER
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file using the example:

```powershell
Copy-Item .env.example .env
```

Add your Groq API credentials:

```env
GROQ_API_KEY=your_actual_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

**Important:** Never upload your `.env` file or API key to GitHub.

### 5. Run the Application

```bash
streamlit run app.py
```

Open the local URL displayed in your terminal.

## 🧪 Testing

Run the automated test suite:

```bash
python -m pytest -q
```

Check Python compilation:

```bash
python -m compileall -q app.py components modules tests
```

## 📚 Sample Government Documents

The prototype includes official Pakistan policy documents for testing document understanding:

- **National Climate Change Policy 2021** — Ministry of Climate Change, Government of Pakistan.
- **National Education Policy Development Framework 2024** — Pakistan Institute of Education.

Users can also upload their own supported documents.

## 🔐 Privacy & Responsible AI

- Users should be informed before document content is sent to an external AI provider.
- API credentials must remain private.
- Responses should be grounded in available document evidence.
- Unsupported information should not be presented as fact.
- The platform is an informational tool, not a replacement for official government guidance.

## 🔮 Future Improvements

- Improved OCR for scanned government documents.
- Expanded Urdu and regional-language document recognition.
- Better accessibility for people with disabilities.
- Additional official public policy datasets.
- Improved citizen consultation and feedback workflows.
- Deployment for wider public access.

## 🌏 Our Vision

We envision a future where every citizen can understand public decisions, access important information, and participate more confidently in matters that affect their lives.

**Public information should be understandable to the public.**

---

<p align="center">
  <b>Built with ❤️ for accessible information and stronger citizen participation.</b>
  <br/>
  <i>Public Decisions, Unheard Citizens</i>
</p>
