"""Tool page: Image to PDF."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import data_url, human_size, plural, read_upload, safe_stem
from modules.image_to_pdf import core
from ui import theme

ACCEPT = ','.join('.' + e for e in core.ALLOWED_EXT)
TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def render() -> None:
    items: list[dict] = []

    async def on_upload(e) -> None:
        # Reserve the slot before any await so items keep the order they were selected in.
        item = {'name': e.file.name, 'data': b'', 'thumb': None}
        items.append(item)
        refresh()
        try:
            item['name'], item['data'] = await read_upload(e)
            item['thumb'] = data_url(await run.io_bound(core.thumbnail, item['data']))
        except core.ImageError as exc:
            ui.notify(f'{item["name"]}: {exc}', type='negative')
            if item in items:
                items.remove(item)
        refresh()

    def move(i: int, delta: int) -> None:
        j = i + delta
        if 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            refresh()

    def remove(i: int) -> None:
        items.pop(i)
        refresh()

    def refresh() -> None:
        page.show_workspace(bool(items))
        file_list.refresh()

    @ui.refreshable
    def file_list() -> None:
        if not items:
            return
        ui.label(f'{plural(len(items), "image")}. The order below is the page order in the PDF.') \
            .classes('text-sm text-gray-500')
        for i, it in enumerate(items):
            with ui.row().classes('soft w-full items-center gap-3 no-wrap rounded-2xl p-2'):
                ui.label(str(i + 1)).classes('w-6 text-center text-sm font-semibold text-gray-500')
                with ui.element('div').classes('w-14 h-14 flex-none grid place-items-center '
                                               'bg-gray-100 rounded-xl overflow-hidden'):
                    if it['thumb']:
                        ui.image(it['thumb']).classes('w-14 h-14').props('fit=contain')
                    else:
                        ui.spinner()
                with ui.column().classes('grow gap-0 min-w-0'):
                    ui.label(it['name']).classes('font-medium truncate w-full')
                    ui.label(human_size(len(it['data']))).classes('text-xs text-gray-500')
                ui.button(icon='arrow_upward', on_click=lambda i=i: move(i, -1)) \
                    .props('flat round dense color=grey-8').mark(f'naik-{i}') \
                    .tooltip('Move up').set_enabled(i > 0)
                ui.button(icon='arrow_downward', on_click=lambda i=i: move(i, 1)) \
                    .props('flat round dense color=grey-8').mark(f'turun-{i}') \
                    .tooltip('Move down').set_enabled(i < len(items) - 1)
                ui.button(icon='close', on_click=lambda i=i: remove(i)) \
                    .props('flat round dense color=grey-8').mark(f'hapus-{i}').tooltip('Remove')

    async def convert() -> None:
        if any(it['thumb'] is None for it in items):
            ui.notify('Wait until all images have finished loading.', type='warning')
            return
        pdf = await page.run((core.ImageError,), core.images_to_pdf,
                             [(it['name'], it['data']) for it in items],
                             page_size.value, orientation.value, float(margin.value))
        if pdf:
            name = f'{safe_stem(items[0]["name"], "images")}.pdf' if len(items) == 1 else 'images.pdf'
            page.show_result(name, pdf, 'application/pdf', sum(len(it['data']) for it in items),
                             f'{plural(len(items), "page")}.')

    page = theme.ToolPage('/image-to-pdf', accept=ACCEPT, on_upload=on_upload,
                          action_text='Create PDF', on_action=convert, pick_text='Select images',
                          multiple=True, max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        file_list()

    with page.settings:
        with theme.setting('Page size'):
            page_size = ui.toggle({'original': 'Fit image', 'a4': 'A4'}, value='original') \
                .props(TOGGLE).classes('w-full')
        with ui.column().classes('w-full gap-4') as a4_opts:
            with theme.setting('Orientation'):
                orientation = ui.toggle({'portrait': 'Portrait', 'landscape': 'Landscape',
                                         'auto': 'Auto'}, value='portrait').props(TOGGLE).classes('w-full')
            with theme.setting('Margin'):
                margin = ui.toggle({0: 'None', 10: '10 mm', 20: '20 mm'}, value=10) \
                    .props(TOGGLE).classes('w-full')
        a4_opts.bind_visibility_from(page_size, 'value', value='a4')
