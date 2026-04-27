import pdfplumber
import pandas as pd
import logging
from typing import List, Optional

# Настройка логирования
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

class PDFTableExtractor:
    """
    A robust tool for extracting and normalizing tabular data from technical PDF documents.
    Supports single-page extraction, multi-page parsing, and data merging.
    """

    def __init__(self, pdf_path: str, table_settings: Optional[dict] = None):
        self.pdf_path = pdf_path
        self.log = logging.getLogger(__name__)
        
        # Настройки парсинга (помогают справляться со "слипшимся" текстом)
        self.table_settings = table_settings or {
            "vertical_strategy": "lines",
            "horizontal_strategy": "lines",
            "text_x_tolerance": 2,
            "text_y_tolerance": 2
        }

    def _clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Очистка датафрейма от пустых строк, колонок и символов переноса."""
        df = df.dropna(axis=1, how='all').dropna(axis=0, how='all')
        df = df.map(lambda x: str(x).replace('\n', ' ').strip() if pd.notnull(x) else x)
        
        if not df.empty:
            # Получаем первую строку как сырые заголовки
            raw_columns = df.iloc[0].fillna("").astype(str).tolist()
            
            # Делаем заголовки уникальными (например: 'Код', 'Код_1', 'Код_2')
            seen = {}
            unique_columns = []
            for col in raw_columns:
                # Если колонка пустая, даем ей базовое имя
                col_name = col if col else "Unnamed"
                
                if col_name in seen:
                    seen[col_name] += 1
                    unique_columns.append(f"{col_name}_{seen[col_name]}")
                else:
                    seen[col_name] = 0
                    unique_columns.append(col_name)
            
            # Присваиваем уникальные заголовки и удаляем первую строку из данных
            df.columns = unique_columns
            df = df[1:].reset_index(drop=True)
            
        return df

    def extract_from_page(self, page_number: int) -> List[pd.DataFrame]:
        """
        ФУНКЦИОНАЛ 1: Извлекает таблицы только с указанной страницы (индексация с 1).
        """
        dataframes = []
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                if page_number < 1 or page_number > len(pdf.pages):
                    self.log.error(f"Page {page_number} is out of bounds.")
                    return dataframes

                page = pdf.pages[page_number - 1] # pdfplumber считает страницы с 0
                tables = page.extract_tables(table_settings=self.table_settings)

                for table in tables:
                    if table:
                        df = pd.DataFrame(table)
                        clean_df = self._clean_dataframe(df)
                        dataframes.append(clean_df)
                        
                self.log.info(f"Extracted {len(dataframes)} tables from page {page_number}.")
        except Exception as e:
            self.log.error(f"Error reading page {page_number}: {e}")

        return dataframes

    def extract_all_tables(self) -> List[pd.DataFrame]:
        """
        ФУНКЦИОНАЛ 2: Проходит по всему PDF и возвращает список всех найденных таблиц.
        """
        all_dataframes = []
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    tables = page.extract_tables(table_settings=self.table_settings)
                    for table in tables:
                        if table:
                            df = pd.DataFrame(table)
                            clean_df = self._clean_dataframe(df)
                            all_dataframes.append(clean_df)
                            
                self.log.info(f"Successfully extracted {len(all_dataframes)} tables from the document.")
        except Exception as e:
            self.log.error(f"Error parsing full document: {e}")

        return all_dataframes

    def extract_and_merge_all_tables(self) -> pd.DataFrame:
        """
        ФУНКЦИОНАЛ 3: Извлекает все таблицы и склеивает их в один общий DataFrame.
        """
        tables = self.extract_all_tables()
        if not tables:
            self.log.warning("No tables found to merge.")
            return pd.DataFrame()
        
        merged_df = pd.concat(tables, ignore_index=True)
        self.log.info(f"Merged tables into a single DataFrame with {len(merged_df)} rows.")
        return merged_df

    def export_tables(self, dataframes: List[pd.DataFrame], export_format: str = 'csv', base_filename: str = 'extracted_data'):
        """Экспортирует таблицы в файл (CSV с поддержкой кириллицы или JSON)."""
        for i, df in enumerate(dataframes):
            # Если передана только одна таблица, не добавляем индекс
            suffix = f"_{i+1}" if len(dataframes) > 1 else ""
            filename = f"{base_filename}{suffix}.{export_format}"
            
            if export_format == 'csv':
                df.to_csv(filename, index=False, encoding='utf-8-sig')
            elif export_format == 'json':
                df.to_json(filename, orient='records', force_ascii=False, indent=4)
            self.log.info(f"Exported to {filename}")