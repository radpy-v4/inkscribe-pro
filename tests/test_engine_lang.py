"""Tests for dynamic Windows Ink recognizer language list."""

from src.engine import SUPPORTED_RECOGNITION_LANGUAGES, tanima_dili_seceneklerini_olustur


def test_dynamic_recognizers_replace_static_list():
    installed = [
        "Microsoft English (US) Handwriting Recognizer",
        "Microsoft Turkish Handwriting Recognizer",
        "Microsoft English (US) Handwriting Recognizer",  # duplicate
    ]
    options, is_dynamic = tanima_dili_seceneklerini_olustur(installed)
    assert is_dynamic is True
    assert options == [
        (None, "auto"),
        ("Microsoft English (US) Handwriting Recognizer", "Microsoft English (US) Handwriting Recognizer"),
        ("Microsoft Turkish Handwriting Recognizer", "Microsoft Turkish Handwriting Recognizer"),
    ]


def test_empty_recognizers_falls_back_to_static_list():
    options, is_dynamic = tanima_dili_seceneklerini_olustur([])
    assert is_dynamic is False
    assert options[0] == (None, "auto")
    assert len(options) == len(SUPPORTED_RECOGNITION_LANGUAGES)
