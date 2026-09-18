"""
Парсер таблиц Приложения А.

Стратегия:
1. Извлекаем структуру таблицы (границы колонок) через find_tables с
   vertical_strategy="lines", horizontal_strategy="lines" - эти границы
   определяются корректно (подтверждено отладкой).
2. Внутри Приложения А горизонтальных линий между отдельными кодами одной
   категории нет - только между категориями. Поэтому "тело" категории
   (все коды сразу) приходит одной гигантской ячейкой.
3. Для колонки "Код" и колонки(ок) "Описание" вырезаем эту область по
   правильным (теперь известным) x-границам и заново кластеризуем слова
   по координате Y, чтобы восстановить отдельные записи код->описание.
4. Код внутри своего блока обычно расположен по центру (не у первой
   строки описания), поэтому строки описания относятся к ближайшему коду
   по серединам интервалов между соседними кодами, а не по принципу
   "код <= строка описания".
"""
import re

from models import RawEntry, CodeOption, CodePosition, ModelSpec

CATEGORY_MAP = {
    "технологическое соединение": "process_connection",
    "материал разделительной мембраны": "membrane_material",
    "материал уплотнительных колец": "sealing_ring_material",
    "заполняющая жидкость": "fill_liquid",
    "заполняющая жидкость динамической полости": "fill_liquid_dynamic",
    "крепежные детали для технологических фланцев": "flange_fasteners",
    "выходной сигнал": "output_signal",
    "версия протокола hart": "hart_version",
    "индикация": "indication",
    "для специального применения": "special_application",
    "для специального исполнения": "special_application",
    "сертификация для размещения в опасных зонах": "special_application",
    "встроенные клапанные блоки": "valve_block",
    "встроенный первичный преобразователь": "primary_converter",
    "сборка с разделительной мембраной": "remote_membrane_assembly",
    "сборка с выносной мембраной": "remote_membrane_assembly",
    "монтажные части": "mounting_parts",
    "монтажные кронштейны": "mounting_brackets",
    "гарантийный срок эксплуатации": "warranty",
    "дополнительные опции": "additional_options",
    "диапазон измерений": "measuring_range",
    "материал крепежных болтов": "bolt_material",
    "материал ниппеля": "nipple_material",
    "фланец уровня": "level_flange",
    "кольцо для промывки": "flushing_ring",
    "конструктивное исполнение": "construction_design",
    "номинальное условное давление": "nominal_pressure",
}

MARKER_TOKENS = {"CDR", "CGR", "TAR", "TGR", "L"}

TABLE_SETTINGS_STRUCT = {
    "vertical_strategy": "lines",
    "horizontal_strategy": "lines",
    "snap_tolerance": 3,
    "join_tolerance": 3,
    "edge_min_length": 3,
    "intersection_tolerance": 3,
}


def normalize_category(label: str) -> str:
    key = label.strip().lower()
    key = re.sub(r"\s*\(.*?\)\s*", " ", key)
    key = re.sub(r"\d+\)", "", key)
    key = re.sub(r"[«»\"']", "", key)
    key = re.sub(r"\s+", " ", key).strip()
    return CATEGORY_MAP.get(key, f"unknown:{label.strip()}")


def clean_cell(text) -> str:
    if text is None:
        return ""
    return re.sub(r"\s+", " ", text.replace("\n", " ")).strip()


def extract_bbox_text(page, bbox) -> str:
    if bbox is None:
        return ""
    x0, top, x1, bottom = bbox
    try:
        cropped = page.within_bbox((x0, top, x1, bottom))
    except Exception:
        return ""
    return clean_cell(cropped.extract_text() or "")


def cluster_words_by_line(words, y_tol: float = 2.5):
    if not words:
        return []
    words_sorted = sorted(words, key=lambda w: w["top"])
    lines = []
    cur = [words_sorted[0]]
    cur_top = words_sorted[0]["top"]
    for w in words_sorted[1:]:
        if abs(w["top"] - cur_top) <= y_tol:
            cur.append(w)
        else:
            lines.append(sorted(cur, key=lambda x: x["x0"]))
            cur = [w]
            cur_top = w["top"]
    lines.append(sorted(cur, key=lambda x: x["x0"]))
    return lines


def extract_lines_in_bbox(page, bbox, y_tol: float = 2.5) -> list[dict]:
    """Возвращает список {'top': float, 'text': str} для строк текста внутри bbox."""
    if bbox is None:
        return []
    x0, top, x1, bottom = bbox
    try:
        cropped = page.within_bbox((x0, top, x1, bottom))
    except Exception:
        return []
    words = cropped.extract_words()
    lines = cluster_words_by_line(words, y_tol=y_tol)
    return [
        {"top": ln[0]["top"], "text": clean_cell(" ".join(w["text"] for w in ln))}
        for ln in lines
        if clean_cell(" ".join(w["text"] for w in ln))
    ]


