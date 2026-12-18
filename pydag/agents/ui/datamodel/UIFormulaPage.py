from __future__ import annotations

import asyncio
from html import escape
import math
import re
from pathlib import Path
from typing import Mapping
from nicegui import ui
from sympy import latex
import yaml
from dataclasses import asdict, dataclass, field


from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.UIElements import UIPage
<<<<<<< HEAD
from pydag.agents.ui.UIException import UIException
from pydag.services.datamodel.FormulaModels import SymbolInput
=======
from pydag.services.datamodel.FormulaModels import Material, SymbolInput
>>>>>>> develop
from pydag.services.datamodel.FormulaService import FormulaEngine, FormulaService
from pydag.services.datamodel.MaterialRegistry import MaterialRegistry


CSS_HEAD = """
        .formula-theme {
            color: #0A224F;
            background: #E8E8E8;
            min-height: 100vh;
            padding: 24px;
        }
        .formula-theme .q-card {
            border: 1px solid #429FCA;
            border-top: 4px solid #429FCA;
            border-radius: 12px;
            color: #0A224F;
            background: white;
        }
        .formula-theme a { color: #0A224F; }
        .formula-theme a:hover { text-decoration-thickness: 3px; }
        .formula-theme a:focus-visible {
            outline: 3px solid #F28701;
            outline-offset: 4px;
        }
        .formula-theme .formula-muted { color: #0A224F; opacity: 0.8; }
        .formula-theme .formula-tag {
            background: #FEC703;
            color: #0A224F;
            border-radius: 6px;
        }
        .formula-theme .q-field { background: white; border-radius: 4px; }
        .formula-theme .q-field__native,
        .formula-theme .q-field__label { color: #0A224F; }
        .formula-theme .q-tabs {
            background: #0A224F;
            color: #A2DCEC;
            border-radius: 8px;
        }
        .formula-theme .q-tab--active { color: #FEC703; }
        .formula-theme .q-tab__indicator { background: #F28701; }
        .formula-theme .q-tab-panels { color: #0A224F; border-radius: 8px; }
        .formula-theme .formula-action {
            background: #F28701 !important;
            color: #0A224F !important;
            font-weight: 600;
        }
        .formula-theme .formula-equation {
            overflow-x: auto;
            padding: 12px 4px;
            font-size: 1.15rem;
        }
    """

@dataclass
class UIFormulaSearchPage(UIPage):
    """Registry overview linking to the configured formula calculation pages."""

    def __init__(self, formula_service: FormulaService, layout_dir: str | Path | None = None):
        self._formula_service = formula_service
        self._layout_dir = Path(layout_dir) if layout_dir is not None else Path(__file__).parent / 'ui'
        self._routes: dict[str, str] = {}
        self.__post_init__()
          
    def __post_init__(self):
        super().__post_init__()
        self.path = '/formulas/search'

    def register(self, agent_app : AgentApp) -> None:
        """Register this page and each configured formula detail page."""
        self._routes.clear()
        for layout_path in sorted(self._layout_dir.glob('*.yaml')):
            page = UIFormulaPage(
                self._formula_service,
                layout_path
            )
            if page._formula_set_id not in self._routes:
                page.register(agent_app)
                self._routes[page._formula_set_id] = page.path
        super().register(agent_app)

    def _render(self):
        self.add_css_head(CSS_HEAD)
        self.create_header('Formelmodelle')
        ui.label('Formelmodelle').classes('text-2xl font-bold')
        formula_sets = list(self._formula_service.formula_registry.formula_sets().values())
        count = ui.label(f'{len(formula_sets)} Modelle in der Formula Registry')
        cards = []

        def filter_cards(event):
            query = (event.value or '').strip().casefold()
            visible_count = 0
            for card, searchable_text in cards:
                visible = query in searchable_text
                card.set_visibility(visible)
                visible_count += visible
            count.set_text(f'{visible_count} von {len(formula_sets)} Modellen')
            empty.set_visibility(visible_count == 0)

        ui.input(
            'Formelmodelle suchen',
            placeholder='Titel, Beschreibung, Kategorie oder Tag',
            on_change=filter_cards,
        ).props('outlined clearable').classes('w-full')
        empty = ui.label('Keine Formelmodelle gefunden.').classes('formula-muted')
        empty.set_visibility(not formula_sets)
        with ui.grid(columns=4).classes('w-full gap-4 items-stretch'):
            for formula_set in formula_sets:
                searchable_text = ' '.join([
                    formula_set.name or '',
                    formula_set.description_de or '',
                    formula_set.description_en or '',
                    *formula_set.categories,
                    *(formula_set.tags or []),
                ]).casefold()
                with ui.card().classes('w-full min-w-0 h-full') as card:
                    cards.append((card, searchable_text))
                    if formula_set.id in self._routes:
                        ui.link('Berechnung öffnen', self._routes[formula_set.id])
                    image_path = self._layout_dir / f'{formula_set.id}.png'
                    if image_path.is_file():
                        image = ui.image(image_path).props('fit=contain').classes('w-full h-30 rounded')
                        image.props['alt'] = formula_set.name or formula_set.id
                    ui.label(formula_set.name).classes('text-lg font-bold')
                    if formula_set.description_de:
                        ui.label(formula_set.description_de)
                    ui.label(' / '.join(formula_set.categories)).classes('formula-muted')
                    if formula_set.tags:
                        with ui.row().classes('gap-1 flex-wrap'):
                            for tag in formula_set.tags:
                                ui.badge(tag, color=None).classes('text-xs formula-tag')
                    if formula_set.id not in self._routes:
                        ui.label('Für dieses Modell ist noch kein Formular vorhanden.').classes('formula-muted')

