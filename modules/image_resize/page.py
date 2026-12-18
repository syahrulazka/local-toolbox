"""Tool page: Resize image."""
from __future__ import annotations

import io

from nicegui import run, ui
from PIL import Image

from modules.common import human_size, plural, read_upload
from modules.image_resize import core
from ui import theme

ACCEPT = ','.join('.' + e for e in core.ALLOWED_EXT)
TOGGLE = 'spread no-caps unelevated toggle-color=primary'


def _dimensions(data: bytes) -> tuple[int, int] | None:
    """Upright (width, height) from the header only, or None if it is not an image."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            w, h = img.size
            if img.getexif().get(0x0112) in (5, 6, 7, 8):  # rotated 90 degrees by EXIF
                w, h = h, w
            return w, h
    except Exception:  # noqa: BLE001 - core.resize reports the real error later
        return None


def _resize_all(files: list[tuple[str, bytes]], size: dict):
    results = [core.resize(data, name, **size) for name, data in files]
    return results, core.bundle(results)


def _px(v) -> int | None:
    return int(v) if v else None


def render() -> None:
    items: list[dict] = []

    async def on_upload(e) -> None:
        item = {'name': e.file.name, 'data': None, 'dims': None}
        items.append(item)  # reserve the slot before awaiting, keeps selection order
        refresh()
        item['name'], item['data'] = await read_upload(e)
        item['dims'] = await run.io_bound(_dimensions, item['data'])
        refresh()

    def remove(i: int) -> None:
        items.pop(i)
        refresh()

    def refresh() -> None:
        page.show_workspace(bool(items))
        file_list.refresh()
        dims = items[0]['dims'] if len(items) == 1 else None
        width.props(f'placeholder="{dims[0]}"' if dims else 'placeholder="Auto"')
        height.props(f'placeholder="{dims[1]}"' if dims else 'placeholder="Auto"')

    @ui.refreshable
    def file_list() -> None:
        for i, it in enumerate(items):
            meta = None
            if it['data'] is not None:
                meta = human_size(len(it['data']))
                if it['dims']:
                    meta += f', {it["dims"][0]} × {it["dims"][1]} px'
            with theme.file_row('image', it['name'], meta):
                ui.button(icon='close', on_click=lambda i=i: remove(i)) \
                    .props('flat round dense color=grey-8').tooltip('Remove')

    async def do_resize() -> None:
        if any(it['data'] is None for it in items):
            ui.notify('Wait until all images have finished loading.', type='warning')
            return
        if mode.value == 'percent':
            size = {'percent': percent.value}
        else:
            size = {'width': _px(width.value), 'height': _px(height.value), 'keep_ratio': keep.value}
        out = await page.run((core.ResizeError,), _resize_all,
                             [(it['name'], it['data']) for it in items], size)
        if out:
            results, (filename, data, mime) = out
            if len(results) == 1:
                (ow, oh), (nw, nh) = results[0].old_size, results[0].new_size
                note = f'{ow} × {oh} px → {nw} × {nh} px'
            else:
                note = f'{plural(len(results), "image")} resized.'
            page.show_result(filename, data, mime, sum(len(it['data']) for it in items), note)

    page = theme.ToolPage('/resize-image', accept=ACCEPT, on_upload=on_upload,
                          action_text='Resize images', on_action=do_resize, pick_text='Select images',
                          multiple=True, max_file_size=core.MAX_FILE_SIZE)
    with page.files:
        file_list()

    with page.settings:
        with theme.setting('Resize by'):
            mode = ui.toggle({'pixels': 'Pixels', 'percent': 'Percentage'}, value='pixels') \
                .props(TOGGLE).classes('w-full')
        with ui.column().classes('w-full gap-3').bind_visibility_from(mode, 'value', value='pixels'):
            with ui.row().classes('w-full gap-3 no-wrap'):
                width = ui.number('Width', min=1, max=core.MAX_SIDE, precision=0) \
                    .props('outlined dense suffix=px').classes('grow')
                height = ui.number('Height', min=1, max=core.MAX_SIDE, precision=0) \
                    .props('outlined dense suffix=px').classes('grow')
            keep = ui.checkbox('Keep aspect ratio', value=True)
            ui.label('Fill in one side and the other follows. With both, the image fits inside that box.') \
                .classes('text-xs text-gray-500').bind_visibility_from(keep, 'value')
        with ui.column().classes('w-full gap-2').bind_visibility_from(mode, 'value', value='percent'):
            percent = ui.number('Size', value=50, min=1, max=core.MAX_PERCENT, precision=0) \
                .props('outlined dense suffix=%').classes('w-full')
            with ui.row().classes('gap-2'):
                for p in (25, 50, 75, 200):
                    ui.button(f'{p}%', on_click=lambda p=p: percent.set_value(p)) \
                        .props('outline dense size=sm').classes('px-2')
