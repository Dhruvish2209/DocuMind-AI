<p align="center">
  <img src="assets/images/banner.png" alt="DocuMind AI Banner" width="100%">
</p>

# DocuMind AI v4.0

<p align="center">
  <a href="https://askdocumind.streamlit.app/">
    <img src="https://img.shields.io/badge/Live%20Demo-askdocumind.streamlit.app-3B82F6?style=for-the-badge&logo=streamlit&logoColor=white" alt="Live Demo">
  </a>
</p>

> **An AI-powered document intelligence platform that turns uploaded documents into persistent, searchable, interactive knowledge using Hybrid RAG and Google Gemini.**

**Try it live:** [askdocumind.streamlit.app](https://askdocumind.streamlit.app/)

DocuMind AI lets you organize PDF, DOCX, TXT, MD, and CSV documents into persistent workspaces, chat with streaming citations, generate summaries and key takeaways, study with interactive flashcards and graded quizzes, and compare documents side by side.

---

## What's New in v4.0

- **Persistent Workspaces (SQLite + Disk FAISS)**: Create, switch, and delete named workspaces. Documents, vector indexes, chats, and generated study materials survive browser reloads.
- **Incremental Indexing & Deduplication**: Add new files without re-uploading old ones; SHA-256 hashing prevents duplicates, and individual files can be removed cleanly with automatic index rebuild.
- **Multi-Format Ingestion**: PDF (with scanned-page detection & optional OCR fallback via `pytesseract`), DOCX (paragraphs **and** tables), TXT/MD (auto encoding detection), and CSV (header-preserved row blocks).
- **Upgraded Hybrid RAG**: L2-normalized cosine similarity FAISS (`IndexFlatIP`) + regex-tokenized BM25 + safe Reciprocal Rank Fusion (RRF) + lazily cached Cross-Encoder reranking + multi-document scope filter + follow-up query rewriting.
- **Streaming Chat with Citations**: Real-time streamed responses, inline citation pills (`file.pdf · p.3`), expandable source chunk inspector with RRF/rerank scores, and Markdown/PDF transcript export.
- **Structured Outputs & Map-Reduce**: Pydantic-enforced JSON schemas for Flashcards, Quizzes, and Suggested Questions, automatic retry backoff, and map-reduce distillation for very large documents.
- **Full Study & Analysis Suite**:
  - **Executive Summary**: Executive / Detailed / Bullet Brief styles + target length slider + Markdown/PDF export.
  - **Key Takeaways**: Grouped, fact-preserving insights + Markdown/PDF export.
  - **Flashcards**: Interactive flip-card Study Deck (Shuffle, Know/Review tracker) + List View + Anki CSV / Markdown export.
  - **Quiz Generator**: Easy/Medium/Hard difficulty, score banner, answer explanations, retake flow, and Markdown export.
  - **Suggested Questions**: Click **Ask in Chat →** to jump directly into a streamed RAG answer.
  - **Compare Documents**: Side-by-side comparison matrix, shared themes, differences, and contradictions with Markdown/PDF export.

---

## Architecture

```mermaid
flowchart TD
    subgraph Ingest["Ingestion & Persistence"]
        A[Upload PDF / DOCX / TXT / MD / CSV] --> B[file_reader.py + optional OCR]
        B --> C[text_cleaner.py]
        C --> D[text_splitter.py]
        D --> E[SentenceTransformer Embeddings]
        D --> F[BM25Okapi Index]
        E --> G[FAISS IndexFlatIP on disk]
        D --> DB[(SQLite: workspaces, docs, pages, chunks, chats, artifacts)]
    end

    subgraph RAG["Hybrid RAG Chat"]
        Q[User Question] --> RW[Optional Query Rewrite]
        RW --> R1[FAISS Cosine Search]
        RW --> R2[BM25 Keyword Search]
        R1 --> RRF[Reciprocal Rank Fusion]
        R2 --> RRF
        RRF --> RR[Cross-Encoder Reranker]
        RR --> GEM[Gemini Flash Streaming + Citations]
    end

    subgraph Tools["Study & Analysis Tools"]
        DB --> MR[Map-Reduce Context Prep]
        MR --> T1[Summary / Key Takeaways / Compare]
        MR --> T2[Structured JSON: Flashcards / Quiz / Suggested Qs]
        T1 --> EXP[Export: PDF / Markdown / Anki CSV]
        T2 --> EXP
    end

    G --> RAG
    F --> RAG
```

---

## Project Structure

```text
DocuMindAI/
├── assets/
│   ├── css/main.css
│   └── images/banner.png
├── components/
│   ├── ai_tools.py
│   ├── chat.py
│   ├── compare.py
│   ├── flashcards.py
│   ├── key_points.py
│   ├── quiz.py
│   ├── sidebar.py
│   ├── suggested_questions.py
│   ├── summary.py
│   ├── uploader.py
│   └── workspace.py
├── pages/
│   └── 1_Documents.py
├── utils/
│   ├── ai_service.py
│   ├── bm25_store.py
│   ├── compare.py
│   ├── document_processor.py
│   ├── embeddings.py
│   ├── exporter.py
│   ├── file_reader.py
│   ├── flashcards.py
│   ├── key_points.py
│   ├── quiz.py
│   ├── rag.py
│   ├── rank_fusion.py
│   ├── reranker.py
│   ├── retriever.py
│   ├── session.py
│   ├── storage.py
│   ├── suggested_questions.py
│   ├── summary.py
│   ├── text_cleaner.py
│   ├── text_splitter.py
│   ├── ui.py
│   └── vector_store.py
├── Home.py
├── config.py
├── requirements.txt
└── README.md
```

---

## Installation & Setup

1. Clone the repository and move into it:
   ```bash
   git clone https://github.com/Dhruvish2209/DocuMind-AI.git
   cd DocuMind-AI
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. *(Optional)* Enable OCR for scanned PDFs:
   ```bash
   pip install pytesseract pillow
   ```
   and install [Tesseract-OCR](https://github.com/tesseract-ocr/tesseract) on your system.

5. Create a `.env` file in the project root:
   ```env
   GOOGLE_API_KEY=your_gemini_api_key_here
   ```

6. Run the app:
   ```bash
   streamlit run Home.py
   ```

Local workspace data (`data/documind.db` and `data/indexes/`) is automatically created and excluded via `.gitignore`.

---

## Screenshots

### Home
![Home](screenshots/home.png)

### Upload
![Upload](screenshots/upload.png)

### Chat
![Chat](screenshots/chat.png)

### Executive Summary
![Summary](screenshots/summary.png)

### Key Takeaways
![Key Takeaways](screenshots/key_takeaways.png)

### Flashcards
![Flashcards](screenshots/flashcards.png)

### Quiz
![Quiz](screenshots/quiz.png)

### Suggested Questions
![Suggested Questions](screenshots/suggested_question.png)

---

## Author

**Dhruvish Chudasama**  
MCA Student | AI & Machine Learning Enthusiast
