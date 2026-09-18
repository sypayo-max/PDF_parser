import pdfplumber
from pdf_utils import download_pdf
from table_parser import parse_page_categories

path = download_pdf('https://www.metran.ru/upload/iblock/a69/vkkse8g3ult3pshfikw707nvl2ei5h6a.pdf')
with pdfplumber.open(path) as pdf:
    page = pdf.pages[105]
    result = parse_page_categories(page, 106)
    for label, entries in result.items():
        print('===', label, '===')
        for e in entries:
            print(e.code, '->', e.description)
