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
    driver.install_addon(os.path.abspath("ublock.xpi"), temporary=True)
    driver.get("https://www.rqp.com.bo/en-vivo/")
    time.sleep(15)
    
    # Try finding iframe
    iframes = driver.find_elements("tag name", "iframe")
    print(f"Found {len(iframes)} iframes")
    
    # Let's check shadow roots
    js_shadow = """
    function findVideo(root) {
        let video = root.querySelector('video');
        if (video) return video;
        let els = root.querySelectorAll('*');
        for (let el of els) {
            if (el.shadowRoot) {
                video = findVideo(el.shadowRoot);
                if (video) return video;
            }
        }
        return null;
    }
    let v = findVideo(document);
    return v ? {src: v.src || v.currentSrc, paused: v.paused, readyState: v.readyState} : null;
    """
    res = driver.execute_script(js_shadow)
    print("Video in shadow DOM:", res)
    
    for i in range(len(iframes)):
        try:
            driver.switch_to.default_content()
            driver.switch_to.frame(i)
            res = driver.execute_script(js_shadow)
            print(f"Video in iframe {i}:", res)
        except Exception as e:
            pass

    driver.quit()
except Exception as e:
    import traceback
    traceback.print_exc()
