from pydag.agents.Agent import Agent
from pydag.agents.ui.UIElements import UIPage
from pydag.services.datamodel.FormulaService import FormulaService

class UIFormulaHomePage(UIPage):
    
    def __init__(self, agent : Agent, formula_service : FormulaService):
        super().__init__(agent)
        self.formula_service = formula_service
        self.path = "/formulas/home"
    
    def _render(self):
        self.create_header("UI Formula - Home")

class UIFormulaPage(UIPage):
    
    def __init__(self, agent : Agent, formula_service : FormulaService):
        super().__init__(agent)
        self.formula_service = formula_service
        self.path = "/formulas"
    
    def _render(self):
        self.create_header("UI Formula - Dashboard")