@dataclass
class UIFormulaPage(UIPage):
    """Render a configured formula layout as an independent calculation page."""

    def __init__(self, formula_service: FormulaService, yaml_path: str | Path):
        self._formula_service = formula_service
        self._yaml_path = Path(yaml_path)
        self._layout = UIFormulaPage._load_layout(self._yaml_path)
        self._formula_set_id = self._layout['formula_set_id']
        self._formula_set = None
        self._tabs = self._layout.get('tabs')
        self.path = f'/formulas/{self._formula_set_id}'
        super().__post_init__()

    @staticmethod
    def _load_layout(layout_path: str | Path) -> dict:
        with Path(layout_path).open(encoding='utf-8') as stream:
            layout = yaml.safe_load(stream)
        if isinstance(layout, dict) and 'formula_set_id' not in layout:
            ids = layout.get('formula_set_ids')
            if isinstance(ids, list) and len(ids) == 1:
                layout['formula_set_id'] = ids[0]
        if not isinstance(layout, dict) or not isinstance(layout.get('formula_set_id'), str):
            raise ValueError('The layout requires a formula_set_id.')
        return layout
    
    def _validate_layout(self) -> None:
        if not isinstance(self._tabs, list) or not self._tabs:
            raise ValueError('The layout requires a non-empty tabs list.')
        names = set()
        for tab in self._tabs:
            if not isinstance(tab, dict) or not isinstance(tab.get('name'), str) or not tab['name'].strip():
                raise ValueError('Each tab requires a non-empty name.')
            if tab['name'] in names:
                raise ValueError(f"Duplicate tab name: {tab['name']}")
            names.add(tab['name'])
            for role in ('inputs', 'outputs'):
                symbols = tab.get(role)
                if not isinstance(symbols, list) or not symbols or not all(isinstance(s, str) for s in symbols):
                    raise ValueError(f"{tab['name']}: {role} must be a non-empty list of symbols.")
                if len(set(symbols)) != len(symbols):
                    raise ValueError(f"{tab['name']}: duplicate {role}.")
                unknown = set(symbols) - self._formula_set.symbols.keys()
                if unknown:
                    raise ValueError(f"{tab['name']}: unknown symbols: {', '.join(sorted(unknown))}")
            if set(tab['inputs']) & set(tab['outputs']):
                raise ValueError(f"{tab['name']}: a symbol cannot be both input and output.")

    def _solve_tab(self, index: int, values: Mapping[str, float]) -> dict:
        """Validate and submit every input of one tab to FormulaEngine.solve."""
        tab = self._tabs[index]
        if set(values) != set(tab['inputs']):
            raise UIException('Provide exactly the inputs declared for this tab.')
        inputs = {}
        for symbol in tab['inputs']:
            meta = self._formula_set.symbols[symbol]
            raw = values[symbol]
            try:
                value = float(raw)
            except (TypeError, ValueError):
                raise UIException(f'{meta.label_de or symbol}: enter a number.') from None
            if isinstance(raw, bool) or not math.isfinite(value):
                raise UIException(f'{meta.label_de or symbol}: enter a finite number.')
            if meta.options and value not in [option.value for option in meta.options]:
                raise UIException(f'{meta.label_de or symbol}: select a listed option.')
            inputs[symbol] = SymbolInput(value=value, unit=meta.unit)
        targets = {symbol: self._formula_set.symbols[symbol].unit for symbol in tab['outputs']}
        result = FormulaEngine.solve(self._formula_set, inputs, targets)
        if not result or any(symbol not in result for symbol in targets):
            raise UIException('No complete solution. Check the inputs and the formula model.')
        for symbol in targets:
            if not math.isfinite(float(result[symbol]['value'])):
                raise UIException(f'{symbol}: the calculation returned no finite result.')
        return result

    def _render(self):
        self.add_css_head(CSS_HEAD)
        ui.add_head_html(
            r"<script>window.MathJax = {tex: {inlineMath: [['\\(', '\\)']], "
            r"displayMath: [['\\[', '\\]']]}};</script>"
            '<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>'
        )
        self._formula_set = self._formula_service.formula_registry.formula(self._formula_set_id)
        self._validate_layout()
        self.create_header(self._formula_set.name, home_path='/formulas/search')
        ui.label(self._formula_set.name).classes('text-2xl font-bold')
        if self._formula_set.description_de:
            ui.label(self._formula_set.description_de)
        layout_dir = self._yaml_path.parent
        image_path = layout_dir / f'{self._formula_set.id}.png'
        if image_path.is_file():
            image = ui.image(image_path).props('fit=contain').classes('rounded').style('width: 100px; height: 100px')
            image.props['alt'] = self._formula_set.name or self._formula_set.id
        with ui.tabs().classes('w-full') as tabs:
            for index, tab in enumerate(self._tabs):
                ui.tab(str(index), label=tab['name'])
        with ui.tab_panels(tabs, value='0').classes('w-full'):
            for index, tab in enumerate(self._tabs):
                with ui.tab_panel(str(index)):
                    self._render_tab(index, tab)

        ui.separator().classes('w-full').style(
            'height: 2px; margin: 16px 0; background-color: #429FCA; opacity: 1;'
        )
        
        # formula section
        if self._formula_set.formulas:
            with ui.expansion('Formulas', icon='functions').classes('w-full mt-4') as formulas_expansion:
                for index, formula in self._formula_set.formulas.items():
                    title = formula.label_de or formula.label_en or str(formula.equation)
                    with ui.card().classes('w-full') as formula_card:
                        if index == next(iter(self._formula_set.formulas)):
                            formula_card.props('id=first-formula-card tabindex=-1')
                        ui.label(f'{index}. {title}').classes('font-bold')
                        symbol_names = {
                            symbol: f'{base}_{{{subscript}}}'
                            for symbol in formula.equation.free_symbols
                            if '_' in (name := str(symbol))
                            for base, subscript in [name.split('_', 1)]
                            if len(base) == 1 and base.isalpha()
                        }
                        equation = latex(
                            formula.equation,
                            mul_symbol='dot',
                            symbol_names=symbol_names,
                        )
                        ui.html(f'<div class="formula-equation">\\[{equation}\\]</div>', sanitize=False)

            def focus_first_formula(event):
                if event.value:
                    ui.run_javascript('''setTimeout(() => {
                        const card = document.getElementById('first-formula-card');
                        if (card) {
                            card.focus({preventScroll: true});
                            card.scrollIntoView({behavior: 'smooth', block: 'center'});
                        }
                    }, 250)''')

            formulas_expansion.on_value_change(focus_first_formula)
            ui.run_javascript('''(async () => {
                for (let i = 0; i < 50 && !window.MathJax?.typesetPromise; i++) {
                    await new Promise(resolve => setTimeout(resolve, 100));
                }
                if (window.MathJax?.typesetPromise) await window.MathJax.typesetPromise();
            })()''')
            
        if self._formula_set.sources:
            ui.separator().classes('w-full').style(
                'height: 2px; margin: 16px 0; background-color: #429FCA; opacity: 1;'
            )
            with ui.expansion('Sources', icon='link').classes('w-full mt-4') as sources_expansion:
                sources_expansion.props('id=formula-sources-expansion')
                with ui.element('ul').classes('list-disc pl-6'):
                    for source in self._formula_set.sources:
                        with ui.element('li'):
                            source_text = str(source)
                            match = re.search(r'https?://[^\s]+', source_text)
                            if match:
                                url = match.group().rstrip('.,;:)]}')
                                ui.label(source_text[:match.start()])
                                ui.link(url, url, new_tab=True)
                                ui.label(source_text[match.start() + len(url):])
                            else:
                                ui.label(source_text)

            def scroll_sources_into_view(event):
                if event.value:
                    ui.run_javascript('''setTimeout(() => {
                        const expansion = document.getElementById('formula-sources-expansion');
                        if (expansion) expansion.scrollIntoView({behavior: 'smooth', block: 'start'});
                    }, 250)''')

            sources_expansion.on_value_change(scroll_sources_into_view)

    def _render_tab(self, index: int, tab: dict) -> None:
        inputs, outputs = {}, {}
        if tab.get('description_de'):
            ui.label(tab['description_de'])
        with ui.row().classes('w-full items-start'):
            for role, fields in (('inputs', inputs), ('outputs', outputs)):
                with ui.column().classes('flex-1 min-w-64'):
                    ui.label('Inputs' if role == 'inputs' else 'Results').classes('text-lg font-bold')
                    for symbol in tab[role]:
                        meta = self._formula_set.symbols[symbol]
                        label = f'{meta.label_de or symbol} [{meta.unit}]'
                        if role == 'inputs' and meta.options:
                            widget = ui.select({o.value: o.name for o in meta.options}, label=label)
                        else:
                            widget = ui.number(label=label, value=None)
                        widget.classes('w-full')
                        if meta.description_de:
                            widget.tooltip(meta.description_de)
                        if role == 'outputs':
                            widget.props('readonly')
                        fields[symbol] = widget
        error = ui.label('').classes('text-negative').props('role=alert')

        def invalidate():
            for widget in outputs.values():
                widget.set_value(None)
            error.set_text('')

        for widget in inputs.values():
            widget.on_value_change(invalidate)

        async def calculate():
            invalidate()
            button.disable()
            for widget in inputs.values():
                widget.disable()
            try:
                values = {symbol: widget.value for symbol, widget in inputs.items()}
                result = await asyncio.to_thread(self._solve_tab, index, values)
                for symbol, widget in outputs.items():
                    widget.set_value(result[symbol]['value'])
            except Exception as exc:
                error.set_text(f'Calculation failed: {exc}')
            finally:
                button.enable()
                for widget in inputs.values():
                    widget.enable()

        button = ui.button('Submit', on_click=calculate).classes('formula-action')



