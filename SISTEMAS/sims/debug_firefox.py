import os
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("debug_firefox")

def test_driver():
    opts = Options()
    opts.add_argument("--headless")
    
    # Path found by ls
    binary_path = "/snap/firefox/current/usr/lib/firefox/firefox"
    if os.path.exists(binary_path):
        print(f"Binary found at: {binary_path}")
        opts.binary_location = binary_path
    else:
        print(f"Binary NOT found at: {binary_path}")

    # Explicit geckodriver path
    gecko_path = "/snap/bin/geckodriver"
    service = Service(executable_path=gecko_path)
    
    print(f"Using geckodriver: {gecko_path}")
    print(f"Using firefox binary: {opts.binary_location}")

    try:
        print("Attempting to create driver...")
        driver = webdriver.Firefox(service=service, options=opts)
        print("Driver created successfully!")
        driver.quit()
    except Exception as e:
        print(f"FAILED: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_driver()
