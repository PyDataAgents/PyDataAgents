from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.mcp.datamodel.MCPMaterialAPI import MCPMaterialAPI
from pydag.services.datamodel.MaterialRegistry import MaterialRegistry


def test_material_mcp_app():
    agent = Agent()
    
    mr = MaterialRegistry(material_sources=["tests/unit/services/datamodel/materials"])
    agent.add_service(mr)
    
    app = AgentApp(agent=agent, with_api=True)
    app.create(no_default_apis=True, no_default_pages=True)
    app.add_mcp(MCPMaterialAPI.get_mcp_server(agent, mr), path="/mcp/materials")
    app.run()