from fastapi import FastAPI
from fastapi.testclient import TestClient

from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.UIElements import UIHomePage, UIIndexPage


def test_ui_index_page_serves_index_and_static_files(tmp_path):
    static_directory = tmp_path / "static"
    static_directory.mkdir()
    (static_directory / "index.html").write_text(
        "<h1>Static index</h1>", encoding="utf-8"
    )
    (static_directory / "app.js").write_text("console.log('static');", encoding="utf-8")

    agent_app = AgentApp()
    agent_app.set_app(FastAPI())
    page = UIIndexPage(path="/dashboard", static_directory=str(static_directory))
    page.register(agent_app)

    with TestClient(agent_app._app) as client:
        index_response = client.get("/dashboard")
        asset_response = client.get("/dashboard/app.js")
        directory_response = client.get("/dashboard/")

    assert index_response.status_code == 200
    assert index_response.text == "<h1>Static index</h1>"
    assert asset_response.status_code == 200
    assert asset_response.text == "console.log('static');"
    assert directory_response.status_code == 200
    assert directory_response.text == "<h1>Static index</h1>"


def test_ui_index_page_returns_404_for_missing_or_outside_files(tmp_path):
    static_directory = tmp_path / "static"
    static_directory.mkdir()
    (static_directory / "index.html").write_text("index", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    agent_app = AgentApp()
    agent_app.set_app(FastAPI())
    UIIndexPage(path="/", static_directory=str(static_directory)).register(agent_app)

    with TestClient(agent_app._app) as client:
        missing_response = client.get("/missing.txt")
        outside_response = client.get("/%2E%2E/secret.txt")

    assert missing_response.status_code == 404
    assert outside_response.status_code == 404


def test_static_root_page_replaces_default_ui_home_page(tmp_path):
    static_directory = tmp_path / "static"
    static_directory.mkdir()
    (static_directory / "index.html").write_text("index", encoding="utf-8")

    agent_app = AgentApp(ui_pages=[
        UIIndexPage(path="/", static_directory=str(static_directory))
    ])
    agent_app.set_app(FastAPI())
    agent_app._create_ui()

    assert not any(isinstance(page, UIHomePage) for page in agent_app.ui_pages)
