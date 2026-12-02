import os
from pathlib import Path
from nicegui import ui

from pydag.agents.ui.datamodel.formula_ui import HomeUi
from pydag.services.datamodel.formula_registries import FormulaRegistry


def test_000():
    registry = FormulaRegistry(model_sources=[os.path.dirname(__file__)])
    port = 8080
    os.environ.setdefault("NICEGUI_SCREEN_TEST_PORT", f"{port}")
            
    HomeUi(registry).register('/')
    favicon = Path(__file__).resolve().parents[3] / 'docs' / 'favicon.png'
    ui.run(title='Formula Registry', host='127.0.0.1', port=port,
           favicon=str(favicon), reload=False, show=False, language='de')