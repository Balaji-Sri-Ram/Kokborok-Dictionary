import os
import json
import time
import re
import subprocess
import tempfile
import urllib.request
import urllib.error
import pdfplumber
try:
    import docx
except ImportError:
    docx = None
from dotenv import load_dotenv

# Resolve project root
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)

# Load API Key
load_dotenv(dotenv_path=os.path.join(PROJECT_ROOT, '.env.local'))
GENAI_API_KEY = os.getenv('VITE_GEMINI_API_KEY')

DATA_DIR = os.path.join(PROJECT_ROOT, 'public', 'data')
MANIFEST_FILE = os.path.join(DATA_DIR, 'languages.json')
PROGRESS_FILE = os.path.join(PROJECT_ROOT, 'scripts', 'ingest_progress.json')

class ExtractionEngine:
    def extract(self, text, lang_name):
        raise NotImplementedError

class LocalNLPEngine(ExtractionEngine):
    def __init__(self):
        print("  [Local] Initializing Heuristic Engine...")

    def extract(self, text, lang_name):
        entries = []
        lang_key = lang_name.lower()
        
        # Pattern 1: English [pronunciation], pos - meaning
        pat1 = re.compile(r"^\s*(?P<english>[a-zA-Z\s\-']+?)(?:\s+\d+)?\s*\[(?P<pronunciation>[^\]]*)\]\s*,\s*(?P<pos>[^-\s]+)?\s*-\s*(?P<translation>.+)$", re.I)
        # Pattern 2: English - meaning (or English : meaning)
        pat2 = re.compile(r"^\s*(?P<english>[a-zA-Z\s\-']+?)\s*[:\-–]\s*(?P<translation>.+)$", re.I)

        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            
            # Try Pattern 1
            m1 = pat1.match(line)
            if m1:
                entries.append({
                    "english": m1.group("english").strip(),
                    lang_key: m1.group("translation").strip(),
                    "pos": m1.group("pos").strip() if m1.group("pos") else "",
                    "pronunciation": m1.group("pronunciation").strip()
                })
                i += 1
                continue
                
            # Try Pattern 2
            m2 = pat2.match(line)
            if m2 and len(m2.group("english").strip().split()) <= 4:
                entries.append({
                    "english": m2.group("english").strip(),
                    lang_key: m2.group("translation").strip(),
                    "pos": "",
                    "pronunciation": ""
                })
                i += 1
                continue

            # Try Pattern 3: English headword on line i, meaning on line i+1
            if re.match(r"^[a-zA-Z\s\-']+$", line) and len(line.split()) <= 3 and i + 1 < len(lines):
                next_line = lines[i + 1]
                if not re.match(r"^[a-zA-Z\s\-']+$", next_line):
                    entries.append({
                        "english": line.strip(),
                        lang_key: next_line.strip(),
                        "pos": "",
                        "pronunciation": ""
                    })
                    i += 2
                    continue

            i += 1
        
        return entries

import sys
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except:
    pass

