import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIDataModelPage import UIDataModelSearchPage
from pydag.services.datamodel.DataModelRegistry import DataModelRegistry


def test_searchpage():
    agent = Agent()
    dmr = DataModelRegistry(recursive=True, model_sources=["tests" + os.sep + "unit" + os.sep + "services" + os.sep + "datamodel"])
    agent.add_service(dmr)
    
    up = UIDataModelSearchPage(registry=dmr)
    app = AgentApp(agent=agent, with_ui=True, ui_pages=[up])    
    app.create(no_default_pages=True)
    app.run()
    