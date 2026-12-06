"""On-device OCR and question detection for screen captures."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass


class OcrError(Exception):
    """Screen text could not be recognized, with a message for the user."""


@dataclass(frozen=True)
class OcrResult:
    text: str
    lines: int
    confidence: float


_engine = None
_engine_lock = threading.Lock()

_OPTION_PREFIX = re.compile(r"^\s*(?:\(?[A-Ha-h]\)?[.)]|[-•*])\s+\S")
_NUMBERED = re.compile(r"^\s*(?:Q(?:uestion)?\s*)?\d{1,3}\s*[.)]\s+\S", re.IGNORECASE)
_NOISE = re.compile(
    r"^(?:submit|next|back|previous|skip|finish|save|cancel|continue|start|"
    r"time remaining|time left|points?|score|page \d+|question \d+\s*(?:of|/)\s*\d+)",
    re.IGNORECASE,
)

MAX_QUESTION_LINES = 16
MAX_FALLBACK_CHARS = 2000


def _get_engine():
    global _engine
    with _engine_lock:
        if _engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
            except ImportError:
                raise OcrError(
                    "Screen OCR needs the rapidocr-onnxruntime package. "
                    "Install it with: pip install rapidocr-onnxruntime"
                ) from None
            _engine = RapidOCR()
    return _engine


def recognize_image(path: str) -> OcrResult:
    """Run the local OCR engine on an image file."""
    engine = _get_engine()
    try:
        result, _elapsed = engine(str(path))
    except Exception as exc:  # noqa: BLE001 - surface engine failures
        raise OcrError(f"Screen OCR failed: {exc}") from None

    items: list[tuple[float, float, str, float]] = []
    for item in result or []:
        try:
            box, text, score = item
            text = str(text).strip()
            if not text:
                continue
            ys = [float(point[1]) for point in box]
            xs = [float(point[0]) for point in box]
            items.append((min(ys), min(xs), text, float(score)))
        except (TypeError, ValueError, IndexError):
            continue

    # Reading order: group boxes that sit on the same visual line, then left to right.
    items.sort(key=lambda entry: (round(entry[0] / 12), entry[1]))
    lines = [entry[2] for entry in items]
    confidence = (
        sum(entry[3] for entry in items) / len(items) if items else 0.0
    )
    return OcrResult("\n".join(lines), len(lines), confidence)


def _is_question_start(line: str) -> bool:
    stripped = line.strip()
    if len(stripped) < 8:
        return False
    if stripped.endswith("?"):
        return True
    if _OPTION_PREFIX.match(stripped):
        return False
    return bool(_NUMBERED.match(stripped) and len(stripped) >= 18)


def detect_question(text: str) -> str:
    """Pick the most question-like block out of OCR text, dropping UI chrome."""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""

    start = next(
        (index for index, line in enumerate(lines) if _is_question_start(line)),
        None,
    )
    if start is None:
        return _fallback(lines)

    block = [lines[start]]
    option_seen = bool(_OPTION_PREFIX.match(lines[start]))
    for line in lines[start + 1 :]:
        if len(block) >= MAX_QUESTION_LINES:
            break
        if _NOISE.match(line):
            break
        if _OPTION_PREFIX.match(line):
            option_seen = True
        if (
            len(block) >= 2
            and _is_question_start(line)
            and (line.endswith("?") or (option_seen and _NUMBERED.match(line)))
        ):
            break
        block.append(line)

    return "\n".join(block).strip()


def _fallback(lines: list[str]) -> str:
    return "\n".join(lines[:24])[:MAX_FALLBACK_CHARS].rstrip()
