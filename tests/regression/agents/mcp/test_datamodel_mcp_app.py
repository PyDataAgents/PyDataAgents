import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.mcp.datamodel.MCPDataModelAPI import MCPDataModelAPI
from pydag.services.datamodel.DataModelRegistry import DataModelRegistry


def test_datamodel_mcp_app():
    agent = Agent()
    
    fo = "tests" + os.sep + "regression" +os.sep + "agents" + os.sep + "ui" + os.sep + "datamodel"
    dr = DataModelRegistry(model_sources=[fo], recursive=True)
    agent.add_service(dr)
    
    app = AgentApp(agent=agent, with_api=True)
    app.create(no_default_apis=True, no_default_pages=True)
    app.add_mcp(MCPDataModelAPI.get_mcp_server(agent, dr), path="/mcp/datamodels")
    app.run()