from pyvirtualdisplay import Display
import os
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
import time

try:
    print("Testing full geckodriver flow with Xvfb TCP")
    display = Display(visible=False, size=(1024,768), extra_args=['-listen', 'tcp'])
    display.start()
    
    d_str = str(display.display)
    if not d_str.startswith(':'):
        d_str = ':' + d_str
        
    os.environ["DISPLAY"] = f"127.0.0.1{d_str}"
    print(f"Set global DISPLAY to {os.environ['DISPLAY']}")
    
    opts = Options()
    opts.binary_location = "/snap/firefox/current/usr/lib/firefox/firefox"
    
    service = Service(executable_path="/snap/bin/geckodriver", log_output="geckodriver_test.log")
    print("Launching Firefox...")
    driver = webdriver.Firefox(service=service, options=opts)
    print("Success! Headless browser runs visually via TCP.")
    driver.quit()
    display.stop()
except Exception as e:
    print("Error:", e)
    with open("geckodriver_test.log", "r") as f:
        print("GeckoLog:\n", "".join(f.readlines()[-20:]))
