"""On-device OCR and question detection for screen captures."""

from __future__ import annotations

import contextlib
import os
import re
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

import yaml


class OcrError(Exception):
    """Screen text could not be recognized, with a message for the user."""


@dataclass(frozen=True)
class OcrResult:
    text: str
    lines: int
    confidence: float


_engine = None
_engine_lock = threading.Lock()

# The text detector is the expensive stage. Most screen crops are readable at
# the fast setting; difficult crops get a second, higher-resolution pass.
_FAST_DET_LIMIT = 480
_FAST_MAX_SIDE = 2000
_RETRY_DET_LIMIT = 800
_RETRY_MAX_SIDE = 3200
_MIN_CONFIDENCE = 0.68

_OPTION_PREFIX = re.compile(r"^\s*(?:\(?[A-Ha-h]\)?[.):]|[-–—*])\s*\S")
_NUMBERED = re.compile(r"^\s*(?:Q(?:uestion)?\s*)?\d{1,3}\s*[.)]\s*\S", re.IGNORECASE)
_NOISE = re.compile(
    r"^(?:submit|next|back|previous|skip|finish|save|cancel|continue|start|"
    r"time remaining|time left|points?|score|page \d+|question \d+\s*(?:of|/)\s*\d+)",
    re.IGNORECASE,
)

MAX_QUESTION_LINES = 16
MAX_FALLBACK_CHARS = 2000


def _tuned_config_path() -> str:
    """Write a rapidocr config that avoids oversubscribing the OCR models.

    onnxruntime defaults to every logical CPU. For these small models that
    causes heavy thread contention and made a screen read take several
    seconds. Four workers is markedly faster on both 4-core and 20-thread
    machines; the setting is capped to the reported CPU count.
    """
    import rapidocr_onnxruntime

    default_path = Path(rapidocr_onnxruntime.__file__).parent / "config.yaml"
    config = yaml.safe_load(default_path.read_text(encoding="utf-8"))
    threads = max(1, min(4, os.cpu_count() or 1))
    for section in ("Global", "Det", "Cls", "Rec"):
        values = config.get(section)
        if values is not None:
            values["intra_op_num_threads"] = threads
            values["inter_op_num_threads"] = 1
    config["Global"]["use_cls"] = False
    config["Det"]["limit_side_len"] = _FAST_DET_LIMIT
    config["Det"]["limit_type"] = "min"

    handle, path = tempfile.mkstemp(prefix="helpagent-ocr-", suffix=".yaml")
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        yaml.safe_dump(config, stream, sort_keys=False)
    return path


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
            config_path = None
            try:
                config_path = _tuned_config_path()
                _engine = RapidOCR(config_path=config_path)
            except Exception:  # noqa: BLE001 - fall back to package defaults
                _engine = RapidOCR(use_cls=False)
            finally:
                if config_path is not None:
                    Path(config_path).unlink(missing_ok=True)
    return _engine


def warm_engine() -> None:
    """Load OCR models in advance so the first capture is not delayed."""
    with contextlib.suppress(Exception):
        _get_engine()


def _parse_result(result) -> OcrResult:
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
    confidence = sum(entry[3] for entry in items) / len(items) if items else 0.0
    return OcrResult("\n".join(lines), len(lines), confidence)


def _run_engine(engine, image, det_limit: int, max_side: int) -> OcrResult:
    engine.text_det.limit_side_len = det_limit
    engine.text_det.limit_type = "min"
    engine.max_side_len = max_side
    result, _elapsed = engine(image, use_cls=False)
    return _parse_result(result)


def _needs_retry(result: OcrResult) -> bool:
    if result.lines == 0 or len(result.text.strip()) < 12:
        return True
    if result.confidence < _MIN_CONFIDENCE:
        return True
    lines = [line.strip() for line in result.text.splitlines() if line.strip()]
    if len(lines) < 2:
        return True
    if lines[0] and lines[0][0].islower():
        return True
    question = detect_question(result.text)
    if not question:
        return True
    return bool(_OPTION_PREFIX.match(question.splitlines()[0]))


def _quality(result: OcrResult) -> float:
    return len(result.text) + result.lines * 6 + result.confidence * 15


def _recognize(engine, image) -> OcrResult:
    fast = _run_engine(engine, image, _FAST_DET_LIMIT, _FAST_MAX_SIDE)
    if not _needs_retry(fast):
        return fast
    try:
        detailed = _run_engine(engine, image, _RETRY_DET_LIMIT, _RETRY_MAX_SIDE)
    except Exception:  # noqa: BLE001 - keep the successful fast read
        return fast
    return detailed if _quality(detailed) > _quality(fast) else fast


def recognize_array(image) -> OcrResult:
    """Run OCR on an in-memory BGR numpy image."""
    engine = _get_engine()
    try:
        return _recognize(engine, image)
    except Exception as exc:  # noqa: BLE001 - surface engine failures
        raise OcrError(f"Screen OCR failed: {exc}") from None


def recognize_image(path: str) -> OcrResult:
    """Run OCR on an image file."""
    engine = _get_engine()
    try:
        return _recognize(engine, str(path))
    except Exception as exc:  # noqa: BLE001 - surface engine failures
        raise OcrError(f"Screen OCR failed: {exc}") from None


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
