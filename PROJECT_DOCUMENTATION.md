# Kokborok-Translator: Comprehensive Project Documentation

## 1. Introduction
**Kokborok-Translator** is a modern, responsive web application specifically designed to bridge the language gap between English and indigenous languages like Kokborok (with architecture capable of expanding to Uchoi and others). 

It functions as both a lightning-fast offline dictionary and an advanced AI-powered linguistic analysis tool. By combining static, structured JSON datasets extracted from legacy dictionary PDFs with Google's Gemini API, the application provides users with immediate translations, rich contextual meanings, and example usages.

---

## 2. Tech Stack

### Frontend
*   **React 19 (via Vite)**: For building a component-based, highly reactive user interface.
*   **TypeScript**: To enforce static typing, reducing runtime errors and improving code maintainability.
*   **Tailwind CSS**: For utility-first styling, enabling rapid UI development with built-in dark mode and responsive design support.
*   **Framer Motion**: For fluid micro-animations and page transitions.
*   **Lucide React**: For clean, modern SVG icons.

### Backend / Data Ingestion
*   **Python 3**: For executing robust data extraction pipelines.
*   **pdfplumber**: For reading and extracting text from multi-column dictionary PDFs.
*   **spaCy**: For local, offline Natural Language Processing (NLP) heuristics.
*   **Regular Expressions (Regex)**: For strict pattern matching during static data extraction.

### APIs & Cloud Services
*   **Google Gemini API (`@google/genai`)**: Utilized both in the frontend for dynamic linguistic analysis and in the backend for smart data extraction.
*   **Web Speech API**: A native browser API used to capture and transcribe voice input.

### Why this specific Tech Stack?
*   **Vite over Webpack (CRA)**: Vite provides instant server starts and lightning-fast Hot Module Replacement (HMR) by leveraging native ES modules, drastically improving developer experience.
*   **Local JSON over a Database**: Dictionary data is highly read-heavy and static. Loading JSON directly into the frontend memory enables instant, zero-latency lookups (offline capabilities) and eliminates the cost and complexity of maintaining a backend database (like PostgreSQL or MongoDB).
*   **Gemini API over OpenAI/Anthropic**: Gemini Flash models offer a massive context window and exceptional speed at a highly competitive cost, making it ideal for processing large batches of PDF text during ingestion and providing rapid responses in the UI.
*   **Tailwind CSS**: Eliminates context-switching between CSS files and JS components, keeping the bundle size small and ensuring a consistent, premium design system out-of-the-box.

---

## 3. Architecture and Workflow

The application employs a **Hybrid Architecture**, running parallel processes to deliver both speed and depth.

### Architecture Diagram

```mermaid
graph LR
    subgraph Frontend
        UI["React / Vite App"]
    end
    
    subgraph External APIs
        Speech["Web Speech API"]
        Gemini["Google Gemini API"]
    end
    
    subgraph Backend & Data
        PyScript["Python Ingest Scripts"]
        PDF["Legacy PDF Dictionary"]
        JSONData[("Local JSON Data")]
    end
    
    User(("User")) -->|Text / Voice Input| UI
    UI <-->|Voice Capture| Speech
    UI <-->|Analyze Context| Gemini
    UI <-->|Fast Offline Lookup| JSONData
    
    PDF -->|Raw Text| PyScript
    PyScript -->|spaCy / Gemini Parsing| JSONData
    
    classDef default fill:#f8fafc,stroke:#cbd5e1,stroke-width:1px,color:#334155;
    classDef api fill:#e0f2fe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e;
    classDef data fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d;
    classDef app fill:#f3e8ff,stroke:#9333ea,stroke-width:2px,color:#581c87;
    classDef user fill:#ffedd5,stroke:#ea580c,stroke-width:2px,color:#7c2d12;
    
    class UI app;
    class Speech,Gemini api;
    class JSONData data;
    class User user;
```

### End-to-End Workflow:

