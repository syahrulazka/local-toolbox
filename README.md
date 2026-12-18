# Local Toolbox

Offline file tools in the style of iLovePDF, built with NiceGUI.
The server listens on `127.0.0.1` only, so nothing is reachable from the network,
and no fonts, scripts or styles are loaded from the internet.

![Home page](docs/home.png)

![Tool page](docs/tool.png)

## Tools
| Tool | Route | Module |
|---|---|---|
| Merge PDF (combine several PDFs in any order) | `/merge-pdf` | `modules/merge_pdf` |
| Split PDF (extract pages into one PDF, or one PDF per page) | `/split-pdf` | `modules/split_pdf` |
| Compress PDF (light/recommended/maximum; never larger than the original) | `/compress-pdf` | `modules/compress_pdf` |
| Rotate PDF (90/180/270 degrees, all or selected pages) | `/rotate-pdf` | `modules/rotate_pdf` |
| PDF to Word (editable .docx; scanned PDFs come out as images, no OCR) | `/pdf-to-word` | `modules/pdf_to_word` |
| PDF to image (PNG/JPG, 72/150/300 DPI, page ranges, password-protected PDFs) | `/pdf-to-image` | `modules/pdf_to_image` |
| Image to PDF (JPG/PNG/WEBP/BMP/GIF/TIFF, reorder, original size or A4, margins) | `/image-to-pdf` | `modules/image_to_pdf` |
| CSV to Excel (detects separator and encoding; leading zeros and ID numbers stay text) | `/csv-to-excel` | `modules/csv_to_excel` |
| Compress images (light/recommended/maximum, optional resize, JPG/WEBP/PNG output) | `/compress-images` | `modules/image_compress` |

Output names follow the source file, for example `report_page001.png` for PDF pages,
`photo_compressed.jpg` for a compressed image, and a ZIP when there is more than one file.

Each module has `core.py` (pure logic, no UI) and `page.py` (`render()` for NiceGUI).
The shared look lives in `ui/theme.py` (tool list, header, tool-page scaffold) and
`ui/art.py` (the document illustrations). To add a tool, create `modules/<name>/`
the same way, add a scene to `ui/art.py`, and register it in `TOOLS` in `ui/theme.py`.

## Requirements
Python 3.10 or newer (developed on 3.12). Dependencies: NiceGUI, Pillow, PyMuPDF, openpyxl and pdf2docx.

## Setup
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
```

## Run
```bash
.venv/bin/python main.py
```
Open http://127.0.0.1:8080 (other port: `TOOLBOX_PORT=8090 .venv/bin/python main.py`).

## Tests
```bash
.venv/bin/python -m pytest -q
```
