"""Shared theme, page frame, tool list and the tool-page scaffold.

Layout pattern (like iLovePDF): a big centred "Select file" start screen, then a workspace
with files on the left and a settings sidebar with one big action button on the right, then
a centred result screen with a big download button.
Offline: NiceGUI's built-in Roboto and Material icons only; no external CSS/JS/fonts.
"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass

from nicegui import run, ui

from modules.common import human_size, send_download
from ui import art

APP_NAME = 'Local Toolbox'
PRIMARY = '#2563eb'


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    art: str        # illustration key in ui.art.SCENES
    route: str
    module: str     # module with render()


TOOLS = [
    Tool('Merge PDF', 'Combine several PDFs into one file, in the order you choose.', 'merge_pdf',
         '/merge-pdf', 'modules.merge_pdf.page'),
    Tool('Split PDF', 'Take out the pages you need, or save every page as its own PDF.', 'split_pdf',
         '/split-pdf', 'modules.split_pdf.page'),
    Tool('Compress PDF', 'Make PDFs smaller by shrinking the images inside them.', 'compress_pdf',
         '/compress-pdf', 'modules.compress_pdf.page'),
    Tool('Rotate PDF', 'Turn pages that were scanned sideways or upside down.', 'rotate_pdf',
         '/rotate-pdf', 'modules.rotate_pdf.page'),
    Tool('PDF to Word', 'Turn a PDF into an editable Word document (.docx).', 'pdf_to_word',
         '/pdf-to-word', 'modules.pdf_to_word.page'),
    Tool('PDF to image', 'Turn every page of a PDF into a JPG or PNG image.', 'pdf_to_image',
         '/pdf-to-image', 'modules.pdf_to_image.page'),
    Tool('Image to PDF', 'Combine photos and images into a single PDF.', 'image_to_pdf',
         '/image-to-pdf', 'modules.image_to_pdf.page'),
    Tool('CSV to Excel', 'Convert CSV to Excel without breaking IDs or phone numbers.', 'csv_to_excel',
         '/csv-to-excel', 'modules.csv_to_excel.page'),
    Tool('Excel to CSV', 'Save a sheet, or every sheet, of an Excel workbook as CSV.', 'excel_to_csv',
         '/excel-to-csv', 'modules.excel_to_csv.page'),
    Tool('Compress images', 'Make JPG, PNG and WEBP files smaller while keeping them sharp.',
         'image_compress', '/compress-images', 'modules.image_compress.page'),
    Tool('Resize image', 'Change the width and height of images in pixels or percent.', 'image_resize',
         '/resize-image', 'modules.image_resize.page'),
]
TOOLS_BY_ROUTE = {t.route: t for t in TOOLS}

_CSS = '''
:root { --soft-shadow: 0 1px 2px rgba(15, 23, 42, .04), 0 8px 24px -14px rgba(15, 23, 42, .14);
  --soft-shadow-hover: 0 2px 4px rgba(15, 23, 42, .05), 0 20px 40px -18px rgba(15, 23, 42, .28); }
.soft { background: #fff; border: 1px solid #eef0f4; box-shadow: var(--soft-shadow); }
.heading { font-weight: 800; letter-spacing: -0.025em; }
.tool-card { border-radius: 24px; transition: transform .2s ease-out, box-shadow .2s ease-out; }
.tool-card:hover { transform: translateY(-4px); box-shadow: var(--soft-shadow-hover); }
.soft-field.q-field--outlined .q-field__control { border-radius: 999px; background: #fff; box-shadow: var(--soft-shadow); }
.soft-field.q-field--outlined .q-field__control:before { border-color: #eef0f4; }
.q-field--outlined .q-field__control { border-radius: 12px; }
.q-btn-group { border-radius: 12px; overflow: hidden; }
.q-btn { border-radius: 12px; }
.pick-zone.dragging { background: #eff6ff; outline: 3px dashed var(--q-primary); outline-offset: -12px; }
.big-btn.q-btn { font-size: 20px; font-weight: 700; padding: 14px 44px; border-radius: 16px;
  box-shadow: 0 10px 24px -12px rgba(37, 99, 235, .6); }
.action-btn.q-btn { font-size: 18px; font-weight: 700; padding: 12px 0; border-radius: 14px; }
.q-btn:active { transform: scale(.98); }
.hidden-upload { position: absolute; width: 1px; height: 1px; overflow: hidden; opacity: 0; }
@media (prefers-reduced-motion: reduce) {
  .tool-card { transition: none; } .tool-card:hover, .q-btn:active { transform: none; } }
'''


def apply_theme() -> None:
    ui.colors(primary=PRIMARY, positive='#16a34a', negative='#dc2626', warning='#d97706')
    ui.query('body').classes('bg-gray-50 text-gray-800')
    ui.add_css(_CSS)
    ui.button.default_props('unelevated no-caps')


@contextmanager
def frame(back: bool = True):  # back kept for API compatibility; the logo always goes home
    """Theme + header. Yields a full-width column; pages set their own max width."""
    apply_theme()
    with ui.header().classes('bg-white text-gray-800 border-b border-gray-100 shadow-none '
                             'px-4 sm:px-6 py-2 items-center gap-6'):
        with ui.link(target='/').classes('flex items-center gap-2 no-underline text-gray-900'):
            ui.html(art.logo('30px'))
            ui.label(APP_NAME).classes('text-lg heading')
        ui.space()
        ui.icon('lock').classes('text-lg text-gray-400').tooltip('Offline, files stay on this computer')
    with ui.column().classes('w-full gap-0 p-0') as content:
        yield content


def illustration(tool: Tool, width: str = '100%') -> None:
    ui.html(art.scene(tool.art, width))


def soft_icon(icon: str, hue: str, size: str = 'w-10 h-10', icon_size: str = 'text-xl',
              radius: str = 'rounded-xl') -> None:
    with ui.element('div').classes(f'{size} {radius} bg-{hue}-100 grid place-items-center flex-none'):
        ui.icon(icon).classes(f'text-{hue}-600 {icon_size}')


# ------------------------------------------------------------------ tool page scaffold
class ToolPage:
    """Start screen -> workspace (files + settings sidebar) -> result screen."""

    def __init__(self, route: str, *, accept: str, on_upload: Callable, action_text: str,
                 on_action: Callable, pick_text: str, multiple: bool = False,
                 max_file_size: int | None = None) -> None:
        self.tool = TOOLS_BY_ROUTE[route]
        self._file: tuple[bytes, str, str] | None = None

        # hidden uploader, driven by the big button and by drag & drop
        self.upload = ui.upload(multiple=multiple, auto_upload=True, max_file_size=max_file_size,
                                max_files=None if multiple else 1, on_upload=on_upload,
                                on_multi_upload=lambda: self.upload.reset(),
                                on_rejected=lambda: ui.notify(
                                    'File rejected. Check the file type and size.', type='negative'))
        self.upload.props(f'accept="{accept}"').classes('hidden-upload')
        pick = f'runMethod({self.upload.id}, "pickFiles", [])'
        add = f'(e) => {{ e.currentTarget.classList.remove("dragging"); ' \
              f'runMethod({self.upload.id}, "addFiles", [e.dataTransfer.files]); }}'

        # 1) start screen
        with ui.column().classes('pick-zone w-full items-center text-center gap-4 px-4 py-20 '
                                 'min-h-[70vh]') as self.start:
            illustration(self.tool, '300px')
            ui.label(self.tool.name).classes('text-4xl sm:text-6xl heading text-gray-900')
            ui.label(self.tool.description).classes('text-lg sm:text-xl text-gray-500 max-w-2xl')
            ui.button(pick_text, on_click=lambda: ui.run_javascript(pick)) \
                .classes('big-btn mt-6').props('size=lg')
            ui.label('or drop files here').classes('text-gray-500')
        for el in (self.start,):
            el.on('dragover.prevent', js_handler='(e) => e.currentTarget.classList.add("dragging")')
            el.on('dragleave', js_handler='(e) => e.currentTarget.classList.remove("dragging")')
            el.on('drop.prevent', js_handler=add)

        # 2) workspace
        with ui.element('div').classes('w-full max-w-6xl mx-auto px-4 py-6 grid grid-cols-1 '
                                       'lg:grid-cols-[1fr_340px] gap-6 items-start') as self.work:
            with ui.column().classes('gap-3 min-w-0 w-full'):
                with ui.row().classes('w-full items-center justify-between'):
                    ui.label(self.tool.name).classes('text-2xl heading text-gray-900')
                    if multiple:
                        ui.button('Add files', icon='add', on_click=lambda: ui.run_javascript(pick)) \
                            .props('outline')
                self.files = ui.column().classes('w-full gap-2')
            with ui.column().classes('soft rounded-3xl p-6 gap-5 w-full '
                                     'lg:sticky lg:top-20'):
                ui.label('Settings').classes('text-lg heading')
                self.settings = ui.column().classes('w-full gap-4')
                self.button = ui.button(action_text, on_click=on_action) \
                    .classes('action-btn w-full mt-2')
        self.work.on('dragover.prevent', js_handler='() => {}')
        self.work.on('drop.prevent', js_handler=add)
        self.work.visible = False

        # 3) result screen
        with ui.column().classes('w-full items-center text-center gap-3 px-4 py-20') as self.result:
            soft_icon('check', 'green', 'w-20 h-20', 'text-5xl', 'rounded-full')
            ui.label('Your file is ready').classes('text-3xl sm:text-5xl heading text-gray-900 mt-2')
            self.result_name = ui.label().classes('text-gray-600 break-all')
            with ui.row().classes('soft rounded-3xl gap-10 justify-center px-10 py-5 my-3'):
                for attr, caption in (('before_label', 'Before'), ('after_label', 'After')):
                    with ui.column().classes('items-center gap-0'):
                        setattr(self, attr, ui.label().classes('text-2xl heading tabular-nums'))
                        ui.label(caption).classes('text-sm text-gray-500')
            self.result_note = ui.label().classes('text-gray-500')
            ui.button('Download', icon='download', on_click=self._download).classes('big-btn mt-2')
            ui.button('Start over', icon='refresh',
                      on_click=lambda: ui.navigate.to(self.tool.route)).props('flat')
        self.result.visible = False

    def show_workspace(self, has_files: bool = True) -> None:
        self.start.visible = not has_files
        self.work.visible = has_files
        self.result.visible = False

    def show_result(self, filename: str, data: bytes, mime: str, before: int, note: str = '') -> None:
        self._file = (data, filename, mime)
        after = len(data)
        self.result_name.text = filename
        self.before_label.text = human_size(before)
        pct = f' ({(after - before) / before * 100:+.0f}%)' if before else ''
        self.after_label.text = human_size(after) + pct
        self.result_note.text = note
        self.result_note.visible = bool(note)
        self.start.visible = self.work.visible = False
        self.result.visible = True

    def _download(self) -> None:
        if self._file:
            data, filename, mime = self._file
            send_download(data, filename, mime)

    async def run(self, errors: tuple[type[Exception], ...], fn: Callable, *args) -> object | None:
        """Run fn in a worker thread: spinner on the button, plain-English error notices."""
        self.button.props('loading')
        self.button.disable()
        try:
            return await run.io_bound(fn, *args)
        except errors as exc:
            ui.notify(str(exc), type='negative')
        except Exception:  # noqa: BLE001 - unexpected; keep the app usable
            ui.notify('Something went wrong while processing the file. Try another file.', type='negative')
        finally:
            self.button.props(remove='loading')
            self.button.enable()
        return None


def setting(label: str):
    """A labelled settings row inside the sidebar."""
    col = ui.column().classes('w-full gap-1')
    with col:
        ui.label(label).classes('text-sm font-semibold text-gray-700')
    return col


def file_row(kind: str, name: str, meta: str | None):
    """A white file row. Use as a context manager to append buttons; exposes name_label/meta_label."""
    row = ui.row().classes('soft w-full items-center gap-3 no-wrap rounded-2xl p-3')
    with row:
        ui.html(art.file_icon(kind)).classes('flex-none')
        with ui.column().classes('grow gap-0 min-w-0'):
            row.name_label = ui.label(name).classes('font-medium truncate w-full')
            row.meta_label = None
            if meta is None:
                ui.spinner()
            else:
                row.meta_label = ui.label(meta).classes('text-xs text-gray-500')
    return row
