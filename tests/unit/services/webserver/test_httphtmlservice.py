import time
from urllib.request import urlopen
from pydag.services.webserver.HttpHTMLService import HttpHTMLService


def test_000():
    
    port = 8099
    html = "<h1>Hello World!</h1>"
    
    hhs = HttpHTMLService(html = html, port = port)
    hhs.install()
    try:
        hhs.start()
        time.sleep(3)

        with urlopen(
            f"http://localhost:{hhs.port}", timeout=5
        ) as response:
            assert response.status == 200
    finally:
        try:
            hhs.stop()
        finally:
            hhs.uninstall()