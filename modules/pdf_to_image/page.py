"""Tool page: PDF to image."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import data_url, human_size, plural, read_upload
from modules.pdf_to_image import core
from ui import theme

TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def render() -> None:
    state: dict = {'data': None, 'name': '', 'password': None}

    async def on_upload(e) -> None:
        name, data = await read_upload(e)
        state.update(data=data, name=name, password=None)
        page.show_workspace()
        file_info.text = f'{name}, {human_size(len(data))}'
        thumbs.clear()
        pages_label.text = ''
        if core.needs_password(data):
            pw_row.visible = True
            page.button.disable()
        else:
            pw_row.visible = False
            await load_preview()

    async def unlock() -> None:
        state['password'] = pw_input.value or ''
        await load_preview()

    async def load_preview() -> None:
        thumbs.clear()
        try:
            count = await run.io_bound(core.page_count, state['data'], state['password'])
            pics = await run.io_bound(core.thumbnails, state['data'], state['password'])
        except core.PdfError as exc:
            ui.notify(str(exc), type='negative')
            return
        pw_row.visible = False
        page.button.enable()
        pages_label.text = plural(count, 'page') + (', showing the first 12' if count > 12 else '')
        with thumbs:
            for num, png in pics:
                with ui.column().classes('items-center gap-1'):
                    ui.image(data_url(png)).classes('w-full bg-white rounded-xl soft')
                    ui.label(f'Page {num}').classes('text-xs text-gray-500')

    async def convert() -> None:
        res = await page.run(
            (core.PdfError,), core.convert, state['data'], state['name'], fmt.value,
            int(dpi.value), int(quality.value), page_range.value, state['password'])
        if res:
            note = 'One image.' if res.count == 1 else f'{res.count} images in one ZIP file.'
            page.show_result(res.filename, res.data, res.mime, len(state['data']), note)

    page = theme.ToolPage('/pdf-to-image', accept='.pdf,application/pdf', on_upload=on_upload,
                          action_text='Convert to images', on_action=convert, pick_text='Select PDF file',
                          max_file_size=core.MAX_SIZE)

    with page.files:
        row = theme.file_row('pdf', '', '')
        file_info, pages_label = row.name_label, row.meta_label
        with ui.row().classes('soft items-center gap-2 w-full no-wrap rounded-2xl p-3') as pw_row:
            ui.icon('lock').classes('text-xl text-amber-600')
            pw_input = ui.input('PDF password', password=True, password_toggle_button=True) \
                .props('outlined dense').classes('grow').on('keydown.enter', unlock)
            ui.button('Unlock', on_click=unlock)
        pw_row.visible = False
        thumbs = ui.element('div').classes('grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3 w-full')

    with page.settings:
        with theme.setting('Format'):
            fmt = ui.toggle({'png': 'PNG', 'jpg': 'JPG'}, value='png').props(TOGGLE).classes('w-full')
        with theme.setting('JPG quality') as q_box:
            quality = ui.slider(min=50, max=100, value=90).props('label-always')
        q_box.bind_visibility_from(fmt, 'value', value='jpg')
        with theme.setting('Resolution'):
            dpi = ui.toggle({72: '72 DPI', 150: '150 DPI', 300: '300 DPI'}, value=150) \
                .props(TOGGLE).classes('w-full')
        with theme.setting('Pages'):
            page_range = ui.input(placeholder='All pages') \
                .props('outlined dense clearable hint="Example: 1-3, 5 or 4- or -2"').classes('w-full')
