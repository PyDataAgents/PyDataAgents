from fastmcp import FastMCP

from pydag.agents.Agent import Agent
from pydag.buffers.Buffer import Buffer


class MCPBufferAPI():
    
    @staticmethod
    def get_mcp_server(agent : Agent) -> FastMCP:
        mcp = FastMCP(f"{Buffer.__name__}s")
        
        @mcp.tool(description="Returns a list of all available buffer IDs.")
        def buffers() -> list[str]:
            return list(agent.buffer_store.keys())
        
        return mcp