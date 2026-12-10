# Logistics AI Assistant

A small document processing application for logistics workflows. It extracts shipment data from commercial invoices, packing lists and waybills, allows manual review and compares documents before exporting the results.

I chose this domain because document reconciliation is a practical problem in freight forwarding: even a small quantity discrepancy can create unnecessary follow-up work.

## Getting started

Requires Python 3.11 or 3.12. No API key, database or frontend build is needed for the sample workflow.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` instead.

Open http://127.0.0.1:8000. Interactive API documentation is available at http://127.0.0.1:8000/docs.

In VS Code, install the Python and Python Debugger extensions, select the `.venv` interpreter and use F5 with the included launch configuration.

## Try the sample workflow

1. Keep the extraction engine set to **Supported templates**.
2. Upload `samples/invoice.pdf` on the left and `samples/packing-list.xlsx` on the right.
3. Extract both documents and review the fields against the extracted source text.
4. Compare the documents. SKU BR-100 has 120 units on the invoice but 118 on the packing list.
5. For this synthetic example, change the packing list quantity to 120 and compare again. In a real workflow, investigate the discrepancy rather than blindly changing a value.
6. Export a reviewed document as JSON, CSV or XLSX.

The sample documents are fictional. Both formats are supplied for each document. The deterministic extractor supports the original pipe-delimited examples and the aligned invoice and packing-list tables in `samples/realistic/`. Arbitrary layouts require the AI engine or another parser.

The realistic examples include four shipment pairs, two scanned PDFs and reference JSON. Try case 01 for matching documents, case 02 for quantity and weight differences, case 03 for gross weight differences and case 04 for a missing HS code. Review and export parties, shipment references, dates, terms, monetary totals, packaging and item-level prices and weights. Missing optional fields remain empty or null.

## Local AI extraction

Install Ollama separately and download a model that supports structured output:

```bash
ollama pull qwen3:4b
ollama serve
```

If Ollama is already running, skip `ollama serve`. Select **Local AI (Ollama)** in the web interface. The application sends extracted text to the local Ollama HTTP API and validates the response against a Pydantic schema. No cloud API is configured by default. Model downloads and dependency installation require internet access; normal local processing does not.

Optional environment variables (set before starting the application):

```bash
export OLLAMA_URL=http://127.0.0.1:11434
export OLLAMA_MODEL=qwen3:4b
```

Only configure a trusted endpoint. A remote endpoint will receive document contents. Inference speed and extraction quality depend on the selected model and hardware. Missing values are represented as null or empty strings. Schema validation cannot establish whether an extracted value is true.

## OCR

Install Tesseract and its English language data to process scanned PDF pages. On Arch/Manjaro, for example:

```bash
sudo pacman -S tesseract tesseract-data-eng
```

The PDF reader uses the existing text layer when available and falls back to OCR for pages with fewer than 20 extracted characters. The MVP uses English OCR only and preserves inter-word spacing for the supported tables; it does not reconstruct arbitrary complex table layouts. XLSX files are read as cell values; formula results require cached values in the source workbook. Legacy XLS is not supported.

## Architecture

```mermaid
flowchart LR
    UI[Browser / HTML + JS] --> API[FastAPI]
    API --> Reader[PDF / XLSX reader]
    Reader --> OCR[Tesseract if needed]
    Reader --> Extractor[Extraction interface]
    Extractor --> Template[Sample template]
    Extractor --> AI[Ollama]
    API --> Rules[Validation and reconciliation]
    API --> Export[JSON / CSV / XLSX]
```

The API coordinates independent modules rather than containing document parsing and business rules itself. The extraction interface allows additional model providers without changing validation or export. A modular monolith keeps the MVP easy to run and avoids unnecessary network boundaries.

| Module | Responsibility |
| --- | --- |
| `app/main.py` | HTTP endpoints and request handling |
| `app/models.py` | Shared document schema |
| `app/reader.py` | File parsing and OCR fallback |
| `app/extraction.py` | Template and local LLM adapters |
| `app/template_parser.py` | Parsing rules for supported document layouts |
| `app/validation.py` | Business rules and document reconciliation |
| `app/export.py` | Serialization and spreadsheet safety |
| `app/static/` | Browser interaction and styling |
| `tests/` | Automated regression tests |

Quantities and weights use decimal arithmetic. The comparison aggregates duplicate SKUs, ignores item order and uses a weight tolerance of 0.01 kg. HS codes are strings to retain leading zeroes; validation only checks their format, not tariff classification.

## Tests

```bash
python -m pytest -q
```

Tests cover PDF/XLSX upload, extraction with the template, mismatching and corrected quantities, exports, invalid files, duplicate SKUs and spreadsheet formula injection. GitHub Actions runs the suite on pushes and pull requests. The suite includes regression tests against all eight realistic text PDFs and two scanned PDFs. OCR tests run when Tesseract is installed (English language data required); CI installs it. Live model inference is not tested. The deterministic parser uses English labels, English decimal notation and aligned columns; it does not guarantee extraction from arbitrary or multilingual layouts. OCR uses a single-block layout and preserves spacing; complex scans may require the AI engine or more advanced layout analysis.

## Scope and next steps

This is a local, single-user prototype. Documents and edits are not persisted by the application; reloading the browser clears the workspace. There is no authentication, audit trail or background job queue. Do not expose the server publicly or use it for production customs decisions. The file size and page limits are basic safeguards, not a complete sandbox for untrusted files.

Possible extensions:

- Extraction quality tests with a labelled set of synthetic document layouts.
- Field-level source references and review status.
- Persistent shipment records and revision history using PostgreSQL.
- Background processing for larger document batches.
- More detailed checks of HS codes and units across documents.

