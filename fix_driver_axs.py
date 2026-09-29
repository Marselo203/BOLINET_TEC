import re

with open('/home/bvodev/Escritorio/DESARROLLO/BOLINET_TEC/SISTEMAS/sims/scraperAXS.py', 'r', encoding='utf-8') as f:
    content = f.read()

setup_logic = """
        options = Options()
        if headless:
            options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        
        candidatos = [
            "/snap/firefox/current/usr/lib/firefox/firefox",
            "/usr/lib/firefox/firefox",
        ]
        for p in candidatos:
            if os.path.isfile(p) and os.access(p, os.X_OK):
                options.binary_location = p
                logger.info(f"Found Firefox binary at: {p}")
                break
        
        local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
        os.makedirs(local_tmp, exist_ok=True)
        env = os.environ.copy()
        env["TMPDIR"] = local_tmp
        env["HOME"] = os.environ.get("HOME", "/tmp")
        if headless:
            env["MOZ_HEADLESS"] = "1"
            env.pop("DISPLAY", None)
        
        try:
            from selenium.webdriver.firefox.service import Service
            service = Service(executable_path="/snap/bin/geckodriver", log_path="/srv/django/BOLINET_TEC/logs/geckodriver_axs.log", env=env)
            driver = webdriver.Firefox(options=options, service=service)
        except Exception as e:
            # Fallback en caso de que la ruta o el log del server fallen localmente
            logger.warning(f"Usando fallback init: {e}")
            driver = webdriver.Firefox(options=options)
"""

content = re.sub(
    r'        options = Options\(\).*?driver = webdriver\.Firefox\(options=options\)',
    setup_logic.strip(),
    content,
    flags=re.DOTALL
)

with open('/home/bvodev/Escritorio/DESARROLLO/BOLINET_TEC/SISTEMAS/sims/scraperAXS.py', 'w', encoding='utf-8') as f:
    f.write(content)
