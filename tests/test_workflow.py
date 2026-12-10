from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.models import Document, Item
from app.validation import compare, validate
from app.export import export
from openpyxl import load_workbook
from io import BytesIO
import pytest

client = TestClient(app)
SAMPLES = Path(__file__).resolve().parents[1] / 'samples'


@pytest.mark.parametrize('extension', ['pdf', 'xlsx'])
def test_workflow(extension):
    docs = []
    for name in ['invoice', 'packing-list']:
        response = client.post('/api/extract', files={'file': (f'{name}.{extension}', (SAMPLES / f'{name}.{extension}').read_bytes())})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result['issues'] == []
        assert len(result['document']['items']) == 2
        docs.append(result['document'])
    result = client.post('/api/compare', json={'invoice': docs[0], 'packing': docs[1]}).json()
    assert any('BR-100' in issue for issue in result['issues'])
    docs[1]['items'][0]['quantity'] = '120'
    assert client.post('/api/compare', json={'invoice': docs[0], 'packing': docs[1]}).json()['issues'] == []
    for fmt in ['json', 'csv', 'xlsx']:
        assert client.post(f'/api/export/{fmt}', json=docs[0]).status_code == 200


def test_invalid_upload():
    assert client.post('/api/extract', files={'file': ('bad.txt', b'bad')}).status_code == 422


def test_validation():
    doc = Document(kind='invoice', gross_weight_kg=10, net_weight_kg=12)
    assert 'Net weight exceeds gross weight.' in validate(doc)


def test_spreadsheet_formula_safety():
    doc = Document(items=[Item(sku='=1+1')])
    data, _ = export(doc, 'xlsx')
    cell = load_workbook(BytesIO(data)).active['E2']
    assert cell.data_type == 's'
    assert cell.value == "'=1+1"


def test_duplicate_skus():
    invoice = Document(kind='invoice', invoice_number='A', gross_weight_kg=1, net_weight_kg=1, items=[Item(sku='A', quantity=1), Item(sku='A', quantity=2)])
    packing = invoice.model_copy(update={'kind': 'packing_list', 'items': [Item(sku='a', quantity=3)]})
    assert compare(invoice, packing) == []
