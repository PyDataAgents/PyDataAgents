import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIFormulaPage import UIFormulaSearchPage, UIMaterialPage
from pydag.services.datamodel.FormulaRegistry import FormulaRegistry
from pydag.services.datamodel.FormulaService import FormulaService
from pydag.services.datamodel.MaterialRegistry import MaterialRegistry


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
    
def test_material_registry_search_ui():
    agent = Agent()
        
    md = os.path.dirname(__file__) + os.sep + "materials"
    mr = MaterialRegistry(material_sources=[md])
    
    agent.add_service(mr)
    
    mp = UIMaterialPage(material_registry=mr)
    
    app = AgentApp(agent=agent, with_ui=True, ui_pages=[mp])
    app.create()
    app.run()
    