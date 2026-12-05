"""Label data, article-family reuse and the legacy printer's BIFF XLS contract."""
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from io import BytesIO

from models import LabelCatalogKeyword, LabelCatalogCompany
from tools.log_utils import get_logger

logger = get_logger('product_labels')
LINES = ('riga_1', 'riga_2', 'riga_3', 'riga_4')
HEADERS = (*LINES, 'prezzo', 'Data_inserimento', 'Check')


def base_code(code):
    return re.sub(r'-\d{2}$', '', str(code).strip())


def normalize(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value).casefold()) if not unicodedata.combining(c))


def clean_label(data):
    result = {}
    for key in LINES:
        value = data.get(key, '')
        if not isinstance(value, str) or len(value.strip()) > 255 or any(ord(c) < 32 for c in value):
            raise ValueError(f'{key}: usa un testo su una sola riga, massimo 255 caratteri.')
        result[key] = value.strip()
    if not any(result.values()):
        raise ValueError('Compila almeno una riga dell’etichetta.')
    raw = str(data.get('prezzo', '')).strip().replace(',', '.')
    try:
        price = Decimal(raw)
        if not price.is_finite() or price < 0 or price >= Decimal('100000000') or price.as_tuple().exponent < -4:
            raise ValueError()
    except (InvalidOperation, ValueError):
        raise ValueError('Inserisci un prezzo valido, non negativo, con massimo 4 decimali.')
    result['prezzo'] = price
    return result


def integer(value, *, maximum=999):
    if isinstance(value, bool) or not re.fullmatch(r'[1-9]\d*', str(value)):
        raise ValueError('Inserisci un numero intero positivo.')
    number = int(value)
    if number > maximum:
        raise ValueError(f'Il massimo consentito è {maximum}.')
    return number


def classify(lines):
    # Same substring semantics and first three lines as the supplied Excel.
    texts = [normalize(lines.get(key, '')) for key in LINES[:3]]
    rows = (LabelCatalogKeyword.query.outerjoin(LabelCatalogCompany,
        LabelCatalogCompany.id == LabelCatalogKeyword.company_id)
        .filter(LabelCatalogKeyword.is_active.is_(True))
        .filter((LabelCatalogKeyword.company_id.is_(None)) | LabelCatalogCompany.is_active.is_(True))
        .order_by(LabelCatalogKeyword.id).all())
    matches = [row.keyword for row in rows if any(row.normalized in text for text in texts)]
    return ('catalogo' if matches else 'normale'), matches


def label_data(row):
    return {**{key: getattr(row, key) for key in LINES},
            'prezzo': str(row.prezzo) if row.prezzo is not None else ''}


def export_xls(rows):
    # Native BIFF8 is required by the supplied .xls files; do not rename XLSX/CSV.
    import xlwt
    if sum(row.copies for row in rows) > 50000:
        raise ValueError('Esporta al massimo 50.000 copie per volta.')
    workbook = xlwt.Workbook(encoding='utf-8')
    sheet = workbook.add_sheet('Foglio1')
    for column, header in enumerate(HEADERS):
        sheet.write(0, column, header)
    price_style = xlwt.easyxf(num_format_str=r'\€\ #,##0.00')
    index = 1
    for row in rows:
        for _ in range(row.copies):
            for column, key in enumerate(LINES):
                # Strings remain literal, including names starting with = or +.
                sheet.write(index, column, getattr(row, key))
            sheet.write(index, 4, float(row.prezzo), price_style)
            index += 1
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer
