# Language Expansion & Ingestion Manual

This guide explains how to add a new language to your website and ingest the data from a PDF/Word file on your own.

## Step 1: File Preparation
1. Create a folder named `ingest` in the project root if it doesn't exist.
2. Place your **PDF** or **Word (.docx)** file inside that folder.

## Step 2: Running the Ingestor (Commands)
I have created a specialized script: [ingest_language.py](./scripts/ingest_language.py). It uses AI to read the file and update your database.

**Run these commands in your terminal:**

1. Install required Python tools (only once):
```bash
pip install pdfplumber python-docx python-dotenv google-generativeai
```

2. Run the ingestor:
```bash
python scripts/ingest_language.py
```

3. Follow the terminal prompts:
   - Enter the **Language Name** (e.g., `Uchoi`).
   - Enter the **File Path** (e.g., `ingest/uchoi_data.pdf`).

---

## Step 3: Zero-Code Dynamic Discovery
The application now automatically loads all ingested languages dynamically from `public/data/languages.json`!
- The ingestor script automatically creates `public/data/<language>.json`.
- The ingestor script automatically registers your new language in `public/data/languages.json`.
- **No manual code edits are needed** to see the language in the dropdown menu or use it in the translator!

---

## Step 4: Verification
1. Run `npm run dev` to start the website (or simply refresh the page if it's already running).
2. Click the Language Selector (Globe icon in the header) and choose your newly added language from the list.
3. Try translating words to and from your new language — the dictionary will seamlessly query your new dataset!

> [!TIP]
> **Resuming Ingestion**: If a long PDF ingestion is stopped, simply re-run `python scripts/ingest_language.py`. It reads `scripts/ingest_progress.json` and resumes from the exact page where it left off.

> [!NOTE]
> **Engine Differences**:
> - **1. Local Heuristic**: Very fast, runs locally with regex. Best for standard digital text PDFs with uniform line formatting (`Word [Pronunciation], POS - Translation`).
> - **2. Gemini API Engine**: Uses Gemini AI. Ideal for PDFs with non-standard font encodings, complex dictionary layouts, or symbol-encoded scripts.

