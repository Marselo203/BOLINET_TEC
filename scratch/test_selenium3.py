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
    
    # Try playing the video via JS
    play_js = """
    var v = document.querySelector('mux-video');
    if (v) {
        v.play().catch(e => console.log(e));
        return true;
    }
    return false;
    """
    res = driver.execute_script(play_js)
    print("Called play:", res)
    time.sleep(5)
    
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
    return v ? {src: v.src || v.currentSrc, paused: v.paused, readyState: v.readyState, currentTime: v.currentTime} : null;
    """
    res = driver.execute_script(js_shadow)
    print("Video after play:", res)

    driver.quit()
except Exception as e:
    import traceback
    traceback.print_exc()
