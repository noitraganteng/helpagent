"""Question detection and on-device OCR for screen captures."""

from __future__ import annotations

import pytest

from app.core.screen_reader import detect_question, recognize_image


def test_detects_question_and_options_and_drops_ui_chrome():
    text = (
        "Some website header\n"
        "Time remaining 12:30\n"
        "What is the capital of France?\n"
        "A. Paris\n"
        "B. Rome\n"
        "C. Madrid\n"
        "D. Berlin\n"
        "Submit"
    )
    result = detect_question(text)
    assert result.startswith("What is the capital of France?")
    assert "A. Paris" in result
    assert "D. Berlin" in result
    assert "Submit" not in result
    assert "Time remaining" not in result


def test_detects_a_numbered_question():
    result = detect_question(
        "Quiz 1\n1. Which gas do plants absorb from the air?\nA. Oxygen\nB. Carbon dioxide"
    )
    assert result.startswith("1. Which gas do plants absorb")
    assert "B. Carbon dioxide" in result


def test_no_question_returns_the_recognized_text():
    text = "Header\nJust some notes\nSecond line"
    assert detect_question(text) == text


def test_option_lines_do_not_start_a_question_block():
    text = "A. Paris\nB. Rome"
    assert detect_question(text) == text


def test_options_without_spaces_are_still_grouped_with_the_question():
    text = "Which one is correct?\nA.Paris\nB.Rome\nC.Madrid"
    assert detect_question(text) == text


def test_stops_before_the_next_question():
    text = "What is 2 + 2?\nA. 3\nB. 4\n2. What is 3 + 3?\nA. 5\nB. 6"
    result = detect_question(text)
    assert "What is 2 + 2?" in result
    assert "B. 4" in result
    assert "3 + 3" not in result


def test_empty_text():
    assert detect_question("") == ""


def test_recognize_image(tmp_path):
    pytest.importorskip("rapidocr_onnxruntime")
    from PIL import Image, ImageDraw, ImageFont

    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 38)
    except OSError:
        pytest.skip("Segoe UI is not available for the OCR fixture")

    image = Image.new("RGB", (900, 150), "white")
    draw = ImageDraw.Draw(image)
    draw.text((20, 40), "What is the capital of France?", fill="black", font=font)
    path = tmp_path / "screen.png"
    image.save(path)

    result = recognize_image(path)
    assert "capital" in result.text.lower()
    assert "France" in result.text
    assert result.lines >= 1
    assert 0 < result.confidence <= 1
