"""Tool page: Rotate PDF."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import human_size, plural, read_upload
from modules.rotate_pdf import core
from ui import theme

TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def render() -> None:
    state: dict = {'data': None, 'name': ''}

    async def on_upload(e) -> None:
        name, data = await read_upload(e)
        try:
            count = await run.io_bound(core.page_count, data, name)
        except core.RotateError as exc:
            ui.notify(str(exc), type='negative')
            return
        state.update(data=data, name=name)
        row.name_label.text = name
        row.meta_label.text = f'{plural(count, "page")}, {human_size(len(data))}'
        page.show_workspace()

    async def do_rotate() -> None:
        res = await page.run((core.RotateError,), core.rotate, state['data'], state['name'],
                             int(angle.value), page_range.value)
        if res:
            filename, data = res
            page.show_result(filename, data, 'application/pdf', len(state['data']))

    page = theme.ToolPage('/rotate-pdf', accept='.pdf,application/pdf', on_upload=on_upload,
                          action_text='Rotate PDF', on_action=do_rotate, pick_text='Select PDF file',
                          max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        row = theme.file_row('pdf', '', '')

    with page.settings:
        with theme.setting('Rotate clockwise'):
            angle = ui.toggle({90: '90°', 180: '180°', 270: '270°'}, value=90).props(TOGGLE).classes('w-full')
        with theme.setting('Pages'):
            page_range = ui.input(placeholder='All pages') \
                .props('outlined dense clearable hint="Example: 1-3, 5 or 4- or -2"').classes('w-full')