class GeminiEngine(ExtractionEngine):
    FALLBACK_MODELS = ['gemini-3.5-flash', 'gemini-3-flash-preview', 'gemini-3.1-flash-lite-preview', 'gemini-3.8-flash']

    def __init__(self, model_name='gemini-3.5-flash'):
        if not GENAI_API_KEY:
            raise ValueError("VITE_GEMINI_API_KEY not found in .env.local! Please add it.")
        self.model_name = model_name
        print(f"  [AI Engine] Initialized using {self.model_name} via Direct REST API.", flush=True)

    def extract(self, text, lang_name):
        lang_key = lang_name.lower()
        prompt = f"""
You are an expert bilingual dictionary data extractor.
The text below is extracted from an English to {lang_name} dictionary.

IMPORTANT INSTRUCTIONS:
1. Extract English words and their {lang_name} translations.
2. If the {lang_name} text is scrambled/encoded in a legacy non-Unicode font (such as Anu Script / Shree-Lipi ASCII glyphs), convert it into clean, accurate, proper Unicode script for {lang_name} (e.g. for Telugu use genuine తెలుగు script).
3. Ignore table of contents, preface, editorial notes, page numbers, and running headers.
4. Output ONLY a valid JSON array of objects.

JSON schema per entry:
{{
  "english": "string",
  "{lang_key}": "string (in proper {lang_name} Unicode script)",
  "pos": "part of speech (noun, verb, adj, etc.) or empty string",
  "pronunciation": "string or empty string"
}}

TEXT:
\"\"\"{text}\"\"\"
"""
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "response_mime_type": "application/json"
            }
        }

        # Try selected model first, followed by fallbacks if unavailable
        candidate_models = [self.model_name] + [m for m in self.FALLBACK_MODELS if m != self.model_name]
        
        for model in candidate_models:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GENAI_API_KEY}"
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'}
            )

            for attempt in range(2):
                try:
                    with urllib.request.urlopen(req, timeout=90) as resp:
                        resp_data = json.loads(resp.read().decode('utf-8'))
                        raw_content = resp_data['candidates'][0]['content']['parts'][0]['text']
                        cleaned = raw_content.strip()
                        if cleaned.startswith('```json'):
                            cleaned = cleaned[7:]
                        if cleaned.endswith('```'):
                            cleaned = cleaned[:-3]
                        parsed = json.loads(cleaned.strip())
                        self.model_name = model # Keep using the working model
                        return parsed
                except urllib.error.HTTPError as e:
                    err_body = e.read().decode('utf-8')
                    print(f"  [API Error on {model}] HTTP {e.code}: {err_body[:150]}", flush=True)
                    if e.code in (404, 503, 429):
                        # Switch to fallback model
                        break
                    time.sleep(3)
                except Exception as e:
                    print(f"  [Notice] Model {model} attempt {attempt + 1}: {e}", flush=True)
                    time.sleep(3)
        return []

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_progress(lang, last_page):
    progress = load_progress()
    progress[lang] = last_page
    if not os.path.exists(os.path.dirname(PROGRESS_FILE)):
        os.makedirs(os.path.dirname(PROGRESS_FILE))
    with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
        json.dump(progress, f, indent=2)

