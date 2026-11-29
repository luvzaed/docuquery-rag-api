# DocuQuery RAG API

A Python backend for uploading documents, searching their contents semantically,
and asking a local language model questions using retrieved excerpts.

Built with FastAPI, async SQLAlchemy, PostgreSQL + pgvector, sentence-transformers
(all-MiniLM-L6-v2, 384 dimensions), pypdf, and Ollama (llama3.2 by default).

This is a **single-user API** protected by an API key. All authorized requests
share one document collection. It does not implement separate user accounts or
per-user document ownership.

## Run on Windows (PowerShell)

Run commands from the project directory. Virtual-environment activation is optional:
the commands below use its Python executable directly.

### 1. Install Python dependencies

Python 3.11+ is recommended; the existing local environment uses Python 3.14.
If you already have the project's venv, skip the first command.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe scripts\setup_env.py
```

The setup script creates .env if absent and generates an API key without printing
it. Existing database settings and a valid existing key are preserved.

### 2. Configure PostgreSQL

Install PostgreSQL and the pgvector extension for your PostgreSQL version.
Having the Python pgvector package alone does not install the database extension.

For a **new database**, open pgAdmin's Query Tool on your PostgreSQL server's
existing postgres database and execute the following outside a transaction:

```sql
CREATE DATABASE docuquery;
```

Open the Query Tool connected to the **docuquery** database, then run:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

If your DATABASE_URL already points to an existing project database, keep using
that database and enable the extension there. Do not recreate it.

Open .env locally and set DATABASE_URL using your own PostgreSQL credentials:

```dotenv
DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/docuquery
```

URL-encode reserved characters in the username or password (for example,
an @ in a password becomes %40). Never commit the real URL.
The application checks for pgvector and creates missing tables on startup.
It preserves the existing documents schema and data. Future schema changes
should use migrations; create_all does not migrate existing tables.

### 3. Start Ollama and download the model

Install and open Ollama. If it is not already serving, run this in a separate terminal:

```powershell
ollama serve
```

In your project terminal, download the model once:

```powershell
ollama pull llama3.2
```

The first upload or search also downloads the embedding model from Hugging Face.
After the models are cached, inference uses local services with the default
configuration. Changing OLLAMA_HOST can send document context to another host.

### 4. Start the API

```powershell
.\venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/ for the chat workspace. Choose **Connect**, paste the
API_KEY from your local .env, upload a document, and ask a question. Answers
stream into the chat, with expandable source excerpts. Chats and the key live
in tab memory until you reload or disconnect. Uploaded documents stay in the
database. Each question searches the shared collection independently.

For Swagger UI, open http://127.0.0.1:8000/docs. Click **Authorize**, paste the API_KEY value from
your local .env (without surrounding quotes), and authorize.
Then upload a UTF-8 .txt/.md file or a text-based PDF using POST /documents/upload,
and ask a question using POST /rag/:

```json
{"query": "What are the main points of the document?", "limit": 3}
```

Stop the server with Ctrl+C. The --reload option is for development.

On Linux/macOS, use `venv/bin/python` and forward slashes in script paths.

## API endpoints

All document, search, and RAG endpoints require the X-API-Key header.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /health | Public liveness check; does not check models on each request |
| POST | /documents/ | Insert a single short chunk (up to 500 characters) |
| POST | /documents/upload | Parse, chunk, embed, and atomically store a document |
| GET | /documents/?limit=50&offset=0 | List chunks; maximum page size is 100 |
| POST | /query/ | Retrieve matching chunks with cosine similarity scores |
| POST | /rag/ | Return an answer, retrieved document titles, and cited chunks |
| POST | /rag/stream | Stream JSON payloads using SSE framing over POST |

Uploads are limited to 10 MiB, 100 PDF pages, 250,000 extracted characters,
and 600 chunks. Filenames are limited to 230 characters. Encrypted PDFs,
malformed PDFs, empty documents, text with NUL characters, and invalid UTF-8 are rejected.
Upload requests require authentication before multipart parsing. The request body
may include up to 64 KiB of multipart overhead beyond the 10 MiB file limit.
Uploads are split to fit MiniLM's 256-token window, including special tokens.
Single-chunk inserts and queries that exceed that window return 422.
Existing embeddings keep their original values. Previously truncated documents
need reindexing to make their omitted text searchable.
Scanned PDFs require OCR before uploading.

