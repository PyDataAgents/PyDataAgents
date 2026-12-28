from selenium import webdriver

def test_000():
    
    driver = webdriver.edge.webdriver.WebDriver()
    driver.get("https://selenium.dev")
    driver.quit()    