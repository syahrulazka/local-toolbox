"""Tool page: CSV to Excel."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import human_size, read_upload
from modules.csv_to_excel import core
from ui import theme

DELIM_NAMES = {',': 'comma', ';': 'semicolon', '\t': 'tab', '|': 'pipe'}


def render() -> None:
    items: list[dict] = []

    async def on_upload(e) -> None:
        # Reserve the slot before any await so sheets keep the order files were selected in.
        item = {'name': e.file.name, 'data': b'', 'info': None}
        items.append(item)
        refresh()
        try:
            item['name'], item['data'] = await read_upload(e)
            parsed = await run.io_bound(core.parse_csv, item['data'], item['name'])
        except core.CsvError as exc:
            ui.notify(str(exc), type='negative')
            if item in items:
                items.remove(item)
            refresh()
            return
        item['info'] = (f'{human_size(len(item["data"]))}, {len(parsed.rows)} rows, '
                        f'{DELIM_NAMES[parsed.delimiter]} separated, {parsed.encoding}')
        refresh()

    def remove(i: int) -> None:
        items.pop(i)
        refresh()

    def refresh() -> None:
        page.show_workspace(bool(items))
        file_list.refresh()
        mode_box.visible = len(items) > 1

    @ui.refreshable
    def file_list() -> None:
        for i, it in enumerate(items):
            with theme.file_row('csv', it['name'], it['info']):
                ui.button(icon='close', on_click=lambda i=i: remove(i)) \
                    .props('flat round dense color=grey-8').tooltip('Remove')

    async def convert() -> None:
        if not all(it['info'] for it in items):
            ui.notify('Wait until all files have finished reading.', type='warning')
            return
        res = await page.run((core.CsvError,), core.convert,
                             [(it['name'], it['data']) for it in items], mode.value)
        if res:
            page.show_result(res.filename, res.data, res.mime, sum(len(it['data']) for it in items))

    page = theme.ToolPage('/csv-to-excel', accept='.csv,.txt,text/csv', on_upload=on_upload,
                          action_text='Convert to Excel', on_action=convert, pick_text='Select CSV files',
                          multiple=True, max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        file_list()

    with page.settings:
        with theme.setting('Multiple files') as mode_box:
            mode = ui.radio({'sheets': 'One Excel file, one sheet per CSV',
                             'zip': 'Separate Excel files in one ZIP'}, value='sheets')
        mode_box.visible = False
        with ui.column().classes('gap-2 text-sm text-gray-600'):
            for icon, text in (('check', 'Column separator and encoding are detected automatically'),
                               ('check', 'Codes like 007, 0812… and ID numbers stay intact as text'),
                               ('check', 'Numbers like 1.234,50 are read as numbers')):
                with ui.row().classes('gap-2 no-wrap items-start'):
                    ui.icon(icon).classes('text-lg text-green-600')
                    ui.label(text)