Oversized documents return 413; unsupported or unreadable files return 400;
invalid JSON fields return 422; missing/wrong keys return 401.
Invalid or incomplete Ollama replies return 502. Model availability failures return
503 and model timeouts return 504.
After streaming starts, model errors are delivered through an error event.

## Sources and answer limitations

Retrieved excerpts are labelled [chunk:ID] in the model prompt.
The model is instructed to cite these labels. The JSON response contains:

- answer: generated text, possibly including [chunk:ID] references.
- sources: unique retrieved document titles, grouping existing upload part titles.
- citations: only retrieved chunks whose IDs appear in the generated answer.

Chunk IDs distinguish records even when filenames match. The sources field groups
by title, so separate uploads with the same filename can share a source title.
The citations field verifies that a referenced chunk was retrieved; it does not
prove that a generated claim is supported. Answers and citations need human
verification. No part of this project guarantees elimination of hallucinations.
An empty collection returns an explicit no-answer response without calling Ollama.

## Streaming protocol

Each event contains one JSON data field and ends with a blank line:

```text
event: token
data: {"text": "Hello\nworld"}

```

Event order: sources, zero or more token events, citations, done.
On generation failure: error followed by done with {"ok": false}.
The initial sources event includes the retrieved chunk IDs, titles, and excerpts.

Use a POST-capable streaming client (for example fetch with a stream reader).
The browser's native EventSource cannot send the required POST body and API-key
header. Consumers must buffer partial chunks and parse complete SSE events;
network chunks do not necessarily align with event boundaries.

## Tests

The regression suite uses Python's built-in unittest and mock services.
It does not require PostgreSQL, Ollama, or downloading embedding models.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests cover chunker termination, validation, file parsing and upload bounds,
transaction rollback, API-key checks, source handling, SSE framing, and model
failure handling. They are component tests; a real database/model smoke test
is still needed after configuring your machine.

## Privacy and Git

.env and local credentials belong on your machine. .env.example contains only
placeholders and is safe to commit. The setup script never prints the API key.

.gitignore excludes environment files, virtual environments, private keys,
common personal document formats, local uploads/data/backups, database files,
logs, and editor/assistant settings. Put private text or Markdown documents
inside data/ or private/; ordinary source .txt/.md files remain trackable.

.gitignore excludes matching untracked files; it does not encrypt files, inspect
their contents, or remove files already committed. Before a first commit,
inspect git status --short and git diff --cached. Never put secrets in
.gitignore itself or in source code.

Database SQL echo is disabled and SQL parameters are hidden. Cross-origin browser
access is disabled by default. Set CORS_ORIGINS to explicit trusted frontend
origins only if needed. API docs are public, but data endpoints require the key.

Local model inference reduces exposure to hosted AI providers; it does not
guarantee confidentiality. The database stores document text, filenames can
contain personal information, and anyone with the API key can access the shared
collection. Protect the database, machine, API key, and backups.

Bind to 127.0.0.1 for local use. Internet-facing deployment additionally needs
HTTPS, rate limits, appropriate proxy limits, and user isolation.
PDF parsing is bounded by document limits but is not a sandbox for hostile PDFs.

## Troubleshooting

- Database startup failure: verify PostgreSQL is running, check DATABASE_URL
  locally, and enable vector in that exact database.
- Missing vector extension: install pgvector for your PostgreSQL version before
  running CREATE EXTENSION.
- 401: use Authorize in Swagger or pass X-API-Key.
- 503 during generation: open Ollama and pull the configured OLLAMA_MODEL.
- Slow first upload: allow the initial embedding-model download to complete.
- Empty PDF: use a PDF with selectable text or perform OCR first.
- Invalid API key at startup: run scripts/setup_env.py.
