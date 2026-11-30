"""Resolve the external drawing used by the offline checks."""
from os import environ
from pathlib import Path


LOCAL_PDF = Path(__file__).resolve().parents[1]/'.local'/'iphone-16.pdf'
PDF_ENV = 'CASE_STUDIO_IPHONE16_PDF'


def drawing_pdf(recorded_path=None):
    configured = environ.get(PDF_ENV)
    if configured:
        path = Path(configured).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f'{PDF_ENV} points to a missing file: {path}')
        return path

    if LOCAL_PDF.is_file():
        return LOCAL_PDF
    if recorded_path:
        path = Path(recorded_path).expanduser()
        if path.is_file():
            return path

    raise FileNotFoundError(
        f'Apple iPhone 16 drawing missing. Save the audited PDF to {LOCAL_PDF} '
        f'or set {PDF_ENV}. See README.md.'
    )
