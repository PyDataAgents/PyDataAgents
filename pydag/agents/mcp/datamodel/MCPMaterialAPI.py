from fastmcp import FastMCP

from pydag.agents.Agent import Agent
from pydag.services.datamodel.FormulaModels import Material
from pydag.services.datamodel.MaterialRegistry import MaterialRegistry
from pydag.utils.ClassUtils import ClassUtils


class MCPMaterialAPI():
    
    @staticmethod
    def get_mcp_server(agent : Agent, material_registry : MaterialRegistry) -> FastMCP:
        mcp = FastMCP(f"{Material.__name__}s")
        
        @mcp.tool(description="searches for a material in the material registry, the `query` string should be a OData filter criterium, e.g. mechanical_properties/E/value > 200 and contains(name, '100Cr6')")
        def search_material(query : str) -> list[Material]:
            return material_registry.search(query=query)
        
        @mcp.tool(description="retrieves the model specification for materials")
        def get_material_model_specification() -> dict:
            return ClassUtils.config_options(Material(), with_descriptions=True)
            
        return mcp