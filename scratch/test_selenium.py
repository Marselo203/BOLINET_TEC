import sys
import time
import os
import subprocess
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

# Download uBlock Origin
if not os.path.exists("ublock.xpi"):
    subprocess.run(["wget", "-q", "https://addons.mozilla.org/firefox/downloads/latest/ublock-origin/addon-1195045-latest.xpi", "-O", "ublock.xpi"])

opts = Options()
opts.add_argument("--headless")
opts.binary_location = "/snap/firefox/current/usr/lib/firefox/firefox"
gecko_path = "/snap/bin/geckodriver"

env = os.environ.copy()
env["MOZ_HEADLESS"] = "1"

try:
    service = Service(executable_path=gecko_path, env=env)
    driver = webdriver.Firefox(service=service, options=opts)
    
    # Install uBlock
    driver.install_addon(os.path.abspath("ublock.xpi"), temporary=True)
    print("Installed uBlock")
    
    driver.get("https://www.rqp.com.bo/en-vivo/")
    time.sleep(15) # Wait for page load and video to start
    
    # JS to check video stability and audio
    js_code = """
    var video = document.evaluate('//slot[1]/video', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
    if (!video) video = document.querySelector('video');
    if (!video) return 'No video found';
    
    return {
        paused: video.paused,
        currentTime: video.currentTime,
        readyState: video.readyState,
        muted: video.muted,
        volume: video.volume,
        src: video.src || video.currentSrc
    };
    """
    
    res1 = driver.execute_script(js_code)
    print("State 1:", res1)
    
    time.sleep(5)
    
    res2 = driver.execute_script(js_code)
    print("State 2:", res2)
    
    driver.quit()
except Exception as e:
    import traceback
    traceback.print_exc()
