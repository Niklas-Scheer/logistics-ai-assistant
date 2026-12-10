from pathlib import Path
from typing import Literal
import logging
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app.models import Document
from app.reader import MAX_BYTES, read_document
from app.extraction import get_extractor
from app.validation import validate, compare
from app.export import export

app = FastAPI(title='Logistics Document Assistant', version='0.1.0')
root = Path(__file__).parent
app.mount('/static', StaticFiles(directory=root / 'static'), name='static')
logger = logging.getLogger(__name__)


@app.get('/', include_in_schema=False)
def index():
    return FileResponse(root / 'templates/index.html')


@app.post('/api/extract')
def extract(file: UploadFile = File(...), mode: Literal['template', 'ollama'] = Form('template')):
    try:
        text = read_document(file.filename or '', file.file.read(MAX_BYTES + 1))
        document = get_extractor(mode).extract(text)
        return {'document': document, 'issues': validate(document), 'source_text': text}
    except ValueError as exc:
        raise HTTPException(422, 'Invalid document or extraction result.') from exc
    except Exception as exc:
        logger.warning('Extraction failed: %s', type(exc).__name__)
        raise HTTPException(422, 'Could not process document. Check file format, OCR and model availability.') from exc
    finally:
        file.file.close()


@app.post('/api/validate')
def validate_document(document: Document):
    return {'issues': validate(document)}


class Comparison(BaseModel):
    invoice: Document
    packing: Document


@app.post('/api/compare')
def compare_documents(pair: Comparison):
    return {'issues': compare(pair.invoice, pair.packing)}


@app.post('/api/export/{fmt}')
def export_document(fmt: Literal['json', 'csv', 'xlsx'], document: Document):
    data, content_type = export(document, fmt)
    return Response(data, media_type=content_type, headers={'Content-Disposition': f'attachment; filename=document.{fmt}'})
