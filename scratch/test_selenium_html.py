import sys
import time
import os
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

opts = Options()
opts.add_argument("--headless")
opts.binary_location = "/snap/firefox/current/usr/lib/firefox/firefox"
gecko_path = "/snap/bin/geckodriver"
env = os.environ.copy()
env["MOZ_HEADLESS"] = "1"

try:
    service = Service(executable_path=gecko_path, env=env)
    driver = webdriver.Firefox(service=service, options=opts)
    driver.get("https://www.rqp.com.bo/en-vivo/")
    time.sleep(15)
    
    html = driver.page_source
    with open("page_source.html", "w") as f:
        f.write(html)
    print("Saved to page_source.html")
    driver.quit()
except Exception as e:
    import traceback
    traceback.print_exc()
