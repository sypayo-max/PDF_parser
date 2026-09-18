from dataclasses import dataclass, field
from typing import Optional

@dataclass
class CodeOption:
    """Один допустимый вариант значения в позиции (например '2G' - выходной сигнал HART)."""
    code: str                 # "2G"
    description: str          # "Выходной сигнал 4-20 мА с HART"
    attrs: dict = field(default_factory=dict)  # доп. параметры (диапазон, класс точности и т.п.)

@dataclass
class CodePosition:
    """Одна позиция (поле) в структуре обозначения модели."""
    index: int                # порядковый номер позиции в строке обозначения
    name: str                 # "Выходной сигнал", "Диапазон измерений", ...
    category: str             # нормализованная категория для сопоставления между производителями
    options: list[CodeOption] = field(default_factory=list)
    optional: bool = False

@dataclass
class ModelSpec:
    """Полная структура обозначения серии приборов (например Метран-150)."""
    manufacturer: str
    series: str
    protocol: Optional[str]   # HART/Profibus/... если структура зависит от протокола
    positions: list[CodePosition] = field(default_factory=list)
    source_pdf: str = ""

@dataclass
class ParsedNomenclature:
    manufacturer: str
    series: str
    raw: str
    values: dict[str, CodeOption]   # category -> выбранный вариант (нормализованная семантика)
    numeric_range: Optional[tuple[float, float]] = None
    unit: Optional[str] = None


