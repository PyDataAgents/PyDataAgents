import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIDataModelPage import UIDataModelPage2
from tests.regression.agents.ui.datamodel.SelectDataModel import SelectDataModel

def test_000():
    ag = Agent()
    
    mp = os.path.dirname(__file__) + os.sep + SelectDataModel.__name__ + ".py"
    dp = UIDataModelPage2(model_path=mp)
    
    app = AgentApp(port=8081, with_ui=True, with_api=False, dark_mode=False, ui_pages=[dp], agent=ag)
    
    app.create()
    app.run()