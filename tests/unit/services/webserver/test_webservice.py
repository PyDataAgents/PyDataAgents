import os
import time
from urllib.request import urlopen

from pydag.services.webserver.WebService import WebService


def test_000():
    root = os.path.dirname(__file__) + os.sep + "srv"
    ws = WebService(root=root)
    ws.install()
    try:
        ws.start()
        time.sleep(3)

        with urlopen(
            f"http://localhost:{ws.port}", timeout=5
        ) as response:
            assert response.status == 200
    finally:
        try:
            ws.stop()
        finally:
            ws.uninstall()