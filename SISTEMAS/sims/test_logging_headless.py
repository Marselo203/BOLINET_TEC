
import os
import logging
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
from selenium import webdriver

# Configure basic logging to see output in console as well
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("verification_test")

def test_driver_init(headless: bool):
    print(f"\n--- Testing Driver Init (Headless={headless}) ---")
    opts = Options()
    if headless:
        opts.add_argument("--headless")
    
    # Check paths
    candidatos = [
        "/snap/firefox/current/usr/lib/firefox/firefox",
        "/usr/lib/firefox/firefox",
    ]
    binary_found = None
    for p in candidatos:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            binary_found = p
            opts.binary_location = p
            print(f"Found binary: {p}")
            break
    
    if not binary_found:
        print("ERROR: No binary found!")
        return

    gecko_path = "/snap/bin/geckodriver"
        
    # Use a log path in TMPDIR to be safe
    # Ensure TMPDIR env is set or use default
    tmp = os.environ.get("TMPDIR", "/tmp")
    log_path = os.path.join(tmp, "geckodriver_test.log")
    print(f"Log path: {log_path}")
    
    service = Service(executable_path=gecko_path, log_path=log_path)
    
    driver = None
    try:
        print("Initializing WebDriver...")
        driver = webdriver.Firefox(service=service, options=opts)
        print("SUCCESS: WebDriver initialized.")
    except Exception as e:
        print(f"FAILURE: WebDriver initialization failed: {e}")
        # Print content of log file if exists
        if os.path.exists(log_path):
            print(f"--- Content of {log_path} ---")
            with open(log_path, 'r') as f:
                print(f.read())
            print("--- End of Log ---")
        else:
            print(f"Log file {log_path} not found.")
            
    finally:
        if driver:
            driver.quit()
            print("Driver quit.")

if __name__ == "__main__":
    print(f"User: {os.environ.get('USER')} (uid={os.getuid()})")
    print(f"HOME: {os.environ.get('HOME')}")
    print(f"TMPDIR: {os.environ.get('TMPDIR')}")
    print(f"XDG_RUNTIME_DIR: {os.environ.get('XDG_RUNTIME_DIR')}")
    
    test_driver_init(headless=True)
