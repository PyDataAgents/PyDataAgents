import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIDataModelPage import UIDataModelPage2
from tests.regression.agents.ui.datamodel.TableDataModel import TableDataModel


def test_000():
    ag = Agent()
    
    mp = os.path.dirname(__file__) + os.sep + TableDataModel.__name__ + ".py"
    ap = UIDataModelPage2(model_path=mp)
    
    app = AgentApp(port=8081, with_ui=True, with_api=False, dark_mode=False, agent=ag, ui_pages=[ap])
    app.create()
    app.run()
    
def test_compute_sum_converts_numeric_strings():
    model = TableDataModel(table=[{"A": "1"}, {"A": "2"}, {"A": "3"}])

    model.compute_sum()

    assert model.tsum == 6