def union_bbox(bboxes: list) -> tuple | None:
    bboxes = [b for b in bboxes if b is not None]
    if not bboxes:
        return None
    x0 = min(b[0] for b in bboxes)
    top = min(b[1] for b in bboxes)
    x1 = max(b[2] for b in bboxes)
    bottom = max(b[3] for b in bboxes)
    return (x0, top, x1, bottom)


def match_codes_to_descriptions(code_lines: list[dict], desc_lines: list[dict],
                                 page_number: int) -> list[RawEntry]:
    """
    Код внутри своего блока обычно расположен по центру многострочного
    описания (не у первой строки), поэтому строки описания относятся к
    ближайшему коду по серединам интервалов между соседними кодами:
    - всё что выше середины между code[0] и code[1] -> entry[0]
    - всё что между серединами (code[i-1],code[i]) и (code[i],code[i+1]) -> entry[i]
    - всё что ниже середины между code[-2] и code[-1] -> entry[-1]
    """
    code_lines_sorted = sorted(code_lines, key=lambda l: l["top"])
    desc_lines_sorted = sorted(desc_lines, key=lambda l: l["top"])

    entries = [
        RawEntry(code=l["text"], description="", top=l["top"], page_number=page_number)
        for l in code_lines_sorted
    ]
    if not entries:
        return entries

    if len(entries) == 1:
        boundaries = []
    else:
        boundaries = [
            (entries[i].top + entries[i + 1].top) / 2
            for i in range(len(entries) - 1)
        ]

    def entry_index_for(top_value: float) -> int:
        idx = 0
        for b in boundaries:
            if top_value < b:
                return idx
            idx += 1
        return idx

    for d in desc_lines_sorted:
        idx = entry_index_for(d["top"])
        entries[idx].description = (entries[idx].description + " " + d["text"]).strip()

    return entries


def parse_page_categories(page, page_number: int) -> dict[str, list[RawEntry]]:
    tables = page.find_tables(table_settings=TABLE_SETTINGS_STRUCT)
    result: dict[str, list[RawEntry]] = {}

    for table in tables:
        rows = table.rows
        i = 0
        n_rows = len(rows)

        while i < n_rows:
            row = rows[i]
            cells = row.cells
            if not cells:
                i += 1
                continue

            first_text = extract_bbox_text(page, cells[0])

            if first_text.strip().lower() == "код":
                marker_col_indices = []
                desc_col_indices = []
                label_parts = []

                for j in range(1, len(cells)):
                    text = extract_bbox_text(page, cells[j])
                    if not text:
                        continue
                    if text.strip().upper() in MARKER_TOKENS:
                        marker_col_indices.append(j)
                    else:
                        desc_col_indices.append(j)
                        label_parts.append(text)

                label = " ".join(label_parts).strip()
                code_col_idx = 0

                body_start = i + 1
                body_end = body_start
                while body_end < n_rows:
                    next_first = extract_bbox_text(page, rows[body_end].cells[0]) if rows[body_end].cells else ""
                    if next_first.strip().lower() == "код":
                        break
                    body_end += 1

                body_rows = rows[body_start:body_end]

                code_bbox = union_bbox([r.cells[code_col_idx] for r in body_rows if r.cells])
                code_lines = extract_lines_in_bbox(page, code_bbox)

                all_desc_lines = []
                for dci in desc_col_indices:
                    desc_bbox = union_bbox([r.cells[dci] for r in body_rows if r.cells and dci < len(r.cells)])
                    all_desc_lines.extend(extract_lines_in_bbox(page, desc_bbox))

                entries = match_codes_to_descriptions(code_lines, all_desc_lines, page_number)
                if label and entries:
                    result.setdefault(label, []).extend(entries)

                i = body_end
                continue

            i += 1

    return result


def parse_pdf_range(pdf_path, start_page_idx: int, end_page_idx: int) -> dict[str, list[RawEntry]]:
    import pdfplumber

    merged: dict[str, list[RawEntry]] = {}
    with pdfplumber.open(pdf_path) as pdf:
        for i in range(start_page_idx, end_page_idx):
            page = pdf.pages[i]
            page_result = parse_page_categories(page, page_number=i + 1)
            for label, entries in page_result.items():
                merged.setdefault(label, []).extend(entries)
    return merged


def build_model_spec(merged: dict[str, list[RawEntry]], manufacturer: str,
                      series: str, source_pdf: str) -> ModelSpec:
    spec = ModelSpec(manufacturer=manufacturer, series=series, source_pdf=source_pdf)
    for label, entries in merged.items():
        category = normalize_category(label)
        options = [CodeOption(code=e.code, description=e.description) for e in entries]
        spec.positions.append(CodePosition(label=label, category=category, options=options))
    return spec