import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from io import BytesIO
from app.main import app

client = TestClient(app)
SAMPLES = Path(__file__).resolve().parents[1] / 'samples' / 'realistic'
CASES = json.loads((SAMPLES / 'expected_results.json').read_text())


def extract(filename):
    response = client.post('/api/extract', files={'file': (filename, (SAMPLES / filename).read_bytes())})
    assert response.status_code == 200, response.text
    return response.json()


def assert_reference(actual, expected):
    for key, value in expected.items():
        if key == 'items':
            assert len(actual[key]) == len(value)
            for item, reference in zip(actual[key], value):
                assert_reference(item, reference)
        else:
            assert actual[key] == value, key


@pytest.mark.parametrize('case', CASES, ids=lambda case: case['case'])
@pytest.mark.parametrize('kind', ['invoice', 'packing_list'])
def test_realistic_extraction(case, kind):
    result = extract(f"{case['case']}_{kind}.pdf")
    doc = result['document']
    assert_reference(doc, case['documents'][kind])
    assert doc['exporter'] and doc['consignee'] and doc['shipment_reference']
    assert doc['incoterms'] and doc['package_count'] and doc['volume_m3']
    if kind == 'invoice':
        assert doc['currency'] and doc['invoice_total']
        assert all(item['unit_price'] and item['amount'] for item in doc['items'])
        assert result['issues'] == []
    else:
        assert doc['packing_list_number']
        assert all(item['net_weight_kg'] and item['gross_weight_kg'] for item in doc['items'])
        if case['case'] == '04':
            assert any('HS code missing' in issue for issue in result['issues'])
        else:
            assert result['issues'] == []


@pytest.mark.parametrize('kind', ['invoice', 'packing_list'])
@pytest.mark.skipif(not shutil.which('tesseract'), reason='Tesseract is optional')
def test_scanned_document(kind):
    actual = extract(f'01_{kind}_scan.pdf')['document']
    assert_reference(actual, CASES[0]['documents'][kind])
    assert actual['shipment_reference'] == 'SHP-26-01'


@pytest.mark.parametrize('case,expected', [('01', ''), ('02', 'TS-100'), ('03', 'gross_weight_kg'), ('04', 'PN-10')])
def test_reconciliation(case, expected):
    invoice = extract(f'{case}_invoice.pdf')['document']
    packing = extract(f'{case}_packing_list.pdf')['document']
    issues = client.post('/api/compare', json={'invoice': invoice, 'packing': packing}).json()['issues']
    if expected:
        assert any(expected in issue for issue in issues)
    else:
        assert issues == []


def test_extended_export():
    doc = extract('01_invoice.pdf')['document']
    assert doc['exporter'] == 'Nordvexa Components GmbH'
    assert doc['invoice_total'] == '1468.00'
    assert doc['package_dimensions'] == '60 x 40 x 40 cm'
    assert doc['items'][0]['unit_price'] == '8.50'
    for fmt in ('json', 'csv', 'xlsx'):
        response = client.post(f'/api/export/{fmt}', json=doc)
        assert response.status_code == 200
        if fmt == 'json':
            assert response.json() == doc
        elif fmt == 'csv':
            assert 'Nordvexa Components GmbH' in response.text
            assert 'item_unit_price' in response.text
        else:
            sheet = load_workbook(BytesIO(response.content)).active
            rows = list(sheet.values)
            assert rows[1][rows[0].index('exporter')] == doc['exporter']
            assert rows[1][rows[0].index('item_unit_price')] == 8.5
