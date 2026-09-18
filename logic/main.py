from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RawEntry:
    code: str
    description: str
    top: float


def get_words(page):
    return page.extract_words(use_text_flow=False, keep_blank_chars=False, extra_attrs=["size"])


def cluster_lines(words, y_tol=2.5):
    """Группирует слова в визуальные строки по координате 'top'."""
    lines = {}
    for w in words:
        key = round(w["top"] / y_tol) * y_tol
        lines.setdefault(key, []).append(w)
    return [sorted(lines[t], key=lambda w: w["x0"]) for t in sorted(lines)]


def detect_columns(header_line_words, markers=("CDR", "CGR")):
    """
    Определяет x-границы колонок 'Код' / 'Описание' / маркерные колонки (CDR/CGR),
    ориентируясь на положение известных заголовков в шапке таблицы/категории.
    """
    marker_x = [w["x0"] for w in header_line_words if w["text"] in markers]
    code_x_max = None
    for w in header_line_words:
        if w["text"].strip().lower() == "код":
            code_x_max = w["x1"] + 15  # небольшой запас
            break
    desc_x_max = min(marker_x) - 5 if marker_x else 10_000
    return code_x_max or 60, desc_x_max


def extract_category_block(lines, code_x_max, desc_x_max) -> list[RawEntry]:
    """
    Проходит по строкам одной категории (между заголовком 'Код'|Категория
    и следующим заголовком 'Код'|...), реконструируя логические записи:
    новая запись начинается, когда в левой колонке (код) появляется непустой текст;
    последующие строки без кода — это продолжение описания (перенос строки).
    """
    entries: list[RawEntry] = []
    current: Optional[RawEntry] = None

    for line in lines:
        code_words = [w for w in line if w["x0"] < code_x_max]
        desc_words = [w for w in line if code_x_max <= w["x0"] < desc_x_max]
        code_text = " ".join(w["text"] for w in code_words).strip()
        desc_text = " ".join(w["text"] for w in desc_words).strip()

        if code_text:
            if current:
                entries.append(current)
            current = RawEntry(code=code_text, description=desc_text, top=line[0]["top"])
        elif current and desc_text:
            current.description += " " + desc_text

    if current:
        entries.append(current)
    return entries


def find_category_headers(all_lines, code_x_max):
    """
    Находит строки-заголовки категорий: это строки, где первая колонка (X < code_x_max)
    содержит именно слово 'Код' (регистр не важен), а не код опции.
    Возвращает список (index_в_all_lines, label_текст_категории).
    """
    headers = []
    for idx, line in enumerate(all_lines):
        code_words = [w for w in line if w["x0"] < code_x_max]
        rest_words = [w for w in line if w["x0"] >= code_x_max]
        code_text = " ".join(w["text"] for w in code_words).strip().lower()
        if code_text == "код":
            label = " ".join(w["text"] for w in rest_words).strip()
            headers.append((idx, label))
    return headers


def parse_page_categories(page) -> dict[str, list[RawEntry]]:
    words = get_words(page)
    lines = cluster_lines(words)

    # первичная грубая оценка code_x_max по самой первой строке-заголовку "Код"
    code_x_max_guess = 70
    for line in lines:
        if any(w["text"].strip().lower() == "код" for w in line):
            code_x_max_guess, _ = detect_columns(line)
            break

    headers = find_category_headers(lines, code_x_max_guess)
    result = {}
    for i, (start_idx, label) in enumerate(headers):
        end_idx = headers[i + 1][0] if i + 1 < len(headers) else len(lines)
        header_line = lines[start_idx]
        code_x_max, desc_x_max = detect_columns(header_line)
        block_lines = lines[start_idx + 1:end_idx]
        entries = extract_category_block(block_lines, code_x_max, desc_x_max)
        result.setdefault(label, []).extend(entries)
    return result