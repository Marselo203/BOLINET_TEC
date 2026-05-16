from pyvirtualdisplay import Display
import os
import subprocess
import time

try:
    print("Starting Xvfb with -listen tcp...")
    disp = Display(visible=False, size=(1024,768), extra_args=['-listen', 'tcp'])
    disp.start()
    
    display_num = disp.display
    print(f"Xvfb started. display_num={display_num}")
    
    env = os.environ.copy()
    # display is just a number in some versions, or starts with :
    d_str = str(display_num)
    if not d_str.startswith(':'):
        d_str = ':' + d_str
    env["DISPLAY"] = f"127.0.0.1{d_str}"
    
    print(f"Running Firefox Snap with DISPLAY={env['DISPLAY']}")
    # Start firefox in background
    p = subprocess.Popen(["/snap/bin/firefox", "--marionette"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(3)
    p.terminate()
    out, err = p.communicate()
    print("STDOUT:", out.decode())
    print("STDERR:", err.decode())
    
    disp.stop()
    print("Done")
except Exception as e:
    print("Error:", e)
