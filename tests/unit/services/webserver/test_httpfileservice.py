import os
import time
from urllib.request import urlopen
from pydag.services.webserver.HttpFileService import HttpFileService


def test_000():
    
    folder = os.path.dirname(__file__)
    fhs = HttpFileService(folder_path=folder, port=8098)
    
    fhs.install()
    
    try:
        fhs.start()
        time.sleep(3)

        with urlopen(
            f"https://3dviewer.net/#model=http://localhost:{fhs.port}/plate.step", timeout=5
        ) as response:
            assert response.status == 200
    finally:
        try:
            fhs.stop()
        finally:
            fhs.uninstall()