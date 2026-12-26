import json
import pytest
from unittest.mock import patch, MagicMock
from app import clean_vacancy_for_ai
from app import score_vacancy

# Импортируем функции из app.py
from app import (
    compress_vacancy,
    compress_profile,
)


# ---------- Тесты чистых функций (без моков) ----------

def test_compress_vacancy_removes_water():
    raw = (
        "Мы предлагаем отличные условия!\n"
        "Требования: Python, FastAPI.\n"
        "Бенефиты: ДМС, оплата обучения.\n"
        "Контакты: hr@example.com\n"
        "https://example.com/vacancy\n"
    )
    out = compress_vacancy(raw)
    assert "Мы предлагаем" not in out
    assert "Бенефиты" not in out
    assert "hr@example.com" not in out
    assert "https://example.com" not in out
    assert "Python" in out
    assert "FastAPI" in out


def test_compress_vacancy_truncates():
    long_text = "слово " * 500
    out = compress_vacancy(long_text, max_chars=100)
    assert len(out) <= 101  # +1 на «…»


def test_compress_profile_dedup():
    raw = "Python\nPython\nFastAPI\nSQL\nSQL\n"
    out = compress_profile(raw)
    lines = out.splitlines()
    assert lines.count("Python") == 1
    assert lines.count("SQL") == 1

def test_clean_vacancy_removes_water():
    raw = (
        "Python-разработчик\n"
        "Требования: Python, FastAPI, SQL.\n"
        "Мы предлагаем: ДМС, обучение.\n"
        "Зарплата: от 100 000 ₽.\n"
        "Контакты: hr@example.com\n"
        "https://example.com\n"
    )
    out = clean_vacancy_for_ai(raw)
    assert "Python" in out
    assert "FastAPI" in out
    assert "Мы предлагаем" not in out
    assert "Зарплата" in out          # зарплата — суть, должна остаться
    assert "hr@example.com" not in out
    assert "https://example.com" not in out


def test_clean_vacancy_truncates():
    long_text = "требование " * 500
    out = clean_vacancy_for_ai(long_text, max_chars=100)
    assert len(out) <= 101

from app import score_vacancy

def test_score_vacancy_apply():
    res = score_vacancy(
        "Python-разработчик, FastAPI, SQL, Docker, удалённо, от 100 000 ₽",
        "Python, FastAPI, SQL, Docker, ищу удалённо",
    )
    assert res["score"] >= 70
    assert res["tier"] == "A"


def test_score_vacancy_senior_skip():
    res = score_vacancy("Senior Python-разработчик, офис", "Python, junior")
    assert res["score"] <= 35
    assert res["tier"] == "C"