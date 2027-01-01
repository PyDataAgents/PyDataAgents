import asyncio
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from pydag.agents.Agent import Agent
from pydag.agents.mcp.datamodel.MCPDataModelAPI import MCPDataModelAPI
from pydag.services.datamodel.DataModelRegistry import DataModelRegistry


@pytest.mark.asyncio
async def test_mcp_datamodel_registry_sessions_properties_updates_and_results():
    model_path = (
        Path(__file__).resolve().parents[3]
        / "services"
        / "datamodel"
        / "SimpleDataModel.py"
    )
    agent = Agent()
    registry = DataModelRegistry(model_sources=[str(model_path.parent)])
    registry.install(agent)
    mcp = MCPDataModelAPI.get_mcp_server(agent, registry)

    async with Client(mcp) as client, Client(mcp) as other_client:
        available_models = (await client.call_tool("list_available_models")).data
        assert any(model["name"] == "SimpleDataModel" for model in available_models)

        session_id = (await client.call_tool("create_session")).data
        other_session_id = (await other_client.call_tool("create_session")).data
        created_model = (
            await client.call_tool(
                "create_model",
                {
                    "session_id": session_id,
                    "model_name": "SimpleDataModel",
                },
            )
        ).data
        model_id = created_model["model_id"]
        other_model = (
            await other_client.call_tool(
                "create_model",
                {
                    "session_id": other_session_id,
                    "model_name": "SimpleDataModel",
                },
            )
        ).data
        assert model_id != other_model["model_id"]

        missing = (
            await client.call_tool(
                "get_missing_values",
                {"session_id": session_id, "model_id": model_id},
            )
        ).data
        assert "a" in missing["missing_inputs"]

        properties = (
            await client.call_tool(
                "get_model_properties",
                {"session_id": session_id, "model_id": model_id},
            )
        ).data
        property_a = next(prop for prop in properties if prop["name"] == "a")
        assert property_a["type"] == "float"
        assert property_a["metadata"]["unit"] == "m"

        await client.call_tool(
            "set_model_values",
            {
                "session_id": session_id,
                "model_id": model_id,
                "values": {"a": 1.5},
            },
        )
        results = (
            await client.call_tool(
                "get_model_results",
                {"session_id": session_id, "model_id": model_id},
            )
        ).data

        assert results["results"]["b"] == 13.0
        assert results["results"]["c"] == 14.5
        other_properties = (
            await other_client.call_tool(
                "get_model_properties",
                {
                    "session_id": other_session_id,
                    "model_id": other_model["model_id"],
                },
            )
        ).data
        other_input = next(prop for prop in other_properties if prop["name"] == "a")
        assert other_input["value"] is None

        with pytest.raises(ToolError, match="Unknown model properties: unknown"):
            await client.call_tool(
                "set_model_values",
                {
                    "session_id": session_id,
                    "model_id": model_id,
                    "values": {"unknown": 1},
                },
            )

        await client.call_tool("close_session", {"session_id": session_id})
        with pytest.raises(ToolError, match="No session with id"):
            await client.call_tool("list_models", {"session_id": session_id})


@pytest.mark.asyncio
async def test_idle_session_reaper_removes_session_and_models():
    model_path = (
        Path(__file__).resolve().parents[3]
        / "services"
        / "datamodel"
        / "SimpleDataModel.py"
    )
    agent = Agent()
    registry = DataModelRegistry(model_sources=[str(model_path.parent)])
    registry.install(agent)
    mcp = MCPDataModelAPI.get_mcp_server(
        agent,
        registry,
        session_idle_timeout_seconds=0.05,
    )

    async with Client(mcp) as client:
        session_id = (await client.call_tool("create_session")).data
        await client.call_tool(
            "create_model",
            {"session_id": session_id, "model_name": "SimpleDataModel"},
        )

        await asyncio.sleep(0.15)

        with pytest.raises(ToolError, match="No session with id"):
            await client.call_tool("list_models", {"session_id": session_id})
