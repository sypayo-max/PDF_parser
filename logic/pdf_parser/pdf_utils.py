"""Скачивание PDF и поиск диапазона страниц конкретного Приложения (А, Б, В...)."""
import re
from pathlib import Path

import pdfplumber
import requests

APPENDIX_RE = re.compile(r"^\s*ПРИЛОЖЕНИЕ\s+([А-ЯЁA-Z])\b", re.IGNORECASE | re.UNICODE)


def download_pdf(url: str, dest_dir: str = "pdfs") -> Path:
    Path(dest_dir).mkdir(exist_ok=True, parents=True)
    fname = url.split("/")[-1]
    if not fname.lower().endswith(".pdf"):
        fname += ".pdf"
    dest = Path(dest_dir) / fname
    if not dest.exists():
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return dest


def get_page_heading_letter(text: str) -> str | None:
    """Возвращает букву приложения, если первая содержательная строка страницы
    начинается с 'ПРИЛОЖЕНИЕ <буква>'."""
    if not text:
        return None
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        m = APPENDIX_RE.match(line)
        return m.group(1).upper() if m else None
    return None


def find_appendix_pages(pdf_path: Path, target_letter: str = "А") -> tuple[int, int]:
    """Возвращает (start_idx, end_idx) 0-based индексы страниц pdfplumber,
    соответствующих диапазону нужного Приложения (end_idx не включается)."""
    start_idx = None
    end_idx = None

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            letter = get_page_heading_letter(text)
            if letter is None:
                continue
            if start_idx is None and letter == target_letter:
                start_idx = i
                continue
            if start_idx is not None and letter != target_letter:
                end_idx = i
                break

    if start_idx is None:
        raise ValueError(f"Не найден заголовок 'ПРИЛОЖЕНИЕ {target_letter}' как начало страницы")
    if end_idx is None:
        end_idx = total_pages

    return start_idx, end_idx