```mermaid
sequenceDiagram
    actor U as User
    participant F as Frontend (React)
    participant J as Local JSON Data
    participant G as Gemini API

    U->>F: Enter text or voice query
    F->>F: Sanitize Input
    
    Note over F, J: Phase 1: Instant Static Lookup
    F->>J: Search dictionary array
    J-->>F: Return exact or partial matches
    F-->>U: Display Results Table
    
    Note over U, G: Phase 2: Deep Analysis (On-Demand)
    opt User clicks 'Analyze'
        U->>F: Request deep linguistic analysis
        F->>G: Send word with "expert linguist" prompt
        G-->>F: Stream grammatical context & examples
        F-->>U: Render AI Markdown Analysis
    end
```
1.  **User Input**: The user provides input via text (search bar) or voice (via the Web Speech API microphone toggle).
2.  **Input Sanitization**: The frontend cleans the text (trimming, lowercasing).
3.  **Parallel Processing Phase**:
    *   **A. Static Dictionary Lookup (Instant)**: The application iterates through the local `dictionary.json` data. It uses filtering logic to find exact matches, partial matches, or phrase matches in both English and Kokborok. Results are displayed instantaneously in a tabular format.
    *   **B. AI Analysis (On-Demand)**: If the user requests deep analysis, the input is sent to the Gemini API (`gemini-2.5-flash`). The system constructs an "expert linguist" prompt, requesting grammatical context, part of speech validation, and example sentences. The response is streamed back and rendered using `react-markdown`.
4.  **Data Extraction Pipeline (The Backend Prep)**: Before the app even runs, Python scripts (`ingest_language.py`) process legacy PDF dictionaries. They chunk the PDF into batches, extract the text, use NLP to identify word pairs, and output structured JSON.

---

## 4. All Libraries Used

**NPM Packages (Frontend)**:
*   `react` & `react-dom` (UI Foundation)
*   `@vitejs/plugin-react` & `vite` (Build tool and dev server)
*   `typescript` (Type safety)
*   `tailwindcss` (Styling)
*   `framer-motion` (UI Animations)
*   `lucide-react` (Iconography)
*   `@google/genai` (Official Google Gemini SDK)
*   `react-markdown` (Rendering markdown output from the LLM)

**Python Packages (Backend Scripts)**:
*   `pdfplumber` (PDF parsing, crucial for maintaining column layouts)
*   `spacy` (Industrial-strength NLP)
*   `google-generativeai` (Gemini API access for Python)
*   `python-dotenv` (Loading local `.env` variables)

---

## 5. How Execution and Translation are Happening

### Execution Flow:
When the user types a query in `App.tsx`, it triggers the `handleTranslate` function. This function calls `translateText()` located in `services/translator.ts`. 

### Translation Logic:
1.  **Loading Data**: The app loads `dictionary.json` via a context provider (`LanguageContext`).
2.  **Search Algorithm**: The `translateText` function performs a linear scan over the array of dictionary objects.
3.  **Matching**: It uses `.toLowerCase().includes()` and exact string matching to evaluate if the search query exists in the `english` key or the specific target language key (e.g., `kokborok`).
4.  **Rendering**: Matched objects are pushed to an array and rendered via the `<ResultTable />` component.
5.  **Voice Execution**: If the microphone is clicked, `window.webkitSpeechRecognition` initializes, captures audio, transcribes it to a string, and updates the search state, immediately triggering the translation logic above.

---

## 6. How NLP and LLMs are Working and Used

Natural Language Processing (NLP) and Large Language Models (LLMs) form the backbone of this project, operating in two distinct areas:

### Phase 1: Data Ingestion (Offline NLP)
Legacy dictionaries often exist as scanned PDFs with complex column layouts and custom, non-standard font encodings. 
*   **The LLM as a Smart Parser**: `ingest_language.py` utilizes `GeminiEngine` to read blocks of PDF text. It is given a strict prompt to act as a "dictionary data extractor". It uses its semantic understanding to identify words, pronunciations, parts of speech, and meanings, and outputs them as a clean JSON array. Crucially, it uses its vast knowledge base to "decode" scrambled fonts by looking at the context of the English word.

