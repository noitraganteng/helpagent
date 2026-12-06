# QuizAI

A desktop AI assistant and quiz studio. Chat with any supported model about anything, or turn a
topic into an editable quiz. Conversations, quizzes and attempts are stored locally. Works with
OpenAI, OpenRouter, Groq, Google Gemini, DeepSeek, Mistral, local Ollama, or any
OpenAI-compatible endpoint.

![Chat](docs/screenshots/chat.png)

## What it does

- **Chat** with a general-purpose assistant: questions, explanations, code, writing, planning
  and follow-ups. Responses stream in, render Markdown and code blocks, and can be stopped.
- **Attach documents**: add a PDF, DOCX, TXT, Markdown or code file and ask about it. Text is
  extracted on this device, shown as a chip, and included as untrusted context for follow-ups.
- **Read the screen**: a floating overlay captures a region, OCRs it locally, sends the question,
  and streams the answer back into the panel. It stays on top and can be resized.
- **Keep conversations**: create, rename, reopen and delete chats. Each conversation keeps its
  own context, and history is stored locally.
- **Generate** a multiple-choice / true-false quiz from any topic, with a chosen difficulty and
  question count. Long topics and extra instructions are supported.
- **Review before saving.** AI output is checked locally: malformed questions, missing answer
  keys, duplicate prompts and broken options are dropped and reported, so a bad item cannot
  break a quiz.
- **Edit** the title, description, questions, options, answer keys and explanations. Reorder,
  duplicate and delete questions.
- **Take** the quiz one question at a time with progress, previous/next navigation and a
  confirmation before submitting unanswered questions.
- **Review results** with a score ring, correct/incorrect/skipped breakdown, time taken and the
  explanation for every question.
- **Keep history**: saved quizzes and completed attempts, stored in SQLite on this machine.
- **Choose your provider**: OpenAI, OpenRouter, Groq, Google Gemini, DeepSeek, Mistral, local
  Ollama, or a custom OpenAI-compatible endpoint. Each provider keeps its own API key, model and
  base URL.
- **Configure** generation defaults, fetch the provider's model list, and test the connection.

| Generator | Editor |
| --- | --- |
| ![Generator](docs/screenshots/generator.png) | ![Editor](docs/screenshots/editor.png) |

| Player | Results |
| --- | --- |
| ![Player](docs/screenshots/player.png) | ![Results](docs/screenshots/results.png) |

## Requirements

