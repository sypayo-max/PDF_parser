"""Датаклассы для представления структуры условного обозначения датчиков."""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RawEntry:
    """Одна распознанная строка 'код -> описание' внутри категории на странице PDF."""
    code: str
    description: str
    top: float
    page_number: int
    needs_review: bool = False


@dataclass
class CodeOption:
    """Финальный вариант значения кода после очистки/склейки RawEntry."""
    code: str
    description: str
    needs_review: bool = False


@dataclass
class CodePosition:
    """Одна категория (позиция) в структуре обозначения, например 'Выходной сигнал'."""
    label: str                      # оригинальное название категории из PDF
    category: str                   # нормализованное имя (см. CATEGORY_MAP в table_parser.py)
    options: list[CodeOption] = field(default_factory=list)


@dataclass
class ModelSpec:
    """Полная структура обозначения серии приборов (например 150TAR/150TGR)."""
    manufacturer: str
    series: str
    source_pdf: str = ""
    positions: list[CodePosition] = field(default_factory=list)

    def find_option(self, code: str) -> Optional[tuple[CodePosition, CodeOption]]:
        code_norm = code.strip().upper()
        for pos in self.positions:
            for opt in pos.options:
                if opt.code.strip().upper() == code_norm:
                    return pos, opt
        return None

    def to_dict(self) -> dict:
        return {
            "manufacturer": self.manufacturer,
            "series": self.series,
            "source_pdf": self.source_pdf,
            "positions": [
                {
                    "label": p.label,
                    "category": p.category,
                    "options": [
                        {"code": o.code, "description": o.description, "needs_review": o.needs_review}
                        for o in p.options
                    ],
                }
                for p in self.positions
            ],
        }

    @staticmethod
    def from_dict(data: dict) -> "ModelSpec":
        spec = ModelSpec(
            manufacturer=data["manufacturer"],
            series=data["series"],
            source_pdf=data.get("source_pdf", ""),
        )
        for p in data["positions"]:
            options = [
                CodeOption(code=o["code"], description=o["description"],
                           needs_review=o.get("needs_review", False))
                for o in p["options"]
            ]
            spec.positions.append(CodePosition(label=p["label"], category=p["category"], options=options))
        return spec