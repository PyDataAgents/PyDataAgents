from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIDataModelPage import UIDataModelPage


def test_agent_app_with_datamodel():
    agent = Agent()

    page = UIDataModelPage(agent, model_path="tests/regression/services/datamodels/SimpleDataModel.py", path="/datamodel/SimpleDataModel")

    app = AgentApp(with_ui=True, agent=agent, ui_pages=[page], dark_mode=False)
    app.create()
    app.run()