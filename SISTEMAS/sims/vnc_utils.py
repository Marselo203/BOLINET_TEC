import subprocess
import socket
import time
import os
import atexit

def get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

def start_vnc_for_display(display_str):
    """
    Inicia fluxbox, x11vnc y websockify en el display especificado (ej. ':10').
    Retorna (vnc_port, ws_port, list_of_processes)
    """
    if not display_str.startswith(':'):
        display_str = ':' + str(display_str)
        
    # 1. Fluxbox
    flux_proc = subprocess.Popen(['fluxbox', '-display', display_str],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # 2. x11vnc
    vnc_port = get_free_port()
    vnc_cmd = [
        'x11vnc',
        '-display', display_str,
        '-nopw',
        '-forever',
        '-shared',
        '-rfbport', str(vnc_port)
    ]
    x11vnc_proc = subprocess.Popen(vnc_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # 3. websockify
    ws_port = get_free_port()
    ws_cmd = [
        'websockify',
        '--web', '/usr/share/novnc',
        str(ws_port),
        f'localhost:{vnc_port}'
    ]
    ws_proc = subprocess.Popen(ws_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    time.sleep(1) # Esperar a que websockify y vnc levanten
    
    procs = [flux_proc, x11vnc_proc, ws_proc]
    
    def cleanup():
        stop_vnc(procs)
        
    atexit.register(cleanup)
    
    return vnc_port, ws_port, procs

def stop_vnc(procs):
    for p in procs:
        try:
            p.terminate()
            p.wait(timeout=2)
        except Exception:
            try:
                p.kill()
            except:
                pass
