# HelpAgent

A private desktop AI screen companion and chat assistant. Trigger one global shortcut to capture
your screen, run a custom prompt via local OCR or AI Vision, and stream the answer straight into a
floating glassmorphic overlay — without switching windows or copy-pasting.

Conversations, custom prompts, and standing instructions are stored locally. Works with OpenAI,
OpenRouter, Groq, Google Gemini, DeepSeek, Mistral, local Ollama, or any OpenAI-compatible
endpoint.

## What it does

- **Private floating overlay & standby pill**: stays always on top without appearing in Alt+Tab or
  stealing focus. Collapses to a compact floating standby pill (`Esc` or `—`). On Windows 10/11,
  uses `SetWindowDisplayAffinity` (`WDA_EXCLUDEFROMCAPTURE`) so only you see the overlay during
  screen sharing or recordings (toggleable live from the overlay footer or Settings).
- **One-shortcut screen capture**: press `Ctrl+Shift+Space` from any app to capture the full screen
  (with a brief sweeping cyan scan beam) or `Ctrl+Shift+S` to drag-select a region. Toggle the
  overlay anytime with `Ctrl+Shift+H`.
- **Dual analysis engines**:
  - **Local OCR** (default): fast on-device RapidOCR text extraction — screenshots stay local and
    work with every text model.
  - **AI Vision**: sends an in-memory JPEG frame directly to multimodal models (GPT-4o, Gemini,
    Claude, etc.) for math formulas, charts, diagrams, and UI errors.
- **Custom prompts & standing instructions**: bind global keyboard shortcuts to reusable prompts
  (`Solve what's on my screen`, `Explain this simply`, `Fix this error or code`, `Summarize key
  points`, plus your own) and save standing rules that ride along automatically with every capture.
- **Follow-up chat everywhere**: ask follow-up questions directly inside the floating overlay or in
  the main Chat workspace, sharing the same conversation context. Supports Markdown, code blocks,
  streaming stop/retry, and local document attachments (PDF, DOCX, TXT, Markdown, code files).
- **Library**: review any previously saved question sets and scores stored locally on this device.
- **Multi-provider support**: OpenAI, OpenRouter, Groq, Google Gemini, DeepSeek, Mistral, local
  Ollama, or any custom `/chat/completions` endpoint. Each provider stores its own API key, model,
  and base URL.

## Requirements

- Windows 10/11 (global hotkeys and capture exclusion use documented Win32 APIs; core chat/overlay
  also runs on macOS/Linux)
- Python 3.10+
- An API key for one supported provider, or a local Ollama install
- Bundled RapidOCR + ONNX Runtime packages (`requirements.txt`) for local OCR mode

## Setup

```powershell
cd helpagent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## First run

1. Open **Settings** (`Ctrl+4`) and choose an **AI provider**.
2. Paste that provider's API key and choose **Save key** (Ollama needs no key).
3. Pick a model or click **Load models**, then click **Test connection**.
4. Configure your preferred capture mode (**Instant full screen** or **Drag region**), analysis
   engine (**Local OCR** or **AI Vision**), and global shortcuts.
5. Open **Prompts** (`Ctrl+2`) to customize prompt shortcuts and standing instructions, then press
   `Ctrl+Shift+Space` or click **Launch overlay**.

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
| Custom endpoint | any `/chat/completions` service | `HELPAGENT_API_KEY` (optional) |

## Keyboard shortcuts

- **Global (Windows)**:
  - `Ctrl+Shift+Space` — Capture screen with active prompt
  - `Ctrl+Shift+S` — Drag-select a screen region
  - `Ctrl+Shift+H` — Show or hide floating overlay
  - `Ctrl+Shift+E` / `Ctrl+Shift+D` / `Ctrl+Shift+U` — Default Explain / Fix error / Summarize prompts
- **In-app**:
  - `Ctrl+1` Chat · `Ctrl+2` Prompts · `Ctrl+3` Library · `Ctrl+4` Settings
  - `Ctrl+Shift+N` New chat · `Ctrl+Shift+W` Hide to system tray · `Ctrl+S` Save edits · `Esc` Collapse overlay to standby pill
  - In chat: `Enter` sends, `Shift+Enter` adds a new line
- **System tray**:
  - Clicking **×** hides HelpAgent to the system tray by default (configurable in **Settings**, alongside optional hide-on-minimize). You can also click the tray icon button in the top bar or press `Ctrl+Shift+W`.
  - Launch directly into the tray with `python main.py --tray` (or `HelpAgent.exe --tray`).
  - Left-click the tray icon to restore the window, middle-click to toggle the overlay, or right-click for quick actions and **Quit HelpAgent**.

## Privacy & storage

- Local SQLite database: `%LOCALAPPDATA%\HelpAgent\helpagent.db` (if upgrading from an older
  `QuizAI` install, the existing database and saved credential-store keys are carried over
  automatically).
- Provider API keys are stored in the OS credential store (Windows Credential Manager), never in
  the database or logs; logs redact `sk-...` tokens.
- In **Local OCR** mode, captures are OCR'd on device and discarded immediately. In **AI Vision**
  mode, the single captured frame is sent to your configured provider and never persisted to disk.

## Testing

```powershell
pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
```

## Packaging (optional)

```powershell
pip install pyinstaller
pyinstaller helpagent.spec
.\dist\HelpAgent.exe
```
