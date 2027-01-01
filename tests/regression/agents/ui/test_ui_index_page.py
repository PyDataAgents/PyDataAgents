import os

from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.UIElements import UIIndexPage


def test_000():
    agent = Agent()
    ip = UIIndexPage(path="/", static_directory=os.path.dirname(__file__))
    app = AgentApp(agent=agent, ui_pages=[ip], with_api=True, with_ui=True)
    app.create(no_default_apis=True, no_default_pages=True)
    app.run()