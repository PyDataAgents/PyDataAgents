import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIDataModelPage import UIDataModelPage2


def test_agent_app_with_datamodelpage2():
    agent = Agent()

    mp = os.path.dirname(__file__) + os.sep + "ExampleDataModel.py"
    page = UIDataModelPage2(agent, model_path=mp, path="/datamodel/ExampleDataModel")

    app = AgentApp(with_ui=True, agent=agent, ui_pages=[page], dark_mode=False)
    app.create()
    app.run()