@dataclass
class UIMaterialPage(UIPage):
    """Browse registered materials with OData filters and nested property details."""

    rows_per_page : int = field(default=15, metadata={"description": ""})
    
    def __init__(self, material_registry: MaterialRegistry):
        self._material_registry = material_registry
        self.__post_init__()

    def __post_init__(self):
        super().__post_init__()
        self.path = '/materials'

    def _render(self):
        self.add_css_head(CSS_HEAD)
        self.create_header('Material Registry', home_path='/')
        ui.label('Material Registry').classes('text-2xl font-bold')
        materials : dict[str, Material] = self._material_registry.materials()
        selected : Material = next(iter(materials.values()), None)

        with ui.row().classes('w-full items-start gap-4'):
            with ui.card().classes('w-1/5 min-w-64'):
                ui.label('Filter').classes('text-lg font-bold')
                ui.label("Use % for any number of characters and _ for one character.").classes('formula-muted')                                
                name_like_input = ui.input(
                    'Material Name',
                    placeholder='%steel%',
                ).props('outlined clearable').classes('w-full')
                
                ui.label('Enter an OData filter expression. Leave empty to show all materials.').classes('formula-muted')                                
                filter_input = ui.input(
                    'OData filter',
                    placeholder="contains(name, 'steel') and mechanical_properties/E/value ge 200 and mechanical_properties/E/value le 210",
                ).props('outlined clearable type=textarea').classes('w-full')
                error = ui.label('').classes('text-negative').props('role=alert')
                with ui.row():
                    search_button = ui.button('Search', icon='search').classes('formula-action')
                    ui.button('Clear', on_click=lambda: (name_like_input.set_value(''), filter_input.set_value(''), run_search())).props('flat')

            with ui.card().classes('flex-1 min-w-64'):
                ui.label('Material details').classes('text-lg font-bold')                
                with ui.card().classes('w-full'):
                    detail = ui.column().classes('w-full')

            with ui.card().classes('w-1/4 min-w-64'):
                ui.label('Search results').classes('text-lg font-bold')
                result_count = ui.label('')
                result_table = ui.table(
                    columns=[
                        {'name': 'name', 'label': 'Name', 'field': 'name', 'align': 'left'},
                        {'name': 'chemical_name', 'label': 'Chemical name', 'field': 'chemical_name', 'align': 'left'},
                        {'name': 'material_number', 'label': 'Material number', 'field': 'material_number', 'align': 'left'},
                    ],
                    rows=[],
                    row_key='id',
                    selection='single',
                    on_select=lambda event: select_table_row(event),
                    pagination={'rowsPerPage': self.rows_per_page},
                ).classes('w-full')

        def display_key(key):
            ui.label(key)

        def render_mechanical_properties(properties):
            rows = []
            for name, metadata in properties.items():
                if not isinstance(metadata, dict) or metadata.get('value') is None:
                    continue
                symbol = name.split('_', 1)
                property_name = escape(symbol[0])
                if len(symbol) == 2:
                    property_name += f'<sub>{escape(symbol[1])}</sub>'
                rows.append({
                    'property': property_name,
                    'value': metadata.get('value'),
                    'unit': metadata.get('unit') or '',
                    'description_en': metadata.get('description_en') or '',
                    'description_de': metadata.get('description_de') or '',
                })
            table = ui.table(
                columns=[
                    {'name': 'property', 'label': 'Property', 'field': 'property', 'align': 'left'},
                    {'name': 'value', 'label': 'Value', 'field': 'value', 'align': 'left'},
                    {'name': 'unit', 'label': 'Unit', 'field': 'unit', 'align': 'left'},
                ],
                rows=rows,
                row_key='property',
                pagination={'rowsPerPage': 0},
            ).classes('w-full')
            table.add_slot('body-cell-property', r'''
                <q-td :props="props">
                    <span v-html="props.value"></span>
                    <q-tooltip v-if="props.row.description_en || props.row.description_de">
                        <div v-if="props.row.description_en">{{ props.row.description_en }}</div>
                        <div v-if="props.row.description_de">{{ props.row.description_de }}</div>
                    </q-tooltip>
                </q-td>
            ''')

        def display_value(value):
            if isinstance(value, dict):
                with ui.card().classes('w-full bg-gray-1'):
                    for key, child in value.items():
                        if child is None or child == {} or child == []:
                            continue
                        if key == 'mechanical_properties' and isinstance(child, dict):
                            ui.label(key).classes('font-bold mt-2')
                            render_mechanical_properties(child)
                            continue
                        if isinstance(child, dict):
                            with ui.row().classes('items-center font-bold mt-2'):
                                display_key(key)
                            display_value(child)
                        elif isinstance(child, list):
                            if key == 'sources':
                                ui.label(key).classes('font-bold mt-2')
                                with ui.column().classes('w-full'):
                                    for source in child:
                                        source_text = str(source)
                                        match = re.search(r'https?://[^\s]+', source_text)
                                        if not match:
                                            ui.label(source_text)
                                            continue
                                        url = match.group().rstrip('.,;:)]}')
                                        ui.label(source_text[:match.start()])
                                        ui.link(url, url, new_tab=True)
                                        ui.label(source_text[match.start() + len(url):])
                            else:
                                ui.label(f"{key}: {', '.join(map(str, child))}")
                        else:
                            ui.label(f'{key}: {child}')
            else:
                ui.label(str(value))

        def show_material(material : Material):
            detail.clear()
            if material is None:
                with detail:
                    ui.label('No material selected.').classes('formula-muted')
                return
            with detail:
                ui.label(material.name or material.id).classes('text-xl font-bold')
                material_details = asdict(material)
                material_details.pop('id', None)
                display_value(material_details)

        def render_results(found : list[Material]):
            nonlocal selected
            result_count.set_text(f'{len(found)} materials')
            if selected not in found:
                selected = found[0] if found else None
                show_material(selected)
            result_table.rows = [
                {
                    'id': material.id,
                    'name': material.name or '',
                    'chemical_name': material.chemical_name_DIN_EN_10027_1 or '',
                    'material_number': material.material_number_DIN_EN_100027_2 or '',
                }
                for material in found
            ]
            result_table.selected = []
            result_table.update()

        def select_table_row(event):
            selection = getattr(event, 'selection', None) or []
            if selection:
                material = materials.get(selection[0].get('id'))
                if material is not None:
                    set_selected(material)

        def set_selected(material : Material):
            nonlocal selected
            selected = material
            show_material(material)

        def run_search():
            try:
                found = self._material_registry.search(filter_input.value or '')
                name_pattern = (name_like_input.value or '').strip()
                if name_pattern:
                    regex = re.compile('^' + re.escape(name_pattern).replace('%', '.*').replace('_', '.') + '$', re.IGNORECASE)
                    found = [material for material in found if regex.match(material.name or '')]
            except (TypeError, ValueError) as exc:
                error.set_text(f'Invalid filter: {exc}')
                return
            error.set_text('')
            render_results(found)

        search_button.on_click(run_search)
        filter_input.on('keydown.enter', lambda _: run_search())
        render_results(list(materials.values()))
