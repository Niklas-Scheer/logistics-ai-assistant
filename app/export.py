import csv
import io
from openpyxl import Workbook
from app.models import Document, Item


def safe(value):
    # Prevent spreadsheet formula injection from extracted document text.
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value


def export(document: Document, fmt: str):
    if fmt == 'json':
        return document.model_dump_json(indent=2).encode(), 'application/json'
    # Keep the original column order and append the additional fields.
    base_document = ['kind', 'invoice_number', 'gross_weight_kg', 'net_weight_kg']
    base_item = ['sku', 'description', 'quantity', 'hs_code']
    extra_document = [key for key in Document.model_fields if key not in base_document + ['items']]
    extra_item = [key for key in Item.model_fields if key not in base_item]
    headers = base_document + base_item + extra_document + [f'item_{key}' for key in extra_item]
    rows = []
    for item in document.items or [None]:
        rows.append([safe(getattr(document, key)) for key in base_document]
                    + [safe(getattr(item, key, None)) for key in base_item]
                    + [safe(getattr(document, key)) for key in extra_document]
                    + [safe(getattr(item, key, None)) for key in extra_item])
    if fmt == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)
        return output.getvalue().encode('utf-8-sig'), 'text/csv'
    if fmt == 'xlsx':
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = 'Extracted data'
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        output = io.BytesIO()
        workbook.save(output)
        return output.getvalue(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    raise ValueError('Unknown export format.')