- Windows 10/11 (the app also runs on macOS/Linux, where the credential store falls back to
  `keyring`'s platform backend)
- Python 3.10+
- An API key for one supported provider, or a local Ollama install
- Screen reading uses the bundled RapidOCR + ONNX Runtime packages (installed from
  `requirements.txt`); the first capture takes a few extra seconds while the model loads

## Setup

```powershell
cd quizai
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## First run

1. Open **Settings** and choose an **AI provider**.
2. Paste that provider's API key and choose **Save key**. Ollama needs no key.
3. Pick a model. **Load models** asks the provider for its current list, or you can type any
   model name.
4. Choose **Test connection**, then open **Chat** or **Create quiz**.

Keys are stored one per provider, so switching providers never loses the other keys. The
`OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`,
`MISTRAL_API_KEY` and `QUIZAI_API_KEY` (custom) environment variables override stored keys.

### Supported providers

| Provider | Endpoint | Key env var |
| --- | --- | --- |
| OpenAI | `api.openai.com/v1` | `OPENAI_API_KEY` |
| OpenRouter | `openrouter.ai/api/v1` | `OPENROUTER_API_KEY` |
| Groq | `api.groq.com/openai/v1` | `GROQ_API_KEY` |
| Google Gemini | `generativelanguage.googleapis.com/v1beta/openai` | `GEMINI_API_KEY` |
| DeepSeek | `api.deepseek.com/v1` | `DEEPSEEK_API_KEY` |
| Mistral | `api.mistral.ai/v1` | `MISTRAL_API_KEY` |
| Ollama (local) | `localhost:11434/v1` | no key |
| Custom endpoint | any `/chat/completions` service | `QUIZAI_API_KEY` (optional) |

The custom preset works with LM Studio, vLLM, gateways and self-hosted models: set the base URL
and model, and leave the key empty if the endpoint allows unauthenticated requests.

![Settings](docs/screenshots/settings.png)

## Using it

- **Chat** — ask anything. Responses stream in; **Stop** keeps the partial answer. Copy a whole
  message or a code block. Use **Attach** for a PDF, DOCX, TXT, Markdown or code file (up to
  three files, 10 MB each, 20,000 characters per file), then ask about it. The extracted text is
  stored with the message, so follow-up questions still see the document. Use **New chat**
  (`Ctrl+Shift+N`) for a clean context; rename or delete conversations from the list
  (right-click for the same actions).
- **Read the screen** — click **Screen** (or `Ctrl+Shift+S`) to open a floating, always-on-top
  reader. Press **Capture** and drag a rectangle over the question. The reader hides itself while
  you select a region and returns afterwards. The reader and region selector are non-activating
  tool windows: they stay above other apps without stealing focus or appearing in Alt+Tab.
  Right-click cancels a region selection. The recognized
  question is sent to the current chat automatically, and the answer streams into the **Answer**
  area below the question. Press **Stop** while it is answering to keep a partial reply. The reader stays
  open for the next question. If a reply is still streaming, no API key is set, or attachments
  are pending, the text stays in the reader with a status explaining why; clear the blocker, then
  press **Send to chat**. **Copy** copies the question or answer; **Use all recognized text**
  keeps the surrounding page text. The question box is read-only by default; press **Edit text**
  to take keyboard focus and correct it (this intentionally switches focus to the overlay).
  Drag the bottom-right corner to resize the panel, and drag the
  divider to give the question or answer more room. `—` collapses the reader to a bar, `↑`
  restores it, `×` hides it (reopen from Chat).
- **Create quiz** — type a topic (and optional instructions), pick question count, difficulty
  and types, then generate. Generation runs in the background; the window stays responsive and
  the request can be cancelled.
- **Editor** — the generated draft opens unsaved. Fix anything, then **Save quiz** (or `Ctrl+S`).
  Leaving with unsaved changes prompts to save, discard or cancel.
- **History** — select a quiz to edit or take it. Select an attempt to reopen its results.
  Deleting a quiz also deletes its attempts (you are warned first).
- **Keyboard**: `Ctrl+1` Chat, `Ctrl+2` Dashboard, `Ctrl+3` Create quiz, `Ctrl+4` History,
  `Ctrl+5` Settings, `Ctrl+N` new quiz, `Ctrl+Shift+N` new chat, `Ctrl+Shift+S` read screen,
  `Ctrl+S` save, `Alt+←/→` previous/next question. In chat, `Enter` sends and `Shift+Enter`
  adds a line.

![Screen capture](docs/screenshots/screen.png)

## How it works

- Chat keeps each conversation isolated. The request contains a system prompt plus recent
  complete messages, capped at an estimated 12,000 tokens; stopped and failed replies are kept
  for review but excluded from future context. Responses stream over SSE and fall back to one
  non-streaming request if a provider rejects streaming.
- Attachments are extracted locally: pypdf for PDFs, the DOCX XML for Word files, and
  UTF-8/UTF-16/CP1252 for text. Text is capped at 20,000 characters per file and 40,000 per
  message, wrapped as untrusted reference data, and stored with the message so later turns can
  still use it. The original file is never copied or uploaded.
- Screen reading is user-initiated: the selected region is OCR'd locally with RapidOCR, a line
  heuristic picks the question block, and the temporary image is deleted. The detected question
  is sent to the current chat automatically and the streamed reply is mirrored into the overlay;
  the reader stays open until minimized or hidden and can be resized.
- AI quiz responses are requested as JSON objects and validated with Pydantic, then normalised
  into a domain draft. Invalid questions are skipped with a reason; a quiz with no usable
  questions fails with an actionable error.
- JSON mode is used where the provider supports it. If a provider rejects `response_format`,
  the client retries once without it and relies on the prompt plus a tolerant JSON parser.
- Scoring is deterministic and local. One correct option per question; unanswered and
  incorrect answers score zero.
- Attempts store a frozen snapshot of each question, the chosen answer and the correct answer,
  so old reviews stay accurate after a quiz is edited or a question is removed.
- Transient AI failures (timeouts, rate limits, 5xx) are retried with bounded backoff. Auth
  errors are not retried and explain how to fix the key.

### Project layout

```
quizai/
  main.py                 app entry point
  app/
    ai/                   provider presets, prompts, HTTP client, output validator
    chat/                 conversation context, document extraction and persistence
    core/                 config, logging, secrets, settings, wiring, errors
    database/             SQLAlchemy models, engine, repositories
    quiz/                 drafts, validation, scoring
    ui/                   theme, widgets, dialogs, main window, pages
    workers/              QThread task wrapper
  assets/                 chevron icons, app icon
  tests/                  chat, scoring, validation, repository, AI, UI smoke tests
```

## Privacy

- Quizzes, questions, attempts, conversations and messages live in
  `%LOCALAPPDATA%\QuizAI\quizai.db`.
- The API key for each provider lives in the OS credential store (Windows Credential Manager).
  Keys are never written to the database or logs; log output redacts `sk-...` patterns.
- When generating a quiz or chatting, the text you type and the relevant conversation context
  are sent to the active AI provider. Attached documents are read on this device; their extracted
  text is stored in the local database and sent with your question. The original file is not
  uploaded. Screen captures are OCR'd on this device and deleted; the recognized text is added to
  the chat and sent to the provider automatically. Nothing else leaves the machine. Scoring
  happens locally.

## Testing

```powershell
pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
```

The UI tests run with Qt's offscreen platform, so no display is needed.

## Packaging (optional)

```powershell
pip install pyinstaller
pyinstaller quizai.spec
.\dist\QuizAI.exe
```

`quizai.spec` produces a single-file portable executable and bundles the `assets` folder,
keyring backends, RapidOCR models, and only the CPU onnxruntime runtime. The custom
`hooks/hook-onnxruntime.py` keeps the unused CUDA/TensorRT providers out of the bundle. The
database is still created per user under `%LOCALAPPDATA%`. For the smallest build, put UPX
on `PATH` first; the spec compresses bundled binaries with it automatically.

## Limitations

- Chat covers the P0/P1 core: streaming, stop, Markdown, copy, history, retry of failed or
  stopped replies, and document attachments. Web search, regenerate, edit-and-resend, export
  and configurable system instructions are not included.
- Scanned PDFs and images are not OCR'd; attach a PDF with selectable text or paste the text.
- Screen reading works best on clear, high-contrast text and captures one region per click. Each
  successful capture is sent to the current chat automatically, so recapture only when you want
  to ask a new question. The reader stays above other windows until minimized or hidden; it does
  not monitor the screen continuously.
- One correct answer per question; no multi-select or free-text questions yet.
- Anthropic's native Messages API is not implemented directly. Use OpenRouter (which offers
  Claude models) or a compatible gateway as a custom endpoint.
- Model lists and endpoints are presets and can go stale; **Load models** or a custom model
  name keeps you current.
- The schema is created on first run but there are no migrations yet — a future schema change
  would need one.
- The interface is English-only.
- Attempts in progress are not resumed if the app closes mid-quiz.
