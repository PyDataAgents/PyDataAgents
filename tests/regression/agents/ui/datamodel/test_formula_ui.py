import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIFormulaPage import UIFormulaSearchPage
from pydag.services.datamodel.FormulaRegistry import FormulaRegistry
from pydag.services.datamodel.FormulaService import FormulaService


def test_000():
    agent = Agent()
    
    ld = os.path.dirname(__file__) + os.sep + "uimodels"
    fd = os.path.dirname(__file__) + os.sep + "models"
    fr = FormulaRegistry(model_sources=[fd])
    fs = FormulaService(formula_registry=fr)
    
    agent.add_service(fr)
    agent.add_service(fs)
    
    fp = UIFormulaSearchPage(formula_service=fs, layout_dir=ld)
    
    app = AgentApp(agent=agent, with_ui=True, ui_pages=[fp])
    app.create()
    app.run()
    