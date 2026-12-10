from collections import defaultdict
from decimal import Decimal
import re
from app.models import Document


def validate(document: Document) -> list[str]:
    issues = []
    if document.kind == 'unknown':
        issues.append('Document type could not be identified.')
    if document.kind in ('invoice', 'packing_list') and not document.invoice_number:
        issues.append('Invoice reference is missing.')
    if document.gross_weight_kg is None or document.net_weight_kg is None:
        issues.append('Gross or net weight is missing.')
    elif document.net_weight_kg > document.gross_weight_kg:
        issues.append('Net weight exceeds gross weight.')
    if not document.items:
        issues.append('No line items found.')
    for index, item in enumerate(document.items, 1):
        if not item.sku:
            issues.append(f'Item {index}: SKU missing.')
        if item.quantity is None or item.quantity <= 0:
            issues.append(f'Item {index}: quantity missing or zero.')
        if not item.hs_code:
            issues.append(f'Item {index}: HS code missing.')
        elif not re.fullmatch(r'(?:\d{6}|\d{8}|\d{10})', item.hs_code):
            issues.append(f'Item {index}: unexpected HS code format.')
        if item.unit_price is not None and item.quantity is not None and item.amount is not None:
            if abs(item.unit_price * item.quantity - item.amount) > Decimal('0.01'):
                issues.append(f'Item {index}: quantity × unit price differs from amount.')
        if item.net_weight_kg is not None and item.gross_weight_kg is not None and item.net_weight_kg > item.gross_weight_kg:
            issues.append(f'Item {index}: net weight exceeds gross weight.')
    # Only compare optional totals when all corresponding values are present.
    if document.items:
        for total, field in [('total_quantity', 'quantity'), ('subtotal', 'amount'),
                             ('net_weight_kg', 'net_weight_kg'), ('gross_weight_kg', 'gross_weight_kg')]:
            values = [getattr(item, field) for item in document.items]
            expected = getattr(document, total)
            if expected is not None and all(value is not None for value in values):
                if abs(sum(values) - expected) > Decimal('0.01'):
                    issues.append(f'{total}: declared total differs from line items.')
    if all(value is not None for value in (document.subtotal, document.tax, document.invoice_total)):
        if abs(document.subtotal + document.tax - document.invoice_total) > Decimal('0.01'):
            issues.append('Invoice total differs from subtotal plus tax; check additional charges.')
    return issues


def compare(invoice: Document, packing: Document) -> list[str]:
    issues = []
    if invoice.kind != 'invoice' or packing.kind != 'packing_list':
        issues.append('Expected an invoice and a packing list.')
    if not invoice.invoice_number or not packing.invoice_number:
        issues.append('Invoice references cannot be compared.')
    elif invoice.invoice_number != packing.invoice_number:
        issues.append('Invoice references differ.')
    for field in ('gross_weight_kg', 'net_weight_kg'):
        a, b = getattr(invoice, field), getattr(packing, field)
        if a is None or b is None:
            issues.append(f'{field}: missing value.')
        elif abs(a - b) > Decimal('0.01'):
            issues.append(f'{field}: {a} vs {b}.')
    def totals(doc):
        result = defaultdict(Decimal)
        # Aggregate duplicate SKUs rather than comparing line order.
        for item in doc.items:
            if item.sku and item.quantity is not None:
                result[item.sku.strip().upper()] += item.quantity
        return result
    left, right = totals(invoice), totals(packing)
    if not left or not right or any(not i.sku or i.quantity is None for i in invoice.items + packing.items):
        issues.append('Item comparison is incomplete.')
    for sku in sorted(left.keys() | right.keys()):
        if sku not in left or sku not in right or left[sku] != right[sku]:
            issues.append(f'{sku}: invoice {left.get(sku, "missing")} vs packing list {right.get(sku, "missing")}.')
    for field in ('shipment_reference', 'purchase_order', 'country_of_origin', 'package_count', 'incoterms'):
        a, b = getattr(invoice, field), getattr(packing, field)
        if a not in ('', None) and b not in ('', None) and a != b:
            issues.append(f'{field}: {a} vs {b}.')
    def codes(doc):
        result = defaultdict(set)
        for item in doc.items:
            if item.sku:
                result[item.sku.strip().upper()].add(item.hs_code.strip())
        return result
    invoice_codes, packing_codes = codes(invoice), codes(packing)
    for sku in sorted(invoice_codes.keys() & packing_codes.keys()):
        if invoice_codes[sku] != packing_codes[sku]:
            issues.append(f'{sku}: HS codes differ or are missing.')
    return issues
