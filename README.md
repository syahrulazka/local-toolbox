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
| Excel to CSV (one sheet or all sheets as a ZIP; comma, semicolon or tab; UTF-8 with or without BOM) | `/excel-to-csv` | `modules/excel_to_csv` |
| Compress images (light/recommended/maximum, optional resize, JPG/WEBP/PNG output) | `/compress-images` | `modules/image_compress` |
| Resize image (pixels or percent, keeps aspect ratio, several images at once) | `/resize-image` | `modules/image_resize` |

Output names follow the source file, for example `report_page001.png` for PDF pages,
`photo_compressed.jpg` for a compressed image, and a ZIP when there is more than one file.

Each module has `core.py` (pure logic, no UI) and `page.py` (`render()` for NiceGUI).
The shared look lives in `ui/theme.py` (tool list, header, tool-page scaffold) and
`ui/art.py` (the document illustrations). To add a tool, create `modules/<name>/`
the same way, add a scene to `ui/art.py`, and register it in `TOOLS` in `ui/theme.py`.

## Requirements
Python 3.10 or newer (developed on 3.12) on Linux or macOS. Dependencies: NiceGUI, Pillow,
PyMuPDF, openpyxl and pdf2docx. Internet is needed once, to install them; after that the app
works fully offline.

## Quick start
```bash
git clone https://github.com/syahrulazka/local-toolbox.git
cd local-toolbox
./toolbox.sh setup     # first time only: creates .venv and installs dependencies
./toolbox.sh           # starts the app and opens it in your browser
```

The server keeps running in the background after the terminal is closed.
Other commands:

| Command | What it does |
|---|---|
| `./toolbox.sh stop` | Stop the app |
| `./toolbox.sh restart` | Stop, then start |
| `./toolbox.sh status` | Show whether the app is running |
| `./toolbox.sh logs` | Show the last 100 lines of the server log (`.run/server.log`) |
| `./toolbox.sh install-shortcut` | Add **Local Toolbox** to the desktop application menu (Linux) |
| `./toolbox.sh uninstall-shortcut` | Remove it from the menu |

After `install-shortcut` the app starts from the menu like any other program; right-click the
menu entry for **Stop Local Toolbox**. Use another port with `TOOLBOX_PORT=8090 ./toolbox.sh`.

## Manual run (without the launcher)
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```
Then open http://127.0.0.1:8080.

## Tests
```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

## License
The code in this repository is released under the [MIT License](LICENSE).

It depends on third-party packages that have their own licenses. NiceGUI, Pillow, openpyxl
and pdf2docx are MIT-style. PyMuPDF is licensed under the
[GNU AGPL 3.0](https://www.gnu.org/licenses/agpl-3.0.html) (or a commercial license from
Artifex). Using the app yourself is fine; if you distribute it together with PyMuPDF, or offer it
to others over a network, the AGPL terms apply to that combined work.
