from dataclasses import dataclass, field
import os
from typing import Union
from selenium import webdriver


from pydag.services.Service import Service


@dataclass
class BrowserAutomationService(Service):
    
    browser_type : str = field(default="EDGE", metadata={"description": "type of browser, EDGE | FIREFOX | CHROME"})
    headless : bool = field(default_factory=lambda: os.getenv("CI") == "true", metadata={"description": "if True, then the browser instance is started in headless mode (here: it defaults to headless when run in a CI environment)"})
    
    def __post_init__(self):
        super().__post_init__()
        self._driver : Union[webdriver.Edge | webdriver.Firefox | webdriver.Chrome] = None
        
    def _on_start(self):
        match self.browser_type:
            case "EDGE":
                options = webdriver.EdgeOptions()
                if self.headless:
                    options.add_argument("--headless=new")
                self._driver = webdriver.edge.webdriver.WebDriver(options=options)
            case "FIREFOX":
                options = webdriver.FirefoxOptions()
                if self.headless:
                    options.add_argument("--headless")
                self._driver = webdriver.firefox.webdriver.WebDriver(options=options)
            case "CHROME":
                options = webdriver.ChromeOptions()
                if self.headless:
                    options.add_argument("--headless")
                self._driver = webdriver.chrome.webdriver.WebDriver(options=options)
    
    def _on_stop(self):
        if self._driver is not None:
            self._driver.quit()
            self._driver = None
        
    def get_driver(self) -> Union[webdriver.Edge | webdriver.Firefox | webdriver.Chrome]:
        return self._driver
    