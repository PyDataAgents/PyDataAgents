from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.mcp.datamodel.MCPMaterialAPI import MCPMaterialAPI


def test_material_mcp_app():
    agent = Agent()
    app = AgentApp(agent=agent, with_api=True)
    app.create(no_default_apis=True, no_default_pages=True)
    app.add_mcp(MCPMaterialAPI.get_mcp_server(agent, ["tests\\unit\\services\\datamodel\\materials"]), path="/mcp/materials")
    app.run()
    