import os

import pytest

from pydag.agents.ui.UIElements import UIPage
from pydag.agents.ui.UIException import UIException
from pydag.agents.ui.datamodel.UIFormulaPage import UIFormulaPage, UIFormulaSearchPage
from pydag.services.datamodel.FormulaRegistry import FormulaRegistry
from pydag.services.datamodel.FormulaService import FormulaService

FORMULA_YAML = "tests" + os.sep + "unit" + os.sep + "services" + os.sep + "datamodel" + os.sep + "models" + os.sep + "fugenpressung_zylinderverbund.yaml"
FORMULA_UI_YAML = os.path.dirname(__file__) + os.sep + "fugenpressung_zylinderverbund_ui.yaml"
FORMULA_ID = "fugenpressung_zylinderverbund"
    


def test_formula_page_calculates_with_the_formula_service():
    registry = FormulaRegistry()
    formula_service = FormulaService(formula_registry=registry)
    page = UIFormulaPage(formula_service, FORMULA_UI_YAML)
    page._formula_set = FormulaRegistry._load_yaml(FORMULA_YAML)

    result = page._solve_tab(0, {
        'M_t': 10.0,
        'µ_ru': 0.1,
        'S_r': 1.0,
        'l_F': 100.0,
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
        'nu_A': 0.3
    })

    assert result['U_i']['unit'] == 'mm'
    assert round(result['U_i']['value'], 4) == 0.0098


def test_formula_page_rejects_non_finite_inputs():
    page = UIFormulaPage(FormulaService(formula_registry=FormulaRegistry()), FORMULA_UI_YAML)
    page._formula_set = FormulaRegistry._load_yaml(FORMULA_YAML)

    with pytest.raises(UIException, match='Provide exactly the inputs'):
        page._solve_tab(0, {'p': float('nan')})


def test_formula_pages_follow_ui_page_base_class():
    assert issubclass(UIFormulaSearchPage, UIPage)
    assert issubclass(UIFormulaPage, UIPage)
