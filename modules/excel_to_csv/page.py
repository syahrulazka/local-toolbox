"""Tool page: Excel to CSV."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import human_size, plural, read_upload
from modules.excel_to_csv import core
from ui import theme

TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def render() -> None:
    state: dict = {'data': None, 'name': ''}

    async def on_upload(e) -> None:
        name, data = await read_upload(e)
        try:
            names = await run.io_bound(core.sheet_names, data, name)
        except core.ExcelError as exc:
            ui.notify(str(exc), type='negative')
            return
        state.update(data=data, name=name)
        row.name_label.text = name
        row.meta_label.text = f'{plural(len(names), "sheet")}, {human_size(len(data))}'
        options = {n: n for n in names}
        if len(names) > 1:
            options = {core.ALL_SHEETS: 'All sheets (ZIP)', **options}
        sheet.set_options(options, value=names[0])
        sheet_box.visible = len(names) > 1
        page.show_workspace()

    async def convert() -> None:
        res = await page.run((core.ExcelError,), core.convert, state['data'], state['name'],
                             sheet.value, separator.value, encoding.value == 'bom')
        if res:
            note = f'{plural(res.rows, "row")}'
            note += f' from {plural(res.sheets, "sheet")}.' if res.sheets > 1 else '.'
            page.show_result(res.filename, res.data, res.mime, len(state['data']), note)

    page = theme.ToolPage('/excel-to-csv', accept='.xlsx,.xlsm', on_upload=on_upload,
                          action_text='Convert to CSV', on_action=convert, pick_text='Select Excel file',
                          max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        row = theme.file_row('sheet', '', '')

    with page.settings:
        with theme.setting('Sheet') as sheet_box:
            sheet = ui.select({}).props('outlined dense').classes('w-full')
        sheet_box.visible = False
        with theme.setting('Separator'):
            separator = ui.toggle({'comma': 'Comma', 'semicolon': 'Semicolon', 'tab': 'Tab'},
                                  value='comma').props(TOGGLE).classes('w-full')
        with theme.setting('Encoding'):
            encoding = ui.toggle({'utf8': 'UTF-8', 'bom': 'UTF-8 for Excel'}, value='utf8') \
                .props(TOGGLE).classes('w-full')
        with ui.column().classes('gap-2 text-sm text-gray-600'):
            for text in ('Formulas are saved as their results',
                         'Dates become YYYY-MM-DD, numbers keep full precision',
                         'Semicolon uses a decimal comma (1234,5)',
                         '"UTF-8 for Excel" keeps accents and symbols correct when the CSV is opened in Excel'):
                with ui.row().classes('gap-2 no-wrap items-start'):
                    ui.icon('check').classes('text-lg text-green-600')
                    ui.label(text)
