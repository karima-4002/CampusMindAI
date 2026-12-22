# Smart University Assistant — AI-Powered University Information System

An original, production-structured **Retrieval-Augmented Generation (RAG)** university information platform built with **FastAPI**, **Streamlit**, **XAMPP MySQL (SQLAlchemy + PyMySQL)**, **PyMuPDF**, **ChromaDB**, and **Google Gemini AI**.

Students can ask natural-language questions about official university policies, admissions, examinations, scholarships, and campus services, receiving strictly grounded answers with document source citations and page numbers—or an explicit refusal when information is absent from the official knowledge base.

---

## Architecture Overview

### Real RAG Pipeline
1. **Document Ingestion (Admin Only)**:
   - Admin uploads `.pdf` or `.txt` official documents via the Streamlit Administrator Portal (`POST /api/documents/upload`).
   - **Validation**: Extension, non-empty payload, max size (`MAX_UPLOAD_SIZE_MB`), and PDF magic-byte (`%PDF-`) checks.
   - **Text Extraction**: `PyMuPDF` (`fitz`) extracts text page by page from PDFs (tracking `page_number`), while UTF-8/Latin-1 decoding handles `.txt` files.
   - **Semantic Chunking**: `DocumentProcessor` splits text along paragraph, sentence, and word boundaries (`CHUNK_SIZE=800`, `CHUNK_OVERLAP=150`), preserving exact source page metadata.
   - **Vector Embeddings**: Configurable `EmbeddingService` supporting:
     - `local` (default): `all-MiniLM-L6-v2` via ONNX Runtime (`384`-dim dense embeddings, offline-capable).
     - `gemini`: Google Gemini embeddings (`gemini-embedding-001`) when `EMBEDDING_PROVIDER=gemini`.
   - **Dual Persistence**:
     - **XAMPP MySQL**: Stores document metadata (`documents`) and chunk records (`document_chunks`) alongside `users`, `conversations`, and `messages`.
     - **ChromaDB**: Stores dense vector embeddings and metadata in persistent local cosine-similarity collections (`data/chroma_db`).

2. **Grounded Question Answering (Student Portal)**:
   - Student submits a question (`POST /api/chat/ask`), optionally continuing an existing `conversation_id`.
   - Follow-up context is incorporated for retrieval, and the query is embedded into a dense vector.
   - **Semantic Search**: ChromaDB retrieves the top-`k` nearest chunks (`RAG_TOP_K=5`) with cosine similarity scores.
   - **Similarity Gate**: If no chunk meets `RAG_SIMILARITY_THRESHOLD` (`0.22`), the system refuses immediately without calling the LLM.
   - **Strict Grounded Generation**: Retrieved excerpts + recent conversation turns are passed to **Google Gemini** (`gemini-3.5-flash-lite`) with strict system instructions prohibiting outside knowledge or fabrication.
   - **Persistence & Citations**: User and assistant messages plus JSON source citations (title, filename, page number, similarity score, snippet) are saved in MySQL.

---

## Project Structure

```text
CampusMindAI-main/
├── backend/
│   ├── main.py                     # FastAPI entrypoint, CORS, lifespan startup
│   ├── core/
│   │   ├── config.py               # Pydantic BaseSettings (.env loader)
│   │   ├── logging_config.py       # Console + rotating file logger
│   │   └── security.py             # bcrypt hashing + PyJWT tokens
│   ├── db/
│   │   ├── base.py                 # SQLAlchemy DeclarativeBase
│   │   ├── models.py               # users, documents, document_chunks, conversations, messages
│   │   ├── session.py              # PyMySQL engine, auto-DB check, session dependency
│   │   └── init_db.sql             # XAMPP MySQL schema creation script
│   ├── schemas/                    # Pydantic request/response contracts
│   ├── services/
│   │   ├── document_processor.py   # PyMuPDF PDF & TXT extractor + overlapping chunker
│   │   ├── embedding_service.py    # Local ONNX MiniLM / Gemini embeddings
│   │   ├── vector_store.py         # ChromaDB persistent cosine vector store
│   │   ├── llm_service.py          # Google Gemini strict grounded generation
│   │   ├── rag_service.py          # End-to-end RAG ingestion & QA orchestration
│   │   └── n8n_service.py          # Optional n8n webhook automation
│   └── api/
│       ├── deps.py                 # Auth & RBAC FastAPI dependencies
│       └── routes/                 # health, auth, documents, chat, admin
├── frontend/
│   ├── app.py                      # Streamlit entrypoint & role router
│   ├── api_client.py               # REST client communicating with FastAPI
│   ├── styles.py                   # Academic UI CSS, KPI cards, source cards
│   └── views/
│       ├── auth_view.py            # Student Login, Registration & Admin Login
│       ├── student_view.py         # Student Dashboard, AI Assistant, History, KB, Profile
│       └── admin_view.py           # Admin Analytics, Upload, Indexing Status, Students, Logs
├── scripts/
│   ├── generate_sample_pdfs.py     # Generates sample university PDF/TXT files
│   └── seed_data.py                # Seeds admin, demo student, and sample documents
├── data/
│   ├── sample_docs/                # Official sample university PDFs & TXT
│   ├── uploads/                    # Uploaded files storage
│   └── chroma_db/                  # Persistent ChromaDB vector store
├── n8n/
│   └── university_rag_workflow.json # Optional n8n webhook workflow template
├── tests/
│   ├── conftest.py                 # Pytest fixtures
│   └── test_e2e_rag.py             # MySQL, Auth, RBAC, and RAG pipeline tests
├── .env.example
├── requirements.txt
└── README.md
```

---

## Windows Installation & XAMPP MySQL Setup

### 1. Prerequisites
- **Python 3.11 or 3.12**
- **XAMPP** (with **MySQL** module started on port `3306`)
- **Google Gemini API Key** from Google AI Studio (`https://aistudio.google.com/apikey`)

### 2. Start XAMPP MySQL & Initialize Database
1. Open **XAMPP Control Panel** and click **Start** next to **MySQL** (verify port `3306`).
2. Initialize the `smart_university` database and tables using either:
   - **Option A (SQL script via XAMPP MySQL CLI)**:
     ```powershell
     C:\xampp\mysql\bin\mysql.exe -u root < backend\db\init_db.sql
     ```
   - **Option B (Automatic SQLAlchemy initialization)**:
     Running `python scripts\seed_data.py` or starting FastAPI automatically creates the `smart_university` database (if missing) and all 5 tables.

### 3. Install Python Dependencies
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure `.env`
Copy `.env.example` to `.env` and add your Gemini API key:
```powershell
Copy-Item .env.example .env
```
Edit `.env`:
```env
DATABASE_URL=mysql+pymysql://root:@localhost:3306/smart_university
GEMINI_API_KEY=your_actual_google_gemini_api_key
SECRET_KEY=replace-with-a-long-random-secret-key
```

### 5. Seed Sample University Documents & Demo Accounts
```powershell
python scripts\seed_data.py
```
Default demo credentials created:
- **Administrator**: `admin@university.edu` / `Admin@12345`
- **Demo Student**: `student@university.edu` / `Student@12345`

---

## Launching the Application (Windows)

Open **two PowerShell terminals** in the project root directory:

**Terminal 1 — FastAPI Backend:**
```powershell
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs available at: `http://127.0.0.1:8000/docs`

**Terminal 2 — Streamlit Frontend:**
```powershell
streamlit run frontend\app.py
```
Web UI available at: `http://localhost:8501`

---

## Running Automated Tests

```powershell
pytest -v
```
