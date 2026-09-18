"""
Единая точка входа: скачивает PDF, находит Приложение А, парсит таблицы
адаптивным методом (по координатам слов) и сохраняет результат в JSON и
человекочитаемый TXT для проверки.

Запуск:
    pip install -r requirements.txt
    python main.py
"""
import json
from pathlib import Path

from pdf_utils import download_pdf, find_appendix_pages
from table_parser import parse_pdf_range, build_model_spec

METRAN_150_URL = "https://www.metran.ru/upload/iblock/a69/vkkse8g3ult3pshfikw707nvl2ei5h6a.pdf"

OUTPUT_DIR = Path("output")


def dump_txt(merged: dict, out_path: Path):
    with open(out_path, "w", encoding="utf-8") as f:
        for label, entries in merged.items():
            f.write(f"\n=== Категория: {label} ===\n")
            for e in entries:
                f.write(f"[стр.{e.page_number}] {e.code!r} -> {e.description}\n")
    print(f"TXT сохранён: {out_path}")


def dump_json(spec, out_path: Path):
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(spec.to_dict(), f, ensure_ascii=False, indent=2)
    print(f"JSON сохранён: {out_path}")


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    print("Скачиваю PDF Метран-150...")
    pdf_path = download_pdf(METRAN_150_URL)

    print("Ищу диапазон страниц Приложения А...")
    start_idx, end_idx = find_appendix_pages(pdf_path, target_letter="А")
    print(f"Приложение А: страницы {start_idx + 1}-{end_idx} (1-based)")

    print("Парсю таблицы адаптивным методом (по координатам слов)...")
    merged = parse_pdf_range(pdf_path, start_idx, end_idx)

    dump_txt(merged, OUTPUT_DIR / "metran_150_appendix_a_raw.txt")

    spec = build_model_spec(
        merged,
        manufacturer="Метран",
        series="150 (все модели Приложения А целиком, без разбивки по CDR/CGR/TAR/TGR/L)",
        source_pdf=METRAN_150_URL,
    )
    dump_json(spec, OUTPUT_DIR / "metran_150_model_spec.json")

    print("\nГотово. Проверь output/metran_150_appendix_a_raw.txt —")
    print("именно там будет видно, разошлись ли многострочные коды на отдельные записи.")


if __name__ == "__main__":
    main()