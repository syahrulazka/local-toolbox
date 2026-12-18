"""Tool page: Merge PDF."""
from __future__ import annotations

from nicegui import run, ui

from modules.common import human_size, plural, read_upload
from modules.merge_pdf import core
from ui import theme


def render() -> None:
    items: list[dict] = []

    async def on_upload(e) -> None:
        # Reserve the slot before any await so files keep the order they were selected in.
        item = {'name': e.file.name, 'data': b'', 'pages': None}
        items.append(item)
        refresh()
        try:
            item['name'], item['data'] = await read_upload(e)
            item['pages'] = await run.io_bound(core.page_count, item['data'], item['name'])
        except core.MergeError as exc:
            ui.notify(str(exc), type='negative')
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
        ui.label(f'{plural(len(items), "file")}. They are merged in the order below.') \
            .classes('text-sm text-gray-500')
        for i, it in enumerate(items):
            meta = None if it['pages'] is None else \
                f'{plural(it["pages"], "page")}, {human_size(len(it["data"]))}'
            with theme.file_row('pdf', it['name'], meta):
                ui.button(icon='arrow_upward', on_click=lambda i=i: move(i, -1)) \
                    .props('flat round dense color=grey-8').mark(f'naik-{i}') \
                    .tooltip('Move up').set_enabled(i > 0)
                ui.button(icon='arrow_downward', on_click=lambda i=i: move(i, 1)) \
                    .props('flat round dense color=grey-8').mark(f'turun-{i}') \
                    .tooltip('Move down').set_enabled(i < len(items) - 1)
                ui.button(icon='close', on_click=lambda i=i: remove(i)) \
                    .props('flat round dense color=grey-8').mark(f'hapus-{i}').tooltip('Remove')

    async def merge() -> None:
        if any(it['pages'] is None for it in items):
            ui.notify('Wait until all files have finished loading.', type='warning')
            return
        pdf = await page.run((core.MergeError,), core.merge, [(it['name'], it['data']) for it in items])
        if pdf:
            total = sum(it['pages'] for it in items)
            page.show_result('merged.pdf', pdf, 'application/pdf', sum(len(it['data']) for it in items),
                             f'{plural(total, "page")} from {plural(len(items), "file")}.')

    page = theme.ToolPage('/merge-pdf', accept='.pdf,application/pdf', on_upload=on_upload,
                          action_text='Merge PDF', on_action=merge, pick_text='Select PDF files',
                          multiple=True, max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        file_list()

    with page.settings:
        ui.label('Use the arrows to set the order. Password-protected PDFs need to be unlocked first.') \
            .classes('text-sm text-gray-600')
