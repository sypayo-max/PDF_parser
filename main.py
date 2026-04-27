from pdf_table_extractor import PDFTableExtractor

if __name__ == "__main__":
    pdf_file = "metran.pdf" 
    extractor = PDFTableExtractor(pdf_file)

    # Получаем склеенный DataFrame
    new_df = extractor.extract_and_merge_all_tables()
    
    # ПЕРЕДАЕМ КАК СПИСОК [new_df]
    extractor.export_tables([new_df], export_format='csv', base_filename='metran_all_tables')