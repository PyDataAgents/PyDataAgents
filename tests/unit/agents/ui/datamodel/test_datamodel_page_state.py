from pathlib import Path
from types import SimpleNamespace
from unittest.mock import PropertyMock

from nicegui import app

from pydag.agents.ui.datamodel.UIDataModelPage import UIDataModelPage2
from tests.unit.services.datamodel.SimpleDataModel import SimpleDataModel


def _page_with_tab_storage(monkeypatch, storage: dict) -> UIDataModelPage2:
    monkeypatch.setattr(
        type(app.storage),
        "tab",
        PropertyMock(return_value=storage),
    )
    model_path = Path(SimpleDataModel().model_path)
    page = UIDataModelPage2(path="/test-model", model_path=str(model_path))
    page._agent_app = SimpleNamespace(agent=None)
    return page


def test_model_inputs_restore_after_page_reload(monkeypatch):
    storage = {}
    page = _page_with_tab_storage(monkeypatch, storage)
    model = SimpleDataModel(a=12.5)

    page._on_model_compute(model, "a")

    reloaded_model = SimpleDataModel()
    page._restore_model_inputs(reloaded_model)

    assert storage[page._model_state_key()] == {"a": 12.5}
    assert reloaded_model.a == 12.5
    assert reloaded_model.b == 35.0
    assert reloaded_model.c == 47.5


def test_reset_stays_cleared_after_page_reload(monkeypatch):
    storage = {}
    page = _page_with_tab_storage(monkeypatch, storage)
    model = SimpleDataModel(a=12.5)

    page._clear_input_fields(model, [])
    reloaded_model = SimpleDataModel()
    page._restore_model_inputs(reloaded_model)

    assert storage[page._model_state_key()] == {"a": None}
    assert reloaded_model.a is None
    assert reloaded_model.b is None
    assert reloaded_model.c is None
