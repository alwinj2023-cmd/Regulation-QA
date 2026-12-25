# CHRIST University Regulation AI — Q&A with Version Control

A Streamlit-based conversational RAG advisor for **CHRIST (Deemed to be University)** BTech academic regulations (School of Engineering and Technology - SOET).

## Features
- **Grounded RAG Q&A:** PyMuPDF extraction → clause-aware chunking → Sentence Transformers (`all-MiniLM-L6-v2`) → FAISS (`IndexFlatIP`) → Google Gemini (`google-genai`).
- **Evidence & Confidence Indicators:** Qualitative evidence status (`Sufficiently Supported`, `Partially Supported`, `Insufficiently Supported`) plus configurable similarity threshold filtering.
- **Regulation Version Management & Comparison:** SQLite metadata store with SHA-256 duplicate content detection, overwrite confirmation, stale-chunk replacement, and clause-level diff comparison (including renumbered clause detection).
- **Conflict & Hierarchy Detection:** Flags batch mismatches, BTech Regulation vs. Student Handbook precedence, and circulars.
- **Interactive Chat UI:** Dark-mode ChatGPT-style interface, multi-session chat history, expandable source citations, voice input (`streamlit-mic-recorder`), browser Web Speech API text-to-speech (`Read`/`Stop`/`Replay`), and clipboard copy.

## Architecture
```text
app.py                      # Streamlit UI, caching, session-isolated secrets, PDF upload & comparison
src/
  document_loader.py        # PyMuPDF text extraction with page metadata
  text_chunker.py           # Sliding-window chunker with clause regex detection
  embeddings.py             # Lazy-loaded SentenceTransformer (all-MiniLM-L6-v2)
  retriever.py              # Thread-safe FAISS IndexFlatIP + atomic persistence + evidence eval
  version_manager.py        # SQLite metadata store + SHA-256 deduplication
  version_comparator.py     # Two-pass clause-level version diff comparator
  conflict_detector.py      # Hierarchy, batch, and circular conflict warnings
  llm_engine.py             # Google Gemini SDK wrapper with per-key-hash model caching
data/
  christ_handbook_data.py   # Default seed data (Student Handbook 2025-26)
scripts/
  benchmark.py              # Local latency & memory benchmark
```

## Local Setup
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set your `GEMINI_API_KEY`:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
   DATABASE_PATH=database/regulations_metadata.db
   ```
3. Run the app:
   ```bash
   streamlit run app.py
   ```
   Open `http://localhost:8501`.

4. Optional benchmark:
   ```bash
   python scripts/benchmark.py
   ```

## Deploying to Streamlit Community Cloud
1. Push this repository to **GitHub** (verify `.env`, `.streamlit/secrets.toml`, `database/*.db`, and `faiss_index/` are ignored by `.gitignore`).
2. Go to https://share.streamlit.io → **New app**.
3. Select your repository, branch, and main file path: `app.py`.
4. Under **Advanced settings → Secrets**, paste the contents of `.streamlit/secrets.toml.example` with your real `GEMINI_API_KEY`.
5. Click **Deploy**. Streamlit Community Cloud will install `requirements.txt` and serve the app on a public HTTPS URL.

### Important Note on Persistent Storage
Streamlit Community Cloud uses **ephemeral local disk storage**. When the app restarts or redeploys:
- The default seeded handbook data (`data/christ_handbook_data.py`) is automatically re-indexed.
- **User-uploaded PDFs, updated SQLite rows, and rebuilt FAISS indices will not persist across restarts.**

For durable production uploads, pair this app with external storage (e.g., Supabase/Postgres + S3/Cloudflare R2 or Hugging Face Datasets) in a future phase.
