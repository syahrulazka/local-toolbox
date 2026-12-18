"""Tool page: PDF to Word."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import human_size, plural, read_upload
from modules.pdf_to_word import core
from ui import theme


def render() -> None:
    state: dict = {'data': None, 'name': ''}

    async def on_upload(e) -> None:
        name, data = await read_upload(e)
        try:
            count = await run.io_bound(core.page_count, data, name)
        except core.WordError as exc:
            ui.notify(str(exc), type='negative')
            return
        state.update(data=data, name=name)
        row.name_label.text = name
        row.meta_label.text = f'{plural(count, "page")}, {human_size(len(data))}'
        page.show_workspace()

    async def do_convert() -> None:
        res = await page.run((core.WordError,), core.convert, state['data'], state['name'], page_range.value)
        if res:
            note = f'{plural(res.pages, "page")} converted.'
            if not res.has_text:
                note += ' No selectable text was found (scanned PDF?), so pages were added as images.'
            page.show_result(res.filename, res.data, core.DOCX_MIME, len(state['data']), note)

    page = theme.ToolPage('/pdf-to-word', accept='.pdf,application/pdf', on_upload=on_upload,
                          action_text='Convert to Word', on_action=do_convert, pick_text='Select PDF file',
                          max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        row = theme.file_row('pdf', '', '')

    with page.settings:
        with theme.setting('Pages'):
            page_range = ui.input(placeholder='All pages') \
                .props('outlined dense clearable hint="Example: 1-3, 5 or 4- or -2"').classes('w-full')
        ui.label('Text becomes editable. Scanned PDFs come out as images, because there is no text to read.') \
            .classes('text-sm text-gray-600')
