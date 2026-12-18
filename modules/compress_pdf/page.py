"""Tool page: Compress PDF."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import human_size, plural, read_upload
from modules.compress_pdf import core
from ui import theme

TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def render() -> None:
    state: dict = {'data': None, 'name': ''}

    async def on_upload(e) -> None:
        name, data = await read_upload(e)
        try:
            count = await run.io_bound(core.page_count, data, name)
        except core.CompressError as exc:
            ui.notify(str(exc), type='negative')
            return
        state.update(data=data, name=name)
        row.name_label.text = name
        row.meta_label.text = f'{plural(count, "page")}, {human_size(len(data))}'
        page.show_workspace()

    async def do_compress() -> None:
        res = await page.run((core.CompressError,), core.compress, state['data'], state['name'], level.value)
        if res:
            note = 'This PDF was already compact; the original was kept.' if res.kept_original else ''
            page.show_result(res.filename, res.data, 'application/pdf', len(state['data']), note)

    page = theme.ToolPage('/compress-pdf', accept='.pdf,application/pdf', on_upload=on_upload,
                          action_text='Compress PDF', on_action=do_compress, pick_text='Select PDF file',
                          max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        row = theme.file_row('pdf', '', '')

    with page.settings:
        with theme.setting('Compression level'):
            level = ui.toggle({'light': 'Light', 'recommended': 'Recommended', 'extreme': 'Maximum'},
                              value='recommended').props(TOGGLE).classes('w-full')
        ui.label('Shrinks the images inside the PDF. Text stays sharp.').classes('text-sm text-gray-600')