### Phase 2: Runtime Analysis (Online LLM)
Static dictionaries lack context.
*   **The LLM as an Expert Linguist**: In `services/aiService.ts`, when a user clicks "Analyze", the `analyzeWithAI` function calls the Gemini API. The prompt forces the LLM to adopt a persona: *"Act as an expert linguist."* It analyzes the word in real-time, providing root origins, grammatical nuances, and constructs custom example sentences that don't exist in the static JSON, enriching the user's learning experience.

---

## 7. How the `spaCy` Library is Used

`spaCy` is an open-source software library for advanced NLP in Python. In this project, it is used within the data extraction pipeline (`scripts/ingest_language.py`).

*   **Implementation**: It is initialized inside the `LocalNLPEngine` class via `spacy.load("en_core_web_sm")`.
*   **Purpose**: While the `GeminiEngine` uses cloud-based AI to extract data, the `LocalNLPEngine` acts as a lightning-fast, free, offline alternative. `spaCy` provides the foundational NLP architecture (tokenization, sentence boundary detection) to parse lines of text. 
*   **Heuristics**: Combined with Python Regular Expressions (`re.match`), `spaCy` helps the script accurately identify the boundaries between an English headword, its phonetic pronunciation `[brackets]`, its part of speech (e.g., *n., v.*), and the final translated string, efficiently stripping them into a structured JSON dictionary without making external API calls.

---

## 8. Common Interview Questions & Answers

**Q1. Why did you choose local JSON files over a traditional database like MongoDB or PostgreSQL?**
> **Answer**: The dictionary dataset is predominantly static and read-heavy. Loading a JSON file directly into the frontend memory provides instant, `O(N)` lookup times without network latency, effectively giving the app offline search capabilities. It also completely removes backend hosting costs and infrastructure complexity, making the app highly scalable for free.

**Q2. How do you handle rate limits when using the Gemini API to parse hundreds of PDF pages?**
> **Answer**: In the `ingest_language.py` script, we implemented batch processing and deliberate throttling. Instead of sending requests line-by-line, we chunk the PDF into batches (e.g., 20 pages at a time). We then utilize `time.sleep()` to enforce a delay between API calls, strictly adhering to the 15 Requests Per Minute (RPM) limits of the free tier, and wrapped the calls in a retry block to handle temporary failures.

**Q3. What is the purpose of having two different extraction engines (Local NLP vs. Gemini) in your backend script?**
> **Answer**: The Local NLP engine (using `spaCy` and Regex) is incredibly fast and free, making it ideal for well-formatted, clean text. However, older indigenous PDFs often use custom font encodings that visually scramble the text when digitally scraped. The Gemini Engine serves as a "smart fallback" that can infer the correct native script from the scrambled text and English context, ensuring high-quality data extraction when standard heuristics fail.

**Q4. Explain how voice input is handled in your React application.**
> **Answer**: We leverage the native browser `Web Speech API` (specifically `webkitSpeechRecognition`). When the user toggles the microphone, we instantiate a recognition object, set the language to English, and start listening. Once the `onresult` event fires, we extract the transcribed text from the event payload and update the React state, which automatically triggers the translation search effect.

**Q5. Why use Vite instead of Create React App (CRA)?**
> **Answer**: Vite utilizes native ES modules within the browser, meaning it doesn't need to bundle the entire application before the dev server starts. This results in near-instantaneous server startup and Hot Module Replacement (HMR). CRA uses Webpack, which bundles everything upfront, leading to much slower development cycles, especially as the app grows.

**Q6. How does your frontend parallel processing work when a user searches?**
> **Answer**: The application is designed to give the user immediate value while working on deeper analysis. The moment a user types, synchronous JavaScript instantly filters the local JSON data and renders the `ResultTable`. Simultaneously, a UI button becomes available to trigger an asynchronous `fetch` call to the Gemini API. This prevents the UI from blocking, ensuring the user gets an instant basic translation while waiting for the AI-generated deep analysis.
