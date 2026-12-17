"""Tool page: Compress images."""
from __future__ import annotations

from nicegui import ui

from modules.common import human_size, plural, read_upload
from modules.image_compress import core
from ui import theme

ACCEPT = ','.join('.' + e for e in core.ALLOWED_EXT)
TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def _compress_all(files: list[tuple[str, bytes]], level: str, max_side: int | None, fmt: str):
    results = [core.compress(data, name, level, max_side, fmt) for name, data in files]
    return results, core.bundle(results)


def render() -> None:
    items: list[dict] = []

    async def on_upload(e) -> None:
        item = {'name': e.file.name, 'data': None}
        items.append(item)  # reserve the slot before awaiting, keeps selection order
        refresh()
        item['name'], item['data'] = await read_upload(e)
        refresh()

    def remove(i: int) -> None:
        items.pop(i)
        refresh()

    def refresh() -> None:
        page.show_workspace(bool(items))
        file_list.refresh()

    @ui.refreshable
    def file_list() -> None:
        for i, it in enumerate(items):
            meta = None if it['data'] is None else human_size(len(it['data']))
            with theme.file_row('image', it['name'], meta):
                ui.button(icon='close', on_click=lambda i=i: remove(i)) \
                    .props('flat round dense color=grey-8').tooltip('Remove')

    async def compress() -> None:
        if any(it['data'] is None for it in items):
            ui.notify('Wait until all images have finished loading.', type='warning')
            return
        out = await page.run((core.CompressError,), _compress_all,
                             [(it['name'], it['data']) for it in items],
                             level.value, max_side.value or None, fmt.value)
        if out:
            results, (filename, data, mime) = out
            kept = sum(r.kept_original for r in results)
            note = (f'{plural(kept, "image")} already optimal; original kept.') if kept else ''
            page.show_result(filename, data, mime, sum(len(it['data']) for it in items), note)

    page = theme.ToolPage('/compress-images', accept=ACCEPT, on_upload=on_upload,
                          action_text='Compress images', on_action=compress, pick_text='Select images',
                          multiple=True, max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        file_list()

    with page.settings:
        with theme.setting('Compression level'):
            level = ui.toggle({'ringan': 'Light', 'rekomendasi': 'Recommended', 'ekstrem': 'Maximum'},
                              value='rekomendasi').props(TOGGLE).classes('w-full')
        with theme.setting('Longest side'):
            max_side = ui.select({0: 'Original size', 3840: '3840 px', 1920: '1920 px', 1280: '1280 px'},
                                 value=0).props('outlined dense').classes('w-full')
        with theme.setting('Output format'):
            fmt = ui.toggle({'sama': 'Same', 'jpg': 'JPG', 'webp': 'WEBP', 'png': 'PNG'},
                            value='sama').props(TOGGLE).classes('w-full')
