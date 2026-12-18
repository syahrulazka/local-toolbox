"""Local Toolbox: offline file tools.

Run:  .venv/bin/python main.py   then open http://127.0.0.1:8080
The server listens on 127.0.0.1 only (not reachable from the network).
"""
from __future__ import annotations

import importlib
import os
from pathlib import Path

from nicegui import ui

from ui import theme

HOST = '127.0.0.1'
PORT = int(os.environ.get('TOOLBOX_PORT', '8080'))
ICON = Path(__file__).parent / 'assets' / 'icon.svg'


@ui.page('/', title=theme.APP_NAME)
def home() -> None:
    with theme.frame(back=False):
        with ui.column().classes('w-full max-w-6xl mx-auto px-4 pt-14 pb-16 gap-10'):
            with ui.column().classes('w-full items-center text-center gap-4'):
                ui.label('What do you want to do?').classes('text-5xl sm:text-6xl heading text-gray-900')
                ui.label('Convert, combine and compress PDFs, images and CSV files. '
                         'Everything runs on this laptop, no internet needed.') \
                    .classes('text-lg sm:text-xl text-gray-500 max-w-2xl')
                search = ui.input(placeholder='Search tools, for example PDF or Excel') \
                    .props('outlined clearable').classes('soft-field w-full max-w-xl mt-2')
                with search.add_slot('prepend'):
                    ui.icon('search')

            cards: list[tuple[theme.Tool, ui.link]] = []
            with ui.element('div').classes('grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 w-full'):
                for tool in theme.TOOLS:
                    with ui.link(target=tool.route).classes('no-underline text-inherit') \
                            .mark(f'card{tool.route}') as link:
                        with ui.column().classes('tool-card soft h-full w-full gap-3 p-4'):
                            with ui.element('div').classes('w-full rounded-2xl bg-gray-50 px-6 py-5'):
                                theme.illustration(tool)
                            with ui.column().classes('gap-1 px-2 pb-2'):
                                ui.label(tool.name).classes('text-xl heading text-gray-900')
                                ui.label(tool.description).classes('text-gray-500 leading-relaxed')
                    cards.append((tool, link))
            nothing = ui.label('No tools match. Try another word.') \
                .classes('text-gray-500 text-center w-full')
            nothing.visible = False

        def apply_filter(e) -> None:
            q = (e.value or '').strip().lower()
            shown = 0
            for tool, link in cards:
                match = not q or q in f'{tool.name} {tool.description}'.lower()
                link.visible = match
                shown += match
            nothing.visible = shown == 0

        search.on_value_change(apply_filter)


def _register(tool: theme.Tool) -> None:
    module = importlib.import_module(tool.module)

    @ui.page(tool.route, title=f'{tool.name} | {theme.APP_NAME}')
    def page() -> None:
        with theme.frame():
            module.render()


for _tool in theme.TOOLS:
    _register(_tool)


if __name__ in {'__main__', '__mp_main__'}:
    ui.run(host=HOST, port=PORT, title=theme.APP_NAME, reload=False, show=False,
           language='en-US', reconnect_timeout=30, favicon=ICON)
