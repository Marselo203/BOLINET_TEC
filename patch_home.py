import re

with open('/home/bvodev/Escritorio/DESARROLLO/BOLINET_TEC/SISTEMAS/sims/templates/sims/home.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add AXS card after TIGO card
tigo_card_pattern = r'(<div class="col-md-6 mb-4">.*?<!-- TIGO CARD -->.*?</div>\s*</div>)'
axs_card = """
        <!-- AXS CARD -->
        <div class="col-md-6 mb-4">
            <div class="card scraper-card shadow-sm h-100 border-0" style="background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);">
                <div class="card-header bg-transparent border-0 pt-4 pb-0 d-flex justify-content-between align-items-center">
                    <div class="d-flex align-items-center">
                        <div class="icon-circle bg-danger text-white me-3 d-flex justify-content-center align-items-center shadow-sm" style="width: 50px; height: 50px; border-radius: 50%;">
                            <i class="fas fa-satellite-dish fa-lg"></i>
                        </div>
                        <h4 class="mb-0 fw-bold text-dark">AXS Starlink</h4>
                    </div>
                    <span id="badgeAxs" class="badge bg-secondary text-white rounded-pill px-3 py-2">Inactivo</span>
                </div>
                <div class="card-body mt-3">
                    <button id="btnAxs" class="btn btn-outline-danger btn-lg w-100 fw-bold rounded-pill shadow-sm hover-lift">
                        <i class="fas fa-play me-2"></i> Iniciar Scraper AXS
                    </button>
                    <div id="barWrapAxs" class="progress mt-4 mb-2" style="height: 12px; display: none; border-radius: 6px;">
                        <div id="barAxs" class="progress-bar progress-bar-striped progress-bar-animated bg-danger" role="progressbar" style="width: 0%"></div>
                    </div>
                    <div id="statusAxs" class="small text-muted fw-semibold mt-2 text-center" style="display: none; font-size: 0.9rem;"></div>
                    
                    <div id="devWrapAxs" class="vnc-container mb-4 mt-3" style="display: none;">
                        <div class="small text-muted mb-1"><i class="fas fa-flask me-1"></i>Vista de desarrollador (solo local)</div>
                        <img id="devImgAxs" class="vnc-iframe" style="width:100%; border-radius:8px;" alt="Selenium en vivo">
                    </div>

                    <ul class="nav nav-pills nav-fill mb-3 mt-4" id="axsTabs" role="tablist" style="background-color: #f1f5f9; border-radius: 10px; padding: 4px;">
                        <li class="nav-item" role="presentation">
                            <button class="nav-link active fw-bold rounded-3" id="axs-steps-tab" data-bs-toggle="tab" data-bs-target="#axs-steps" type="button" role="tab">Pasos</button>
                        </li>
                        <li class="nav-item" role="presentation">
                            <button class="nav-link fw-bold rounded-3" id="axs-logs-tab" data-bs-toggle="tab" data-bs-target="#axs-logs" type="button" role="tab">Terminal</button>
                        </li>
                    </ul>

                    <div class="tab-content" id="axsTabsContent">
                        <div class="tab-pane fade show active" id="axs-steps" role="tabpanel">
                            <div id="stepsListAxs" style="max-height: 250px; overflow-y: auto; padding-right: 5px;"></div>
                        </div>
                        <div class="tab-pane fade" id="axs-logs" role="tabpanel">
                            <pre id="logAxs" class="log-terminal m-0"></pre>
                        </div>
                    </div>
                </div>
            </div>
        </div>
"""

# The layout is <div class="row"> ... ENTEL ... TIGO ... </div>
# We will insert it right before the closing </div> of the row.
# Actually, TIGO is col-md-6, ENTEL is col-md-6. We can add AXS in a new row or just let it wrap.
content = re.sub(
    r'(<div class="col-md-6 mb-4">\s*<!-- TIGO CARD -->.*?</div>\s*</div>)',
    r'\1\n' + axs_card,
    content,
    flags=re.DOTALL
)

# 2. Add JS variables
js_vars = """
  const btnAxs = $('btnAxs');
  const statusAxs = $('statusAxs');
  const barAxs = $('barAxs');
  const barWrapAxs = $('barWrapAxs');
  const logAxs = $('logAxs');
  const stepsListAxs = $('stepsListAxs');
  const devWrapAxs = $('devWrapAxs');
  const devImgAxs = $('devImgAxs');
  const badgeAxs = $('badgeAxs');
  let pollAxs = null;
"""
content = re.sub(r'const badgeTigo = \$\(\'badgeTigo\'\);', "const badgeTigo = $('badgeTigo');\n" + js_vars, content)
content = re.sub(r'let pollTigo = null;', "let pollTigo = null;\nlet pollAxs = null;", content)

# 3. Add JS reset function
reset_axs_fn = """
  function resetAxsUI() {
    statusAxs.style.display = 'block';
    barWrapAxs.style.display = 'flex';
    barAxs.style.width = '0%';
    statusAxs.textContent = 'Lanzando AXS...';
    logAxs.textContent = '';
    stepsListAxs.innerHTML = '';
    devWrapAxs.style.display = 'none';
    devImgAxs.src = '';
    badgeAxs.className = 'badge bg-danger text-white rounded-pill px-3 py-2';
    badgeAxs.textContent = 'Ejecutando';
    new bootstrap.Tab($('axs-steps-tab')).show();
  }
"""
content = re.sub(r'function resetTigoUI\(\) \{.*?\n  \}', lambda m: m.group(0) + '\n' + reset_axs_fn, content, flags=re.DOTALL)

# 4. Add JS click listener
axs_listener = """
  if (btnAxs) {
    btnAxs.addEventListener('click', async () => {
      try {
        resetAxsUI();
        clearInterval(pollAxs);
        const csrftoken = getCSRFToken();
        const headless = $('headless').checked ? '1' : '0';
        const fd = new FormData();
        fd.append('headless', headless);

        const res = await fetch("{% url 'sims:start_axs' %}", {
          method: 'POST',
          body: fd,
          credentials: 'same-origin',
          headers: {
            'X-CSRFToken': csrftoken,
            'X-Requested-With': 'XMLHttpRequest'
          }
        });
        const data = await res.json();
        
        if (!res.ok) { 
            statusAxs.textContent = data.error || 'Error al iniciar AXS'; 
            badgeAxs.className = 'badge bg-danger rounded-pill px-3 py-2';
            badgeAxs.textContent = 'Error';
            return; 
        }

        const jobId = data.job_id;
        statusAxs.innerHTML = `<i class="fas fa-spinner fa-spin me-2"></i>Iniciando AXS...`;
        
        pollAxs = setInterval(async () => {
          const resp = await fetch(
            "{% url 'sims:progress' job_id='00000000-0000-0000-0000-000000000000' %}".replace('00000000-0000-0000-0000-000000000000', jobId),
            { credentials: 'same-origin' }
          );
          if (!resp.ok) return;
          const d = await resp.json();

          if (d.status === 'running') {
            statusAxs.textContent = `${d.step || 'Trabajando…'} (${d.progress ?? 0}%)`;
            barAxs.style.width = (d.progress ?? 0) + '%';
            if (Array.isArray(d.log_lines)) {
              d.log_lines.forEach(l => { logAxs.textContent = (logAxs.textContent + l + '\\n').slice(-4000); });
              logAxs.scrollTop = logAxs.scrollHeight;
            } else if (d.last_log) {
              logAxs.textContent = (logAxs.textContent + d.last_log + '\\n').slice(-4000);
              logAxs.scrollTop = logAxs.scrollHeight;
            }
            if (Array.isArray(d.steps)) {
              d.steps.forEach(step => {
                const existing = Array.from(stepsListAxs.children).find(el =>
                  el.textContent.includes(step.step) && el.textContent.includes(step.timestamp)
                );
                if (!existing) {
                  addStep(stepsListAxs, step, step.level);
                }
              });
            }
          } else if (d.status === 'done') {
            clearInterval(pollAxs);
            statusAxs.innerHTML = '<i class="fas fa-check-circle me-2"></i>Completado (100%)';
            barAxs.style.width = '100%';
            barAxs.classList.remove('progress-bar-animated');
            barAxs.classList.add('bg-success');
            badgeAxs.className = 'badge bg-success rounded-pill px-3 py-2';
            badgeAxs.textContent = 'Finalizado';
          } else if (d.status === 'error') {
            clearInterval(pollAxs);
            statusAxs.innerHTML = '<i class="fas fa-exclamation-triangle me-2"></i>Error: ' + (d.error || 'desconocido');
            barAxs.style.width = '100%';
            barAxs.classList.remove('progress-bar-animated');
            barAxs.classList.add('bg-danger');
            badgeAxs.className = 'badge bg-danger rounded-pill px-3 py-2';
            badgeAxs.textContent = 'Falló';
          }
        }, 1000);
      } catch(err) {
          alert("Ocurrió un error inesperado al intentar iniciar AXS. Revisa la consola.");
      }
    });
  }
"""

# Insert right after the end of TIGO listener
content = re.sub(r'  } else {\n    console.warn\("⚠️ Botón TIGO no encontrado en la UI \(\?Faltan permisos\?\)"\);\n  }', lambda m: m.group(0) + '\n' + axs_listener, content)


with open('/home/bvodev/Escritorio/DESARROLLO/BOLINET_TEC/SISTEMAS/sims/templates/sims/home.html', 'w', encoding='utf-8') as f:
    f.write(content)
print("home.html patched successfully.")
