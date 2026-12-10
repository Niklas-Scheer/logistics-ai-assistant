import io
import shutil
import subprocess
import zipfile

import fitz
from openpyxl import load_workbook

MAX_BYTES = 10 * 1024 * 1024
MAX_TEXT = 40_000


def read_document(filename: str, data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise ValueError('File exceeds 10 MB.')
    if filename.lower().endswith('.pdf'):
        parts = []
        with fitz.open(stream=data, filetype='pdf') as pdf:
            if pdf.is_encrypted or len(pdf) > 20:
                raise ValueError('Use an unencrypted PDF with at most 20 pages.')
            for page in pdf:
                text = page.get_text(sort=True).strip()
                # OCR only pages without a usable text layer.
                if len(text) < 20:
                    if not shutil.which('tesseract'):
                        raise ValueError('Scanned PDF requires Tesseract OCR.')
                    if page.rect.width * page.rect.height > 2_000_000:
                        raise ValueError('PDF page is too large for OCR.')
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                    result = subprocess.run(['tesseract', 'stdin', 'stdout', '-l', 'eng', '--psm', '6', '-c', 'preserve_interword_spaces=1'],
                                            input=pix.tobytes('png'), capture_output=True, timeout=30, check=True)
                    text = result.stdout.decode('utf-8')
                parts.append(text)
        text = '\n'.join(parts)
    elif filename.lower().endswith('.xlsx'):
        # Limit expanded ZIP size before parsing an untrusted workbook.
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 50 * 1024 * 1024:
                raise ValueError('Workbook is too large after decompression.')
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        try:
            lines = []
            for sheet in workbook:
                if (sheet.max_row or 0) > 2000 or (sheet.max_column or 0) > 50:
                    raise ValueError('Workbook exceeds supported dimensions.')
                for row in sheet.iter_rows(max_row=min(sheet.max_row or 2000, 2000), max_col=min(sheet.max_column or 50, 50), values_only=True):
                    lines.append(' | '.join(str(cell) if cell is not None else '' for cell in row))
            text = '\n'.join(lines)
        finally:
            workbook.close()
    else:
        raise ValueError('Only PDF and XLSX are supported.')
    if not text.strip() or len(text) > MAX_TEXT:
        raise ValueError('Document is empty or exceeds 40,000 extracted characters.')
    return text
