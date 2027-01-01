import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, fields
import math
import time
from typing import Any, AsyncGenerator
import uuid

from fastmcp import FastMCP

from pydag.agents.Agent import Agent
from pydag.services.datamodel.DataModel import DataModel
from pydag.services.datamodel.DataModelRegistry import DataModelRegistry


@dataclass
class _DataModelSession:
    models: dict[str, DataModel] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_activity: float = field(default_factory=time.monotonic)


class MCPDataModelAPI:
    """Create an MCP server for models registered with a ``DataModelRegistry``."""

    @staticmethod
    def get_mcp_server(
        agent: Agent,
        registry: DataModelRegistry,
        session_idle_timeout_seconds: float = 1800,
    ) -> FastMCP:
        """Create a server that expires inactive sessions after the configured timeout."""
        if not isinstance(agent, Agent):
            raise TypeError("agent must be an Agent")
        if not isinstance(registry, DataModelRegistry):
            raise TypeError("registry must be a DataModelRegistry")
        if (
            not math.isfinite(session_idle_timeout_seconds)
            or session_idle_timeout_seconds <= 0
        ):
            raise ValueError("session_idle_timeout_seconds must be a positive number")

        sessions: dict[str, _DataModelSession] = {}
        cleanup_interval_seconds = min(
            60.0,
            max(0.05, session_idle_timeout_seconds / 4),
        )

        def get_session(session_id: str) -> _DataModelSession:
            session = sessions.get(session_id)
            if session is None:
                raise ValueError(f"No session with id '{session_id}' exists")
            return session

        def get_model(
            session_id: str,
            session: _DataModelSession,
            model_id: str,
        ) -> DataModel:
            if sessions.get(session_id) is not session:
                raise ValueError(f"No session with id '{session_id}' exists")
            model = session.models.get(model_id)
            if model is None:
                raise ValueError(
                    f"No model with id '{model_id}' exists in session '{session_id}'"
                )
            return model

        @asynccontextmanager
        async def active_session(
            session_id: str,
        ) -> AsyncGenerator[_DataModelSession, None]:
            session = get_session(session_id)
            async with session.lock:
                if sessions.get(session_id) is not session:
                    raise ValueError(f"No session with id '{session_id}' exists")
                yield session
                session.last_activity = time.monotonic()

        async def reap_idle_sessions() -> None:
            while True:
                await asyncio.sleep(cleanup_interval_seconds)
                for session_id, session in tuple(sessions.items()):
                    if (
                        time.monotonic() - session.last_activity
                        < session_idle_timeout_seconds
                    ):
                        continue
                    async with session.lock:
                        if (
                            sessions.get(session_id) is session
                            and time.monotonic() - session.last_activity
                            >= session_idle_timeout_seconds
                        ):
                            del sessions[session_id]

        @asynccontextmanager
        async def lifespan(_: FastMCP) -> AsyncGenerator[dict[str, Any], None]:
            reaper = asyncio.create_task(reap_idle_sessions())
            try:
                yield {}
            finally:
                reaper.cancel()
                try:
                    await reaper
                except asyncio.CancelledError:
                    pass
                sessions.clear()

        mcp = FastMCP("DataModels", lifespan=lifespan)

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
            sessions[session_id] = _DataModelSession()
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
            async with active_session(session_id) as session:
                model = registry.model_by_name(model_name)
                if model is None:
                    available = ", ".join(registry.models())
                    raise ValueError(
                        f"No registered model named '{model_name}'. "
                        f"Available models: {available}"
                    )
                session.models[model.model_id] = model
                return {
                    "model_id": model.model_id,
                    "model_class": model.get_model_class(),
                }

        @mcp.tool(description="List models created in the specified client session.")
        async def list_models(session_id: str) -> list[dict[str, str]]:
            async with active_session(session_id) as session:
                return [
                    {
                        "model_id": model.model_id,
                        "model_class": model.get_model_class(),
                    }
                    for model in session.models.values()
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
            async with active_session(session_id) as session:
                return property_info(get_model(session_id, session, model_id))

        @mcp.tool(
            description="Set model properties and run the model computations."
        )
        async def set_model_values(
            session_id: str,
            model_id: str,
            values: dict[str, Any],
        ) -> dict[str, Any]:
            async with active_session(session_id) as session:
                model = get_model(session_id, session, model_id)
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
            async with active_session(session_id) as session:
                model = get_model(session_id, session, model_id)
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
            async with active_session(session_id) as session:
                model = get_model(session_id, session, model_id)
                results = {
                    name: getattr(model, name)
                    for name in model.get_output_variables()
                    if model.has_value(name)
                }
                return {"model_id": model_id, "results": results}

        @mcp.tool(description="Delete a session and all of its in-memory models.")
        async def close_session(session_id: str) -> str:
            session = get_session(session_id)
            async with session.lock:
                if sessions.get(session_id) is not session:
                    raise ValueError(f"No session with id '{session_id}' exists")
                del sessions[session_id]
            return session_id

        return mcp