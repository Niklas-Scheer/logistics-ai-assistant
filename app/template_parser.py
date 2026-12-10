"""Parse the supported invoice and packing-list layouts without an LLM."""
import re
from decimal import Decimal
from app.models import Document, Item


def columns(line: str) -> list[str]:
    return [cell.strip() for cell in re.split(r'\s*\|\s*| {2,}', line.strip())]


def number(value: str) -> Decimal | None:
    # The supported templates use English decimal notation.
    match = re.fullmatch(r'(\d[\d,]*(?:\.\d+)?)(?:\s+(?:kg|m3|pcs|pes|[A-Z]{3}))?', value.strip())
    return Decimal(match[1].replace(',', '')) if match else None


LABELS = {
    'invoice number': 'invoice_number', 'invoice no.': 'invoice_number',
    'invoice date': 'invoice_date', 'issue date': 'issue_date',
    'packing list no.': 'packing_list_number', 'packing list number': 'packing_list_number',
    'purchase order': 'purchase_order', 'shipment reference': 'shipment_reference',
    'incoterms 2020': 'incoterms', 'transport': 'transport_mode',
    'country of origin': 'country_of_origin', 'payment terms': 'payment_terms',
    'currency': 'currency', 'gross weight': 'gross_weight_kg', 'net weight': 'net_weight_kg',
    'total quantity': 'total_quantity', 'goods subtotal': 'subtotal',
    'tax (export scenario)': 'tax', 'invoice total': 'invoice_total',
    'marks': 'shipping_marks', 'dimensions per carton': 'package_dimensions',
    'total volume': 'volume_m3',
}
NUMERIC = {'gross_weight_kg', 'net_weight_kg', 'total_quantity', 'subtotal', 'tax', 'invoice_total', 'volume_m3'}


def parse_template(text: str) -> Document:
    lines = [columns(line) for line in text.splitlines() if line.strip()]
    data = {}
    items = []
    kind = 'unknown'
    for line in lines:
        for cell in line:
            if cell.lower() in ('commercial invoice', 'packing list', 'waybill'):
                kind = {'commercial invoice': 'invoice', 'packing list': 'packing_list', 'waybill': 'waybill'}[cell.lower()]
                break
        if kind != 'unknown':
            break
    def store(key, value):
        if value.lower() not in ('not applicable', 'n/a', '-'):
            data[key] = number(value) if key in NUMERIC else value

    for index, row in enumerate(lines):
        following = lines[index + 1] if index + 1 < len(lines) else []
        for pos, cell in enumerate(row):
            label, sep, value = cell.partition(':')
            key = LABELS.get(label.strip().lower())
            if key:
                # PDF labels may sit above their values; Excel uses adjacent cells.
                if sep:
                    store(key, value.strip())
                elif len(row) == 1 or all(c.lower() in LABELS for c in row):
                    if pos < len(following):
                        store(key, following[pos])
                elif pos + 1 < len(row):
                    store(key, row[pos + 1])
            else:
                for name in ('goods subtotal', 'tax (export scenario)', 'invoice total'):
                    if cell.lower() == name and pos + 1 < len(row):
                        store(LABELS[name], row[pos + 1])
            if cell.lower().startswith('packages:'):
                match = re.fullmatch(r'Packages:\s*(\d+)\s*(.*)', cell, re.I)
                if match:
                    data.update(package_count=int(match[1]), package_type=match[2])
            if '@' in cell and re.fullmatch(r'[^\s@]+@[^\s@]+', cell):
                data.setdefault('exporter_email', cell)
        if row[0].lower() == 'exporter / shipper' and len(row) > 1:
            parties = lines[index + 1:index + 4]
            if len(parties) == 3 and all(len(r) == 2 for r in parties):
                data.update(exporter=parties[0][0], consignee=parties[0][1],
                            exporter_address=', '.join(r[0] for r in parties[1:]),
                            consignee_address=', '.join(r[1] for r in parties[1:]))
        if row[0].lower().startswith(('freight included', 'contents packed')):
            data['shipment_notes'] = row[0]

        # Recognize the original four-column table and the expanded seven-column table.
        if len(row) == 4 and number(row[2]) is not None and (not row[3] or re.fullmatch(r'\d{6,10}|-', row[3])):
            items.append(Item(sku=row[0], description=row[1], quantity=number(row[2]), hs_code=row[3] if row[3] != '-' else ''))
        elif len(row) == 7 and re.fullmatch(r'\d{6,10}|-', row[2]) and number(row[3]) is not None and all(number(v) is not None for v in row[5:]):
            # Tesseract sometimes reads the sample unit 'pcs' as 'pes'.
            item = dict(sku=row[0], description=row[1], hs_code=row[2] if row[2] != '-' else '', quantity=number(row[3]), unit='pcs' if row[4] == 'pes' else row[4])
            # The last two columns have different meanings in each document type.
            if kind == 'packing_list' or 'packing_list_number' in data:
                item.update(net_weight_kg=number(row[5]), gross_weight_kg=number(row[6]))
            else:
                item.update(unit_price=number(row[5]), amount=number(row[6]))
            items.append(Item(**item))
    if kind == 'unknown':
        if data.get('packing_list_number'):
            kind = 'packing_list'
        elif data.get('invoice_total') is not None:
            kind = 'invoice'
    return Document(kind=kind, items=items, **data)
