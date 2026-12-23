

import os
import shutil

import pytest

from pydag.nodes.llm.AgentHarnessAction import AgentHarnessAction
from pydag.utils.FileUtils import FileUtils

@pytest.mark.skipif(
    shutil.which("codex") is None,
    reason="Codex CLI is not installed or not on PATH",
)
def test_random_folder_instruction():    
    wd = FileUtils.user_home() + os.sep + "Downloads" + os.sep + "test"
    FileUtils.create_dir(wd)
    action = AgentHarnessAction(
        harness="codex",
        prompt="create 10 random folders in the given working directory",
        instruction="the folders names should be uuid's.",
        working_directory=wd,
    )
    action.install()
    action.execute()