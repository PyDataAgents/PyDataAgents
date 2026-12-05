from pydag.agents.Agent import Agent
from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.datamodel.UIDataModelPage import UIDataModelPage
from pydag.buffers.SignalBuffer import SignalBuffer
from pydag.buffers.signals.RandBoolean import RandBoolean
from pydag.buffers.signals.Sine import Sine
from tests.regression.services.datamodels.SimpleDataModel import SimpleDataModel


def test_agent_app_with_datamodel():
    agent = Agent()
    rand_buffer = SignalBuffer(
        signal=RandBoolean(),
        id="rand"
    )
    value_buffer = SignalBuffer(
        signal=Sine()
    )
    agent.add_buffer(rand_buffer)
    agent.add_buffer(value_buffer)

    page = UIDataModelPage(agent, dm=SimpleDataModel())

    app = AgentApp(with_ui=True, agent=agent, ui_pages=[page])
    app.create()
    app.run()