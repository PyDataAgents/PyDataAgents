from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.routing import Mount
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
        
    @staticmethod
    def mcp_endpoints(app : FastAPI) -> list[str]:
        """ returns a list of all mcp endpoints mounted to the FastAPI app
        """
        endpoints = []

        for mount in app.routes:
            if isinstance(mount, Mount):
                mcp_app = mount.app

                for route in getattr(mcp_app, "routes", []):
                    endpoints.append(mount.path)
        return endpoints