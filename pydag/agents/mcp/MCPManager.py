from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastmcp import FastMCP


class MCPManager:

    @staticmethod
    def mount(app: FastAPI, mcp: FastMCP, path: str = "/mcp") -> None:
        """ mounts a mcp server instance to the existing FastAPI app            
        """

        mcp_app = mcp.http_app(path="/")

        original_lifespan = app.router.lifespan_context

        @asynccontextmanager
        async def lifespan(app):
            async with original_lifespan(app) as state:
                async with mcp_app.lifespan(mcp_app):
                    yield state

        app.router.lifespan_context = lifespan

        app.mount(path, mcp_app)