def update_manifest(lang_name, file_name):
    if not os.path.exists(MANIFEST_FILE):
        manifest = {"languages": []}
    else:
        with open(MANIFEST_FILE, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
    
    if not any(l['name'].lower() == lang_name.lower() for l in manifest['languages']):
        manifest['languages'].append({"name": lang_name.capitalize(), "file": file_name})
        with open(MANIFEST_FILE, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2)

def extract_column_aware_text(page):
    w, h = page.width, page.height
    try:
        if w > 750:  # Landscape 2-page spread (4 columns)
            cols = [
                page.crop((0, 30, w * 0.25, h - 30)),
                page.crop((w * 0.25, 30, w * 0.5, h - 30)),
                page.crop((w * 0.5, 30, w * 0.75, h - 30)),
                page.crop((w * 0.75, 30, w, h - 30))
            ]
            extracted = [c.extract_text() or "" for c in cols]
            return "\n\n".join(t for t in extracted if t.strip())
        elif w > 500:  # 2 columns
            cols = [
                page.crop((0, 30, w * 0.5, h - 30)),
                page.crop((w * 0.5, 30, w, h - 30))
            ]
            extracted = [c.extract_text() or "" for c in cols]
            return "\n\n".join(t for t in extracted if t.strip())
    except:
        pass
    return page.extract_text() or ""

def extract_docx_chunks(docx_path, batch_size=50):
    if not docx:
        raise ImportError("python-docx is not installed. Please run: pip install python-docx")
    doc = docx.Document(docx_path)
    all_lines = []

    # 1. Extract from tables (many dictionaries use tables)
    for table in doc.tables:
        for row in table.rows:
            seen_cells = []
            for cell in row.cells:
                text = cell.text.strip()
                if text and (not seen_cells or seen_cells[-1] != text):
                    seen_cells.append(text)
            if len(seen_cells) >= 2:
                all_lines.append(" - ".join(seen_cells))
            elif len(seen_cells) == 1:
                all_lines.append(seen_cells[0])

    # 2. Extract from paragraphs
    for p in doc.paragraphs:
        line = p.text.strip()
        if line:
            all_lines.append(line)

    # 3. Batch into chunks
    chunks = []
    for i in range(0, len(all_lines), batch_size):
        chunk_lines = all_lines[i:i + batch_size]
        chunks.append((i, min(i + batch_size, len(all_lines)), "\n".join(chunk_lines)))

    return chunks, len(all_lines)

def save_batch_entries(entries, lang_name, batch_index):
    if not entries:
        print("  [Warning] No dictionary entries found in this batch.", flush=True)
        save_progress(lang_name, batch_index)
        return

    target_file = f"{lang_name.lower()}.json"
    target_path = os.path.join(DATA_DIR, target_file)

    existing = []
    if os.path.exists(target_path):
        try:
            with open(target_path, 'r', encoding='utf-8') as f:
                existing = json.load(f)
        except:
            existing = []

    existing.extend(entries)
    # Deduplicate by English headword
    seen = set()
    final = []
    for e in existing:
        key = e.get('english', '').lower().strip()
        if key and key not in seen:
            final.append(e)
            seen.add(key)

    with open(target_path, 'w', encoding='utf-8') as f:
        json.dump(final, f, indent=2, ensure_ascii=False)

    update_manifest(lang_name, target_file)
    print(f"  [Success] Extracted {len(entries)} words in this batch. (Total database: {len(final)} words)", flush=True)
    save_progress(lang_name, batch_index)

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Universal Bilingual Dictionary Ingestor (PDF & Word .docx)")
    parser.add_argument("--engine", choices=['1', '2'], default=None, help="1 for Local Heuristic, 2 for Gemini AI")
    parser.add_argument("--model", default="gemini-3.5-flash", help="Gemini model name (default: gemini-3.5-flash)")
    parser.add_argument("--lang", default=None, help="Language name (e.g. Telugu)")
    parser.add_argument("--file", "--pdf", default=None, dest="file_path", help="Path to dictionary file (PDF or Word .docx)")
    parser.add_argument("--start", type=int, default=None, help="Start page / batch (1-based index)")
    parser.add_argument("--max-pages", type=int, default=None, help="Maximum pages / batches to process")
    args = parser.parse_args()

    print("=== Universal Ingestor V5.4 (PDF & Word .docx Support + Smart Extraction) ===", flush=True)

    choice = args.engine
    if not choice:
        print("1. Local Heuristic (No API Key, for clear standard text)")
        print("2. Gemini AI Engine (Recommended: converts custom fonts to real script)")
        choice = input("Select Extraction Engine (1 or 2): ").strip()
    
    if choice == '2':
        model_name = args.model if args.model else 'gemini-3.5-flash'
        if not args.engine:
            model_input = input("Enter model name [default: gemini-3.5-flash]: ").strip()
            if model_input:
                model_name = model_input
        engine = GeminiEngine(model_name)
    else:
        engine = LocalNLPEngine()
        
    lang_name = args.lang
    if not lang_name:
        lang_name = input("Enter language name (e.g., Telugu): ").strip()
    if not lang_name:
        print("Language name cannot be empty.")
        return
        
    file_path = args.file_path
    if not file_path:
        file_path = input("Enter file path (PDF or Word .docx): ").strip()
    file_path = file_path.strip('"').strip("'")
    if not os.path.exists(file_path):
        print(f"Error: File not found at '{file_path}'")
        return

    # Check for legacy .doc format
    if file_path.lower().endswith('.doc') and not file_path.lower().endswith('.docx'):
        docx_path = file_path + 'x'
        if os.path.exists(docx_path):
            print(f"  [Notice] Found modern Word file '{docx_path}'. Using it instead.", flush=True)
            file_path = docx_path
        else:
            converted = False
            try:
                print("  [Auto-Convert] Detected legacy Word .doc format. Attempting automatic conversion to .docx...", flush=True)
                vbs_code = 'Set w = CreateObject("Word.Application")\nw.Visible = False\nSet d = w.Documents.Open(WScript.Arguments(0))\nd.SaveAs2 WScript.Arguments(1), 16\nd.Close\nw.Quit\n'
                vbs_file = os.path.join(tempfile.gettempdir(), 'doc2docx.vbs')
                with open(vbs_file, 'w', encoding='utf-8') as f:
                    f.write(vbs_code)
                res = subprocess.run(['cscript', '//nologo', vbs_file, os.path.abspath(file_path), os.path.abspath(docx_path)], capture_output=True, timeout=40)
                try:
                    os.remove(vbs_file)
                except:
                    pass
                if os.path.exists(docx_path):
                    print(f"  [Success] Converted to modern Word document: '{docx_path}'", flush=True)
                    file_path = docx_path
                    converted = True
            except Exception:
                pass

            if not converted:
                print("\n" + "=" * 70)
                print("[Action Required] Legacy Word .doc format detected.")
                print("Python's docx library can only parse modern Office Open XML ('.docx') files.")
                print("\nTo fix this easily in Word:")
                print("  1. Open 'English-Kokborok Dictionary.doc' in Microsoft Word (or Google Docs).")
                print("  2. Click 'File' > 'Save As'.")
                print("  3. Select 'Word Document (*.docx)' as the type and save.")
                print(f"  4. Re-run this script with the new file: '{docx_path}'")
                print("=" * 70 + "\n")
                return

    is_docx = file_path.lower().endswith('.docx')
    is_pdf = file_path.lower().endswith('.pdf')
    if not is_docx and not is_pdf:
        print(f"\n[Error] Unsupported file format for '{file_path}'. Please provide a .docx or .pdf file.\n")
        return
    progress = load_progress()
    saved_index = progress.get(lang_name, 0)
    
    unit_name = "batch" if is_docx else "page"
    if args.start is not None:
        start_index = max(0, args.start - 1)
    else:
        start_input = input(f"Enter start {unit_name} number (1-based, press Enter for {saved_index + 1}): ").strip()
        if start_input:
            try:
                start_index = max(0, int(start_input) - 1)
            except:
                start_index = saved_index
        else:
            start_index = saved_index

    max_limit = args.max_pages
    if max_limit is None:
        max_input = input(f"Enter max {unit_name}s to process (press Enter for all): ").strip()
        if max_input:
            try:
                max_limit = int(max_input)
            except:
                pass

    try:
        if is_docx:
            # Word .docx processing
            batch_size = 30 if choice == '2' else 100
            wait_time = 3 if choice == '2' else 0
            chunks, total_lines = extract_docx_chunks(file_path, batch_size=batch_size)
            total_batches = len(chunks)
            print(f"\nProcessing Word document '{file_path}' ({total_lines} total lines, {total_batches} batches)...", flush=True)

            target_end = total_batches
            if max_limit:
                target_end = min(start_index + max_limit, total_batches)

            for b_idx in range(start_index, target_end):
                start_l, end_l, text = chunks[b_idx]
                print(f"\n[Batch] Processing Batch {b_idx + 1}/{total_batches} (Lines {start_l + 1} to {end_l})...", flush=True)

                if not text.strip():
                    print("  [Notice] Batch text was empty, skipping.")
                    save_progress(lang_name, b_idx + 1)
                    continue

                entries = engine.extract(text, lang_name)
                save_batch_entries(entries, lang_name, b_idx + 1)

                if choice == '2' and b_idx + 1 < target_end:
                    time.sleep(wait_time)

        else:
            # PDF processing
            batch_size = 1 if choice == '2' else 20
            wait_time = 3 if choice == '2' else 0

            print(f"\nProcessing PDF '{file_path}' starting from Page {start_index + 1}...", flush=True)
            with pdfplumber.open(file_path) as pdf:
                total_pages = len(pdf.pages)
                target_end = total_pages
                if max_limit:
                    target_end = min(start_index + max_limit, total_pages)
                    
                for i in range(start_index, target_end, batch_size):
                    end_p = min(i + batch_size, target_end)
                    print(f"\n[Batch] Processing Page(s) {i + 1} to {end_p} (target limit: {target_end})...", flush=True)
                    
                    text = ""
                    for p in range(i, end_p):
                        extracted = extract_column_aware_text(pdf.pages[p])
                        if extracted:
                            text += extracted + "\n\n"
                    
                    if not text.strip():
                        print("  [Notice] Page text was empty, skipping.")
                        save_progress(lang_name, end_p)
                        continue
                        
                    entries = engine.extract(text, lang_name)
                    save_batch_entries(entries, lang_name, end_p)
                    
                    if choice == '2' and end_p < target_end:
                        time.sleep(wait_time)

        print(f"\n=== Ingestion Completed for {lang_name}! ===", flush=True)
    except KeyboardInterrupt:
        print(f"\n\n[Notice] Ingestion paused by user. All extracted words for {lang_name} have been safely saved!", flush=True)

if __name__ == "__main__":
    main()
