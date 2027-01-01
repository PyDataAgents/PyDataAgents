import asyncio
from dataclasses import fields
from typing import Any
import uuid

from fastmcp import FastMCP

from pydag.agents.Agent import Agent
from pydag.services.datamodel.DataModel import DataModel
from pydag.services.datamodel.DataModelRegistry import DataModelRegistry


class MCPDataModelAPI:
    """Create an MCP server for models registered with a ``DataModelRegistry``."""

    @staticmethod
    def get_mcp_server(agent: Agent, registry: DataModelRegistry) -> FastMCP:
        if not isinstance(agent, Agent):
            raise TypeError("agent must be an Agent")
        if not isinstance(registry, DataModelRegistry):
            raise TypeError("registry must be a DataModelRegistry")

        mcp = FastMCP("DataModels")
        sessions: dict[str, dict[str, DataModel]] = {}
        session_locks: dict[str, asyncio.Lock] = {}

        def get_session_lock(session_id: str) -> asyncio.Lock:
            if session_id not in session_locks:
                raise ValueError(f"No session with id '{session_id}' exists")
            return session_locks[session_id]

        def get_model(session_id: str, model_id: str) -> DataModel:
            if session_id not in sessions:
                raise ValueError(f"No session with id '{session_id}' exists")
            model = sessions[session_id].get(model_id)
            if model is None:
                raise ValueError(
                    f"No model with id '{model_id}' exists in session '{session_id}'"
                )
            return model

        def property_info(model: DataModel) -> list[dict[str, Any]]:
            input_variables = model.get_input_variables()
            output_variables = model.get_output_variables()
            return [
                {
                    "name": data_field.name,
                    "type": getattr(data_field.type, "__name__", str(data_field.type)),
                    "metadata": dict(data_field.metadata),
                    "input": data_field.name in input_variables,
                    "output": data_field.name in output_variables,
                    "value": getattr(model, data_field.name),
                }
                for data_field in fields(model)
            ]

        @mcp.tool(
            description=(
                "Create an in-memory session for this client. Keep its ID for "
                "subsequent model operations."
            )
        )
        async def create_session() -> str:
            session_id = str(uuid.uuid4())
            sessions[session_id] = {}
            session_locks[session_id] = asyncio.Lock()
            return session_id

        @mcp.tool(
            description=(
                "List model names registered with the DataModelRegistry. "
                "Use a name with create_model."
            )
        )
        def list_available_models() -> list[dict[str, str]]:
            return [
                {
                    "name": name,
                    "description": model_class.__doc__ or "",
                }
                for name, model_class in registry.models().items()
            ]

        @mcp.tool(
            description=(
                "Create a fresh DataModel instance from the registry by name "
                "within the specified client session."
            )
        )
        async def create_model(session_id: str, model_name: str) -> dict[str, str]:
            lock = get_session_lock(session_id)
            async with lock:
                model = registry.model_by_name(model_name)
                if model is None:
                    available = ", ".join(registry.models())
                    raise ValueError(
                        f"No registered model named '{model_name}'. "
                        f"Available models: {available}"
                    )
                sessions[session_id][model.model_id] = model
                return {
                    "model_id": model.model_id,
                    "model_class": model.get_model_class(),
                }

        @mcp.tool(description="List models created in the specified client session.")
        async def list_models(session_id: str) -> list[dict[str, str]]:
            lock = get_session_lock(session_id)
            async with lock:
                return [
                    {
                        "model_id": model.model_id,
                        "model_class": model.get_model_class(),
                    }
                    for model in sessions[session_id].values()
                ]

        @mcp.tool(
            description=(
                "Get model property names, types, metadata, input/output roles, "
                "and current values."
            )
        )
        async def get_model_properties(
            session_id: str,
            model_id: str,
        ) -> list[dict[str, Any]]:
            lock = get_session_lock(session_id)
            async with lock:
                return property_info(get_model(session_id, model_id))

        @mcp.tool(
            description="Set model properties and run the model computations."
        )
        async def set_model_values(
            session_id: str,
            model_id: str,
            values: dict[str, Any],
        ) -> dict[str, Any]:
            lock = get_session_lock(session_id)
            async with lock:
                model = get_model(session_id, model_id)
                property_names = {data_field.name for data_field in fields(model)}
                unknown_properties = set(values) - property_names
                if unknown_properties:
                    names = ", ".join(sorted(unknown_properties))
                    raise ValueError(f"Unknown model properties: {names}")

                model.updates(agent, values)
                return {
                    "model_id": model_id,
                    "values": model.to_dict(),
                }

        @mcp.tool(
            description=(
                "List unset model properties, including missing inputs and outputs."
            )
        )
        async def get_missing_values(
            session_id: str,
            model_id: str,
        ) -> dict[str, list[str]]:
            lock = get_session_lock(session_id)
            async with lock:
                model = get_model(session_id, model_id)
                missing_properties = [
                    data_field.name
                    for data_field in fields(model)
                    if getattr(model, data_field.name) is None
                ]
                return {
                    "missing_properties": missing_properties,
                    "missing_inputs": [
                        name
                        for name in model.get_input_variables()
                        if not model.has_value(name)
                    ],
                    "missing_outputs": [
                        name
                        for name in model.get_output_variables()
                        if not model.has_value(name)
                    ],
                }

        @mcp.tool(
            description="Get computed output values currently available on a model."
        )
        async def get_model_results(
            session_id: str,
            model_id: str,
        ) -> dict[str, Any]:
            lock = get_session_lock(session_id)
            async with lock:
                model = get_model(session_id, model_id)
                results = {
                    name: getattr(model, name)
                    for name in model.get_output_variables()
                    if model.has_value(name)
                }
                return {"model_id": model_id, "results": results}

        @mcp.tool(description="Delete a session and all of its in-memory models.")
        async def close_session(session_id: str) -> str:
            lock = get_session_lock(session_id)
            async with lock:
                del sessions[session_id]
                del session_locks[session_id]
            return session_id

        return mcp