import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

def test_driver_setup():
    print("Testing Selenium Driver Setup...")
    opts = Options()
    # opts.binary_location = "/usr/bin/google-chrome"
    opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--lang=es-419")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-extensions")
    opts.add_argument("--remote-debugging-port=9222")
    opts.add_argument("--disable-features=VizDisplayCompositor")

    service = Service("/usr/bin/chromedriver")
    
    try:
        print("Initializing driver...")
        driver = webdriver.Chrome(service=service, options=opts)
        print("Driver initialized successfully.")
        
        print("Attempting to get a page (example.com)...")
        driver.get("https://example.com")
        print(f"Page title: {driver.title}")
        
        driver.quit()
        print("Driver quit successfully. TEST PASSED.")
    except Exception as e:
        print(f"TEST FAILED: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_driver_setup()
