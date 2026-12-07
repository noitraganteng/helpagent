"""Persistent custom screen prompts and standing instructions."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass

from app.core.settings import SettingsService

PROMPTS_KEY = "screen_prompts"
ACTIVE_PROMPT_KEY = "active_prompt_id"
STANDING_INSTRUCTIONS_KEY = "standing_instructions"


@dataclass(frozen=True)
class ScreenPrompt:
    id: str
    title: str
    instruction: str
    shortcut: str = ""
    icon: str = "eye"

    @property
    def short_label(self) -> str:
        known = {
            "solve": "Solve",
            "explain": "Explain",
            "debug": "Fix error",
            "summarize": "Summarize",
        }
        if self.id in known and self.title in {p.title for p in DEFAULT_PROMPTS}:
            return known[self.id]
        words = self.title.split()
        if len(self.title) <= 14 or not words:
            return self.title
        first = words[0]
        if len(words) >= 2 and words[1].lower() not in {
            "what's",
            "whats",
            "this",
            "that",
            "the",
            "my",
            "key",
            "a",
            "an",
            "to",
        }:
            candidate = f"{first} {words[1]}"
            if len(candidate) <= 16:
                return candidate
        return first[:16]


DEFAULT_PROMPTS: tuple[ScreenPrompt, ...] = (
    ScreenPrompt(
        id="solve",
        title="Solve what's on my screen",
        instruction=(
            "Analyze the problem, question, or task shown on screen. "
            "Show concise, clear reasoning and end with the direct final answer."
        ),
        shortcut="Ctrl+Shift+Space",
        icon="eye",
    ),
    ScreenPrompt(
        id="explain",
        title="Explain this simply",
        instruction=(
            "Explain the concept, passage, diagram, or UI shown on screen in clear, "
            "plain language. Use short bullet points where helpful."
        ),
        shortcut="Ctrl+Shift+E",
        icon="spark",
    ),
    ScreenPrompt(
        id="debug",
        title="Fix this error or code",
        instruction=(
            "Identify the root cause of the error, warning, or bug shown on screen "
            "and provide the cleanest working fix with a brief explanation."
        ),
        shortcut="Ctrl+Shift+D",
        icon="bolt",
    ),
    ScreenPrompt(
        id="summarize",
        title="Summarize key points",
        instruction=(
            "Distill the content shown on screen into the most important takeaways "
            "using brief, scannable bullet points."
        ),
        shortcut="Ctrl+Shift+U",
        icon="list",
    ),
)

STANDING_TEMPLATES: tuple[tuple[str, str], ...] = (
    ("Concise", "Keep answers direct and concise — under 4 sentences unless code is needed."),
    ("Step-by-step", "Always show numbered step-by-step reasoning before the final answer."),
    ("Code first", "Lead with the minimal runnable code block, then briefly explain why."),
    ("Plain English", "Avoid jargon and explain concepts at an intuitive beginner level."),
)

_MODIFIER_ORDER = ("Ctrl", "Alt", "Shift", "Win")
_MODIFIER_ALIASES = {
    "ctrl": "Ctrl",
    "control": "Ctrl",
    "alt": "Alt",
    "option": "Alt",
    "shift": "Shift",
    "win": "Win",
    "meta": "Win",
    "super": "Win",
    "cmd": "Win",
}
_SPECIAL_KEYS = {
    "space": "Space",
    "enter": "Enter",
    "return": "Enter",
    "tab": "Tab",
    "esc": "Esc",
    "escape": "Esc",
    "backspace": "Backspace",
    "delete": "Delete",
    "del": "Delete",
    "insert": "Insert",
    "home": "Home",
    "end": "End",
    "pageup": "PageUp",
    "pgup": "PageUp",
    "pagedown": "PageDown",
    "pgdn": "PageDown",
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
}


def normalize_shortcut(raw: str) -> str:
    """Normalize a hotkey string like 'shift+ctrl+space' -> 'Ctrl+Shift+Space'."""
    text = (raw or "").strip()
    if not text:
        return ""
    tokens = [part.strip() for part in re.split(r"[+\s]+", text) if part.strip()]
    modifiers: set[str] = set()
    key = ""
    for token in tokens:
        lower = token.lower()
        if lower in _MODIFIER_ALIASES:
            modifiers.add(_MODIFIER_ALIASES[lower])
        elif lower in _SPECIAL_KEYS:
            key = _SPECIAL_KEYS[lower]
        elif re.fullmatch(r"f([1-9]|1[0-2])", lower):
            key = lower.upper()
        elif len(token) == 1 and token.isalnum():
            key = token.upper()
        else:
            key = token.title()
    if not key:
        return ""
    ordered = [mod for mod in _MODIFIER_ORDER if mod in modifiers]
    return "+".join([*ordered, key])


def shortcut_tokens(shortcut: str) -> list[str]:
    """Return display keycap tokens for a shortcut string."""
    normalized = normalize_shortcut(shortcut)
    return normalized.split("+") if normalized else []


def load_prompts(settings: SettingsService) -> list[ScreenPrompt]:
    """Load saved screen prompts, falling back to DEFAULT_PROMPTS."""
    raw = settings.get(PROMPTS_KEY, "").strip()
    if not raw:
        return list(DEFAULT_PROMPTS)
    try:
        parsed = json.loads(raw)
    except ValueError:
        return list(DEFAULT_PROMPTS)
    if not isinstance(parsed, list):
        return list(DEFAULT_PROMPTS)

    items: list[ScreenPrompt] = []
    seen: set[str] = set()
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        title = str(entry.get("title") or "").strip()
        instruction = str(entry.get("instruction") or "").strip()
        if not title:
            continue
        pid = str(entry.get("id") or "").strip() or uuid.uuid4().hex[:8]
        if pid in seen:
            pid = f"{pid}-{len(items)}"
        seen.add(pid)
        icon = str(entry.get("icon") or "eye").strip() or "eye"
        shortcut = normalize_shortcut(str(entry.get("shortcut") or ""))
        items.append(
            ScreenPrompt(
                id=pid,
                title=title[:80],
                instruction=instruction[:2000],
                shortcut=shortcut,
                icon=icon,
            )
        )
    return items or list(DEFAULT_PROMPTS)


def save_prompts(settings: SettingsService, prompts: list[ScreenPrompt]) -> None:
    payload = [asdict(prompt) for prompt in prompts]
    settings.set(PROMPTS_KEY, json.dumps(payload, ensure_ascii=False))


def reset_prompts(settings: SettingsService) -> list[ScreenPrompt]:
    defaults = list(DEFAULT_PROMPTS)
    save_prompts(settings, defaults)
    settings.set(ACTIVE_PROMPT_KEY, defaults[0].id)
    return defaults


def get_active_prompt(settings: SettingsService) -> ScreenPrompt:
    prompts = load_prompts(settings)
    active_id = settings.get(ACTIVE_PROMPT_KEY, "solve").strip()
    for prompt in prompts:
        if prompt.id == active_id:
            return prompt
    return prompts[0]


def set_active_prompt_id(settings: SettingsService, prompt_id: str) -> None:
    settings.set(ACTIVE_PROMPT_KEY, (prompt_id or "").strip() or "solve")


def new_prompt_id() -> str:
    return f"p_{uuid.uuid4().hex[:8]}"


def get_standing_instructions(settings: SettingsService) -> str:
    return settings.get(STANDING_INSTRUCTIONS_KEY, "").strip()


def set_standing_instructions(settings: SettingsService, text: str) -> None:
    settings.set(STANDING_INSTRUCTIONS_KEY, (text or "").strip())


def compose_screen_context(
    captured_text: str,
    prompt: ScreenPrompt | None = None,
    standing_instructions: str = "",
) -> str:
    """Build the model-facing user text combining prompt, rules, and captured OCR text."""
    parts: list[str] = []
    if prompt and prompt.instruction.strip():
        parts.append(f"Task ({prompt.title}): {prompt.instruction.strip()}")
    standing = (standing_instructions or "").strip()
    if standing:
        parts.append(f"Standing instructions: {standing}")
    cleaned = (captured_text or "").strip()
    if parts and cleaned:
        parts.append(f"<<<SCREEN_CAPTURE\n{cleaned}\nSCREEN_CAPTURE>>>")
        return "\n\n".join(parts)
    if parts:
        return "\n\n".join(parts)
    return cleaned
