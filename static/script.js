let currentEditTerminalId = null;
let defaultJsonTemplate = null;

document.addEventListener('DOMContentLoaded', () => {
    loadTerminals();
    loadSystemStatus();
    fetchDefaultConfigTemplate();

    // Setup servers.dat file picker feedback
    const serversDatInput = document.getElementById('param_servers_dat');
    const fileStatusText = document.getElementById('fileStatusText');
    if (serversDatInput && fileStatusText) {
        serversDatInput.addEventListener('change', (e) => {
            const file = e.target.files[0];
            if (file) {
                fileStatusText.textContent = `Selezionato: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
                fileStatusText.classList.add('has-file');
            } else {
                fileStatusText.textContent = 'Nessun file selezionato';
                fileStatusText.classList.remove('has-file');
            }
        });
    }

    // Modal light-dismiss on backdrop click or Escape
    document.querySelectorAll('.modal').forEach(modal => {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                closeAllModals();
            }
        });
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeAllModals();
        }
    });

    // Auto-refresh terminals and system status every 2 seconds when no modal is open
    setInterval(() => {
        const isModalOpen = document.querySelector('.modal.open');
        if (!isModalOpen) {
            loadTerminals(true);
        }
    }, 2000);
});

/* Toast Notification Utility */
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    let iconClass = 'fa-circle-info';
    if (type === 'success') iconClass = 'fa-circle-check';
    if (type === 'error') iconClass = 'fa-circle-exclamation';
    if (type === 'warning') iconClass = 'fa-triangle-exclamation';

    toast.innerHTML = `
        <i class="fa-solid ${iconClass}"></i>
        <span class="toast-text">${message}</span>
    `;

    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.add('toast-show');
    }, 10);

    setTimeout(() => {
        toast.classList.remove('toast-show');
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

/* System Status & VM License */
async function loadSystemStatus() {
    try {
        const response = await fetch('/api/status?_t=' + Date.now());
        if (!response.ok) return;
        const status = await response.json();

        const vmDaysElem = document.getElementById('vmDaysRemaining');
        if (vmDaysElem) {
            if (status.vm_dayleft >= 0) {
                vmDaysElem.textContent = `${status.vm_dayleft} giorni`;
                if (status.vm_dayleft < 7) {
                    document.getElementById('vmLicenseBadge')?.classList.add('badge-warning');
                }
            } else {
                vmDaysElem.textContent = 'N/D (Dev/Mock)';
            }
        }

        const countElem = document.getElementById('activeTerminalsCount');
        if (countElem) {
            countElem.textContent = `${status.running_terminals}/${status.total_terminals}`;
        }
    } catch (err) {
        console.warn('Errore recupero stato sistema:', err);
    }
}

/* Fetch Baseline Config Template */
async function fetchDefaultConfigTemplate() {
    try {
        const res = await fetch('/api/config-template');
        if (res.ok) {
            defaultJsonTemplate = await res.json();
            const configTextarea = document.getElementById('param_config');
            if (configTextarea && !configTextarea.value.trim()) {
                configTextarea.value = JSON.stringify(defaultJsonTemplate, null, 2);
            }
        }
    } catch (e) {
        console.warn('Impossibile recuperare il template predefinito:', e);
    }
}

function resetDefaultConfigTemplate() {
    const configTextarea = document.getElementById('param_config');
    if (configTextarea && defaultJsonTemplate) {
        configTextarea.value = JSON.stringify(defaultJsonTemplate, null, 2);
        showToast('Template di default ripristinato', 'info');
    }
}

/* Terminal Lifecycle & Rendering */
let lastTerminalsJson = null;

async function loadTerminals(silent = false) {
    try {
        const response = await fetch('/api/terminals?_t=' + Date.now());
        if (!response.ok) throw new Error('Impossibile caricare i terminali');
        const terminals = await response.json();
        const jsonStr = JSON.stringify(terminals);
        if (jsonStr !== lastTerminalsJson) {
            lastTerminalsJson = jsonStr;
            renderTerminals(terminals);
        }
        loadSystemStatus();
    } catch (error) {
        console.error('Errore nel caricamento:', error);
        if (!silent) {
            showToast('Errore durante il caricamento dei terminali', 'error');
        }
    }
}

function refreshDashboard() {
    lastTerminalsJson = null;
    const icon = document.getElementById('refreshIcon');
    if (icon) icon.classList.add('fa-spin');
    loadTerminals().finally(() => {
        setTimeout(() => {
            if (icon) icon.classList.remove('fa-spin');
        }, 500);
    });
}

function renderTerminals(terminals) {
    const container = document.getElementById('terminalsContainer');
    const emptyState = document.getElementById('emptyState');

    container.innerHTML = '';

    if (!terminals || terminals.length === 0) {
        emptyState.style.display = 'flex';
        return;
    } else {
        emptyState.style.display = 'none';
    }

    terminals.forEach(mt => {
        const isRunning = mt.status === 'Running';
        const hasDat = mt.servers_dat_present;

        const cardHtml = `
            <div class="terminal-card ${isRunning ? 'card-running' : ''}" id="card-${mt.id}">
                <div class="card-header">
                    <div class="card-title-group">
                        <span class="instance-badge">${mt.id}</span>
                        <span class="card-title" title="${mt.name}">${mt.name}</span>
                        ${hasDat ? '<span class="chip-dat" title="File servers.dat personalizzato caricato"><i class="fa-solid fa-file-shield"></i> servers.dat</span>' : ''}
                    </div>

                    <div class="card-controls">
                        <span class="status-badge ${isRunning ? 'running' : 'stopped'}">
                            <i class="fa-solid ${isRunning ? 'fa-circle-play' : 'fa-circle-stop'}"></i> ${mt.status}
                        </span>

                        <button class="action-btn start-btn" title="Avvia MT5" onclick="startMT('${mt.id}')" ${isRunning ? 'disabled' : ''}>
                            <i class="fa-solid fa-play"></i> Start
                        </button>

                        <button class="action-btn stop-btn" title="Ferma MT5" onclick="stopMT('${mt.id}')" ${!isRunning ? 'disabled' : ''}>
                            <i class="fa-solid fa-stop"></i> Stop
                        </button>

                        <button class="icon-btn edit-btn" title="Modifica Configurazione JSON" onclick="openEditConfigModal('${mt.id}', '${mt.name}')">
                            <i class="fa-solid fa-sliders"></i>
                        </button>

                        <button class="icon-btn delete-btn" title="Elimina Terminale" onclick="deleteMT('${mt.id}')">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </div>
                </div>

                <div class="card-subinfo">
                    <span class="subinfo-item"><i class="fa-solid fa-server"></i> Broker: <strong>${mt.server || 'Standard'}</strong></span>
                    <span class="subinfo-item"><i class="fa-solid fa-hashtag"></i> Login: <strong>${mt.login}</strong></span>
                    ${mt.pid ? `<span class="subinfo-item"><i class="fa-solid fa-microchip"></i> PID: <strong>${mt.pid}</strong></span>` : ''}
                </div>

                <div class="metrics-grid">
                    <div class="metric-item">
                        <span class="metric-label">Balance</span>
                        <span class="metric-value">${mt.balance !== '-' ? '$' + Number(mt.balance).toFixed(2) : '-'}</span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-label">Profit</span>
                        <span class="metric-value ${Number(mt.profit) > 0 ? 'profit-positive' : Number(mt.profit) < 0 ? 'profit-negative' : ''}">
                            ${mt.profit !== '-' ? (Number(mt.profit) >= 0 ? '+$' : '-$') + Math.abs(Number(mt.profit)).toFixed(2) : '-'}
                        </span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-label">Equity</span>
                        <span class="metric-value ${mt.equity !== '-' ? 'equity-badge' : ''}">
                            ${mt.equity !== '-' ? '$' + Number(mt.equity).toFixed(2) : '-'}
                        </span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-label">Free Margin</span>
                        <span class="metric-value">${mt.margin !== '-' ? '$' + Number(mt.margin).toFixed(2) : '-'}</span>
                    </div>
                </div>
            </div>
        `;
        container.insertAdjacentHTML('beforeend', cardHtml);
    });
}

/* METODO: create_mt */
async function handleCreateMT(event) {
    event.preventDefault();

    const submitBtn = document.getElementById('createSubmitBtn');
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Creazione in corso...';

    try {
        const user = document.getElementById('param_user').value.trim();
        const accountId = parseInt(document.getElementById('param_account_id').value, 10);
        const serverName = document.getElementById('param_server').value.trim();
        const configText = document.getElementById('param_config').value.trim();

        let parsedConfig = null;
        if (configText) {
            try {
                parsedConfig = JSON.parse(configText);
            } catch (err) {
                showToast('Il JSON di configurazione non è valido: ' + err.message, 'error');
                submitBtn.disabled = false;
                submitBtn.innerHTML = '<i class="fa-solid fa-check"></i> Crea Terminale';
                return;
            }
        }

        // Handle servers.dat file upload if present
        let serversDatBase64 = null;
        const fileInput = document.getElementById('param_servers_dat');
        if (fileInput && fileInput.files && fileInput.files[0]) {
            serversDatBase64 = await readFileAsBase64(fileInput.files[0]);
        }

        const payload = {
            user: user,
            account_id: accountId,
            server_name: serverName,
            servers_dat: serversDatBase64,
            config: parsedConfig
        };

        const response = await fetch('/api/terminals', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const resData = await response.json();

        if (response.ok) {
            showToast(`Terminale '${resData.data.name}' creato con successo!`, 'success');
            closeCreateModal();
            document.getElementById('createForm').reset();
            document.getElementById('fileStatusText').textContent = 'Nessun file selezionato';
            document.getElementById('fileStatusText').classList.remove('has-file');
            loadTerminals();
        } else {
            showToast(resData.detail || 'Errore durante la creazione del terminale', 'error');
        }
    } catch (error) {
        console.error('Errore creazione:', error);
        showToast('Errore di connessione con il server', 'error');
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<i class="fa-solid fa-check"></i> Crea Terminale';
    }
}

/* METODO: start_mt (avvio diretto senza popup) */
async function startMT(id) {
    try {
        showToast(`Avvio terminale ${id}...`, 'info');
        const response = await fetch(`/api/terminals/${id}/start`, { method: 'POST' });
        const data = await response.json();

        if (response.ok) {
            showToast(data.message || `Terminale ${id} avviato!`, 'success');
            loadTerminals();
        } else {
            showToast(data.detail || `Errore avvio terminale ${id}`, 'error');
        }
    } catch (err) {
        showToast(`Errore di rete durante l'avvio: ${err.message}`, 'error');
    }
}

/* METODO: stop_mt */
async function stopMT(id) {
    try {
        const response = await fetch(`/api/terminals/${id}/stop`, { method: 'POST' });
        const data = await response.json();

        if (response.ok) {
            showToast(data.message || `Terminale ${id} fermato`, 'success');
            loadTerminals();
        } else {
            showToast(data.detail || `Errore arresto terminale ${id}`, 'error');
        }
    } catch (err) {
        showToast(`Errore di rete durante l'arresto: ${err.message}`, 'error');
    }
}

/* METODO: delete_mt */
async function deleteMT(id) {
    if (!confirm(`Sei sicuro di voler eliminare definitivamente il terminale '${id}' e tutti i suoi file?`)) {
        return;
    }

    try {
        const response = await fetch(`/api/terminals/${id}`, { method: 'DELETE' });
        const data = await response.json();

        if (response.ok) {
            showToast(data.message || `Terminale ${id} eliminato`, 'success');
            loadTerminals();
        } else {
            showToast(data.detail || `Errore eliminazione terminale ${id}`, 'error');
        }
    } catch (err) {
        showToast(`Errore di rete durante l'eliminazione: ${err.message}`, 'error');
    }
}

/* Modale Config Editor */
async function openEditConfigModal(id, name) {
    currentEditTerminalId = id;
    const nameElem = document.getElementById('editingTerminalName');
    if (nameElem) nameElem.textContent = `${name || id} (${id})`;

    const textarea = document.getElementById('edit_config_textarea');
    textarea.value = 'Caricamento configurazione...';

    document.getElementById('editConfigModal').classList.add('open');

    try {
        const res = await fetch(`/api/terminals/${id}/config`);
        if (res.ok) {
            const config = await res.json();
            textarea.value = JSON.stringify(config, null, 2);
        } else {
            showToast('Impossibile leggere la configurazione del terminale', 'error');
            closeEditConfigModal();
        }
    } catch (e) {
        showToast('Errore di rete nel recupero configurazione', 'error');
        closeEditConfigModal();
    }
}

function formatEditJson() {
    const textarea = document.getElementById('edit_config_textarea');
    try {
        const parsed = JSON.parse(textarea.value);
        textarea.value = JSON.stringify(parsed, null, 2);
        showToast('JSON formattato', 'info');
    } catch (e) {
        showToast('JSON non valido: ' + e.message, 'error');
    }
}

async function handleSaveConfig(event) {
    event.preventDefault();
    if (!currentEditTerminalId) return;

    const textarea = document.getElementById('edit_config_textarea');
    let parsed = null;
    try {
        parsed = JSON.parse(textarea.value);
    } catch (e) {
        showToast('Impossibile salvare: JSON non valido (' + e.message + ')', 'error');
        return;
    }

    const saveBtn = document.getElementById('saveConfigSubmitBtn');
    saveBtn.disabled = true;
    saveBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Salvataggio...';

    try {
        const res = await fetch(`/api/terminals/${currentEditTerminalId}/config`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ config: parsed })
        });

        const data = await res.json();
        if (res.ok) {
            showToast(data.message || 'Configurazione aggiornata con successo!', 'success');
            closeEditConfigModal();
            loadTerminals();
        } else {
            showToast(data.detail || 'Errore durante il salvataggio della configurazione', 'error');
        }
    } catch (e) {
        showToast('Errore di rete: ' + e.message, 'error');
    } finally {
        saveBtn.disabled = false;
        saveBtn.innerHTML = '<i class="fa-solid fa-floppy-disk"></i> Salva Configurazione';
    }
}

/* Modal Open/Close Controls */
function openCreateModal() {
    document.getElementById('createModal').classList.add('open');
    const configTextarea = document.getElementById('param_config');
    if (configTextarea && (!configTextarea.value.trim() || configTextarea.value === '{}')) {
        if (defaultJsonTemplate) {
            configTextarea.value = JSON.stringify(defaultJsonTemplate, null, 2);
        }
    }
}

function closeCreateModal() {
    document.getElementById('createModal').classList.remove('open');
}

function closeEditConfigModal() {
    document.getElementById('editConfigModal').classList.remove('open');
    currentEditTerminalId = null;
}

function closeAllModals() {
    closeCreateModal();
    closeEditConfigModal();
}

/* Backup Export */
async function exportBackup() {
    try {
        showToast('Preparazione export configurazione...', 'info');
        const res = await fetch('/api/status/export');
        if (!res.ok) throw new Error('Errore export API');
        const exportData = await res.json();

        const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `mt5_fleet_backup_${new Date().toISOString().slice(0, 10)}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        showToast('Backup scaricato correttamente!', 'success');
    } catch (e) {
        showToast('Errore durante il download del backup: ' + e.message, 'error');
    }
}

/* Helper File to Base64 */
function readFileAsBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
            // Result is data:application/octet-stream;base64,AAAA...
            const base64String = reader.result.split(',')[1];
            resolve(base64String);
        };
        reader.onerror = error => reject(error);
        reader.readAsDataURL(file);
    });
}
