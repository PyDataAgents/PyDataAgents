from pathlib import Path

import pytest

from pydag.agents.Agent import Agent
from pydag.agents.ui.UIElements import UIPage
from pydag.agents.ui.datamodel.UIFormulaPage import UIFormulaPage, UIFormulaSearchPage
from pydag.services.datamodel.FormulaRegistry import FormulaRegistry
from pydag.services.datamodel.FormulaService import FormulaService


def test_formula_page_calculates_with_the_formula_service(tmp_path: Path):
    formula_id = 'fugenpressung_zylinderverbund'
    layout_path = tmp_path / 'formula.yaml'
    layout_path.write_text(
        f'''formula_set_id: {formula_id}
tabs:
  - name: Calculate
    inputs: [D_F, D_iI, D_aA, R_zI, R_zA, R_el_I, R_el_A, E_I, E_A, nu_I, nu_A, p]
    outputs: [U_i]
''',
        encoding='utf-8',
    )
    registry = FormulaRegistry()
    formula_service = FormulaService(formula_registry=registry)
    page = UIFormulaPage(Agent(), formula_service, layout_path)
    model_path = (
        Path(__file__).resolve().parents[4]
        / 'services'
        / 'datamodel'
        / 'models'
        / f'{formula_id}.yaml'
    )
    page.formula_set = FormulaRegistry._load_yaml(model_path)

    result = page.solve_tab(0, {
        'D_F': 50.0,
        'D_iI': 0.0,
        'D_aA': 100.0,
        'R_zI': 6.0,
        'R_zA': 6.0,
        'R_el_I': 200.0,
        'R_el_A': 300.0,
        'E_I': 215000.0,
        'E_A': 215000.0,
        'nu_I': 0.3,
        'nu_A': 0.3,
        'p': 90.0,
    })

    assert result['U_i']['unit'] == 'mm'
    assert round(result['U_i']['value'], 4) == 0.0654


def test_formula_page_rejects_non_finite_inputs(tmp_path: Path):
    formula_id = 'fugenpressung_zylinderverbund'
    layout_path = tmp_path / 'formula.yaml'
    layout_path.write_text(
        f'''formula_set_id: {formula_id}
tabs:
  - name: Calculate
    inputs: [p]
    outputs: [U_i]
''',
        encoding='utf-8',
    )
    page = UIFormulaPage(Agent(), FormulaService(formula_registry=FormulaRegistry()), layout_path)
    page.formula_set = FormulaRegistry._load_yaml(
        Path(__file__).resolve().parents[4]
        / 'services'
        / 'datamodel'
        / 'models'
        / f'{formula_id}.yaml'
    )

    with pytest.raises(ValueError, match='finite number'):
        page.solve_tab(0, {'p': float('nan')})


def test_formula_pages_follow_ui_page_base_class():
    assert issubclass(UIFormulaSearchPage, UIPage)
    assert issubclass(UIFormulaPage, UIPage)
