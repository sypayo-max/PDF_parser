import pdfplumber

def extract_tables(pdf_path: str, page_range: range) -> list[list[list[str]]]:
    tables = []
    with pdfplumber.open(pdf_path) as pdf:
        for i in page_range:
            page = pdf.pages[i]
            tables.extend(page.extract_tables())
    return tables



def build_nomenclature2(parsed: ParsedNomenclature, spec2: ModelSpec) -> str:
    chosen = []
    for pos in spec2.positions:
        if pos.category == "measuring_range":
            best = pick_best_range(parsed.numeric_range, pos.options)
        else:
            best = pick_best_option(parsed.values.get(pos.category), pos.options)
        chosen.append(best.code if best else default_code(pos))
    return assemble_code(spec2, chosen)