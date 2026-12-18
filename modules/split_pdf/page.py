"""Tool page: Split PDF."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import human_size, plural, read_upload
from modules.split_pdf import core
from ui import theme

TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def render() -> None:
    state: dict = {'data': None, 'name': ''}

    async def on_upload(e) -> None:
        name, data = await read_upload(e)
        try:
            count = await run.io_bound(core.page_count, data, name)
        except core.SplitError as exc:
            ui.notify(str(exc), type='negative')
            return
        state.update(data=data, name=name)
        row.name_label.text = name
        row.meta_label.text = f'{plural(count, "page")}, {human_size(len(data))}'
        page.show_workspace()

    async def do_split() -> None:
        res = await page.run((core.SplitError,), core.split, state['data'], state['name'],
                             page_range.value, mode.value)
        if res:
            filename, data, mime = res
            note = 'Selected pages in one PDF.' if mode.value == 'extract' else 'One PDF per page, in a ZIP file.'
            page.show_result(filename, data, mime, len(state['data']), note)

    page = theme.ToolPage('/split-pdf', accept='.pdf,application/pdf', on_upload=on_upload,
                          action_text='Split PDF', on_action=do_split, pick_text='Select PDF file',
                          max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        row = theme.file_row('pdf', '', '')

    with page.settings:
        with theme.setting('Output'):
            mode = ui.toggle({'extract': 'One PDF', 'each': 'PDF per page'}, value='extract') \
                .props(TOGGLE).classes('w-full')
        with theme.setting('Pages'):
            page_range = ui.input(placeholder='All pages') \
                .props('outlined dense clearable hint="Example: 1-3, 5 or 4- or -2"').classes('w-full')
