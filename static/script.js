document.addEventListener('DOMContentLoaded', () => {
    loadTerminals();
    loadSystemStatus();
    loadSystemSettings();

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

    // Fallback light-dismiss for native <dialog closedby="any"> on browsers without closedBy support (e.g. Safari)
    if (!('closedBy' in HTMLDialogElement.prototype)) {
        const isOutsideDialog = (e, dialog) => {
            const r = dialog.getBoundingClientRect();
            return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
        };
        document.querySelectorAll('dialog[closedby="any"]').forEach(dialog => {
            let pressedOutside = false;
            dialog.addEventListener('pointerdown', (e) => {
                pressedOutside = isOutsideDialog(e, dialog);
            });
            dialog.addEventListener('pointerup', (e) => {
                if (dialog.getAttribute('closedby') === 'any' && pressedOutside && isOutsideDialog(e, dialog)) {
                    dialog.close();
                }
                pressedOutside = false;
            });
        });
    }

    const cleanupModal = document.getElementById('cleanupModal');
    if (cleanupModal) {
        cleanupModal.addEventListener('cancel', (e) => {
            if (isCleanupSubmitting) {
                e.preventDefault();
            }
        });
        cleanupModal.addEventListener('close', () => {
            cleanupModal.returnValue = '';
        });
    }

    // Auto-refresh terminals and system status every 2 seconds when no modal is open
    setInterval(() => {
        const isModalOpen = document.querySelector('.modal.open, dialog[open]');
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

/* System Settings & Policy */
async function loadSystemSettings() {
    try {
        const res = await fetch('/api/settings');
        if (res.ok) {
            const data = await res.json();
            const select = document.getElementById('selectClosePolicy');
            if (select && data.manual_close_policy) {
                select.value = data.manual_close_policy;
            }
        }
    } catch (e) {
        console.warn('Impossibile recuperare impostazioni:', e);
    }
}

async function handlePolicyChange(newPolicy) {
    try {
        const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ manual_close_policy: newPolicy })
        });
        const data = await res.json();
        if (res.ok) {
            showToast(data.message || 'Policy aggiornata', 'success');
        } else {
            showToast(data.detail || 'Errore aggiornamento policy', 'error');
        }
    } catch (e) {
        showToast('Errore di rete durante aggiornamento policy', 'error');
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
        const hasPwd = Boolean(mt.has_password);

        const cardHtml = `
            <div class="terminal-card ${isRunning ? 'card-running' : 'card-stopped'}" id="card-${mt.id}">
                <!-- Top Section: Identity & Status -->
                <div class="card-top-bar">
                    <div class="card-identity">
                        <div class="card-name-wrapper" id="name-container-${mt.id}">
                            <h3 class="card-title" id="name-display-${mt.id}" title="Clicca per rinominare" onclick="startRename('${mt.id}')">${escapeHtml(mt.name)}</h3>
                            <button class="rename-inline-btn" title="Modifica nome" onclick="startRename('${mt.id}')">
                                <i class="fa-solid fa-pen"></i>
                            </button>
                        </div>
                        <div class="rename-box" id="rename-box-${mt.id}" style="display: none;">
                            <input type="text" class="rename-input" id="rename-input-${mt.id}" value="${escapeHtml(mt.name)}" maxlength="50" onkeydown="handleRenameKey(event, '${mt.id}')">
                            <button class="rename-btn-confirm" onclick="saveRename('${mt.id}')" title="Salva"><i class="fa-solid fa-check"></i></button>
                            <button class="rename-btn-cancel" onclick="cancelRename('${mt.id}')" title="Annulla"><i class="fa-solid fa-xmark"></i></button>
                        </div>
                        <div class="card-id-strip">
                            <span class="id-pill" title="UID Terminale"><i class="fa-solid fa-fingerprint"></i> ${mt.id}</span>
                            <span class="broker-pill" title="Server / Broker"><i class="fa-solid fa-server"></i> ${escapeHtml(mt.server || 'Standard')}</span>
                        </div>
                    </div>

                    <div class="card-top-actions">
                        <div class="status-indicator ${isRunning ? 'status-running' : 'status-stopped'}">
                            <span class="status-pulse-dot"></span>
                            <span class="status-label">${mt.status}</span>
                        </div>
                        <div class="primary-control-wrapper">
                            ${isRunning ? `
                                <button class="btn-ctrl btn-stop" title="Ferma MT5" onclick="stopMT('${mt.id}')">
                                    <i class="fa-solid fa-stop"></i> Stop
                                </button>
                            ` : `
                                <button class="btn-ctrl btn-start" title="Avvia MT5" onclick="startMT('${mt.id}', '${escapeHtml(mt.name)}', ${hasPwd})">
                                    <i class="fa-solid fa-play"></i> Start
                                </button>
                            `}
                        </div>
                    </div>
                </div>

                <!-- Middle Section: Financial Metrics -->
                <div class="card-metrics-section">
                    <div class="metrics-grid">
                        <div class="metric-card metric-equity">
                            <span class="metric-label"><i class="fa-solid fa-scale-balanced"></i> Equity</span>
                            <span class="metric-value font-mono">${mt.equity !== '-' ? '$' + Number(mt.equity).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) : '-'}</span>
                        </div>
                        <div class="metric-card metric-balance">
                            <span class="metric-label"><i class="fa-solid fa-wallet"></i> Balance</span>
                            <span class="metric-value font-mono">${mt.balance !== '-' ? '$' + Number(mt.balance).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) : '-'}</span>
                        </div>
                        <div class="metric-card metric-profit">
                            <span class="metric-label"><i class="fa-solid fa-arrow-trend-up"></i> Profit / P&L</span>
                            <span class="metric-value font-mono ${Number(mt.profit) > 0 ? 'profit-pos' : Number(mt.profit) < 0 ? 'profit-neg' : 'profit-zero'}">
                                ${mt.profit !== '-' ? (Number(mt.profit) >= 0 ? '+$' : '-$') + Math.abs(Number(mt.profit)).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) : '-'}
                            </span>
                        </div>
                        <div class="metric-card metric-margin">
                            <span class="metric-label"><i class="fa-solid fa-shield-halved"></i> Free Margin</span>
                            <span class="metric-value font-mono">${mt.margin !== '-' ? '$' + Number(mt.margin).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) : '-'}</span>
                        </div>
                    </div>
                </div>

                <!-- Bottom Section: Technical Specs & Quick Tools -->
                <div class="card-footer-bar">
                    <div class="card-footer-specs">
                        <span class="spec-tag"><i class="fa-solid fa-hashtag"></i> Conto: <strong>${mt.account_id || mt.login}</strong></span>
                    </div>
                    <div class="card-footer-tools">
                        <button class="tool-btn tool-telemetry" title="Dettagli e Telemetria (Posizioni, Storico, Expert e Grafici, Log)" onclick="openTelemetryModal('${mt.id}', '${escapeHtml(mt.name)}')">
                            <i class="fa-solid fa-chart-pie"></i> <span>Telemetria</span>
                        </button>
                        <button class="tool-btn tool-icon-btn" title="${hasPwd ? 'Aggiorna Password Conto' : 'Password mancante: clicca per inserirla'}" onclick="openPasswordModal('${mt.id}', '${escapeHtml(mt.name)}', false)" style="${!hasPwd ? 'color: #d97706; border-color: #f59e0b;' : ''}">
                            <i class="fa-solid fa-key"></i>
                        </button>
                        <button class="tool-btn tool-icon-btn tool-delete" title="Elimina Terminale" onclick="deleteMT('${mt.id}')">
                            <i class="fa-solid fa-trash-can"></i>
                        </button>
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
        const nameInput = document.getElementById('param_name');
        const customName = nameInput ? nameInput.value.trim() : '';
        const user = document.getElementById('param_user').value.trim();
        const accountId = parseInt(document.getElementById('param_account_id').value, 10);
        const passwordInput = document.getElementById('param_password');
        const passwordVal = passwordInput ? passwordInput.value : '';
        const serverName = document.getElementById('param_server').value.trim();

        // Handle servers.dat file upload if present
        let serversDatBase64 = null;
        const fileInput = document.getElementById('param_servers_dat');
        if (fileInput && fileInput.files && fileInput.files[0]) {
            serversDatBase64 = await readFileAsBase64(fileInput.files[0]);
        }

        const payload = {
            user: user,
            account_id: accountId,
            password: passwordVal || undefined,
            name: customName || undefined,
            server_name: serverName,
            servers_dat: serversDatBase64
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

/* METODO: start_mt (con richiesta password se mancante in memoria) */
let currentPasswordTerminalId = null;
let currentPasswordTerminalName = null;
let startAfterPassword = false;

async function startMT(id, name = '', hasPassword = true) {
    if (!hasPassword) {
        openPasswordModal(id, name || id, true);
        return;
    }

    try {
        showToast(`Avvio terminale ${id}...`, 'info');
        const response = await fetch(`/api/terminals/${id}/start`, { method: 'POST' });
        const data = await response.json();

        if (response.ok) {
            showToast(data.message || `Terminale ${id} avviato!`, 'success');
            loadTerminals();
        } else if (response.status === 400 && (data.detail || '').toLowerCase().includes('password')) {
            openPasswordModal(id, name || id, true);
        } else {
            showToast(data.detail || `Errore avvio terminale ${id}`, 'error');
        }
    } catch (err) {
        showToast(`Errore di rete durante l'avvio: ${err.message}`, 'error');
    }
}

function openPasswordModal(id, name, shouldStart = true) {
    currentPasswordTerminalId = id;
    currentPasswordTerminalName = name || id;
    startAfterPassword = shouldStart;

    const sub = document.getElementById('passwordModalSubtitle');
    if (sub) sub.textContent = `Terminale: ${currentPasswordTerminalName} (${id})`;

    const input = document.getElementById('terminal_password_input');
    if (input) {
        input.value = '';
        input.type = 'password';
    }
    const eyeIcon = document.getElementById('modalPwdEyeIcon');
    if (eyeIcon) {
        eyeIcon.classList.remove('fa-eye-slash');
        eyeIcon.classList.add('fa-eye');
    }

    const submitBtn = document.getElementById('passwordSubmitBtn');
    if (submitBtn) {
        submitBtn.innerHTML = shouldStart
            ? '<i class="fa-solid fa-play"></i> Salva e Avvia'
            : '<i class="fa-solid fa-floppy-disk"></i> Salva Password';
    }

    document.getElementById('passwordModal')?.classList.add('open');
    setTimeout(() => input?.focus(), 50);
}

function closePasswordModal() {
    document.getElementById('passwordModal')?.classList.remove('open');
    currentPasswordTerminalId = null;
    currentPasswordTerminalName = null;
}

function toggleModalPwdVisibility() {
    const input = document.getElementById('terminal_password_input');
    const icon = document.getElementById('modalPwdEyeIcon');
    if (!input || !icon) return;
    if (input.type === 'password') {
        input.type = 'text';
        icon.classList.remove('fa-eye');
        icon.classList.add('fa-eye-slash');
    } else {
        input.type = 'password';
        icon.classList.remove('fa-eye-slash');
        icon.classList.add('fa-eye');
    }
}

async function handlePasswordSubmit(event) {
    event.preventDefault();
    if (!currentPasswordTerminalId) return;

    const id = currentPasswordTerminalId;
    const shouldStart = startAfterPassword;
    const input = document.getElementById('terminal_password_input');
    const pwd = input ? input.value.trim() : '';

    if (!pwd) {
        showToast('Inserisci una password valida', 'warning');
        return;
    }

    const submitBtn = document.getElementById('passwordSubmitBtn');
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Attendere...';
    }

    try {
        if (shouldStart) {
            const response = await fetch(`/api/terminals/${encodeURIComponent(id)}/start`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ password: pwd })
            });
            const data = await response.json();
            if (response.ok) {
                showToast(data.message || `Terminale ${id} avviato!`, 'success');
                closePasswordModal();
                loadTerminals();
            } else {
                showToast(data.detail || `Errore avvio terminale ${id}`, 'error');
            }
        } else {
            const response = await fetch(`/api/terminals/${encodeURIComponent(id)}/password`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ password: pwd })
            });
            const data = await response.json();
            if (response.ok) {
                showToast(data.message || 'Password aggiornata!', 'success');
                closePasswordModal();
                loadTerminals();
            } else {
                showToast(data.detail || 'Errore aggiornamento password', 'error');
            }
        }
    } catch (err) {
        showToast(`Errore di rete: ${err.message}`, 'error');
    } finally {
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = shouldStart
                ? '<i class="fa-solid fa-play"></i> Salva e Avvia'
                : '<i class="fa-solid fa-floppy-disk"></i> Salva Password';
        }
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

/* Modifica Nome Terminale Inline */
function startRename(id) {
    const nameContainer = document.getElementById(`name-container-${id}`);
    const renameBox = document.getElementById(`rename-box-${id}`);
    const renameInput = document.getElementById(`rename-input-${id}`);
    if (nameContainer && renameBox && renameInput) {
        nameContainer.style.display = 'none';
        renameBox.style.display = 'inline-flex';
        renameInput.focus();
        renameInput.select();
    }
}

function cancelRename(id) {
    const nameContainer = document.getElementById(`name-container-${id}`);
    const renameBox = document.getElementById(`rename-box-${id}`);
    const renameInput = document.getElementById(`rename-input-${id}`);
    const nameDisplay = document.getElementById(`name-display-${id}`);
    if (nameContainer && renameBox) {
        if (renameInput && nameDisplay) {
            renameInput.value = nameDisplay.textContent.trim();
        }
        renameBox.style.display = 'none';
        nameContainer.style.display = 'inline-flex';
    }
}

function handleRenameKey(event, id) {
    if (event.key === 'Enter') {
        event.preventDefault();
        saveRename(id);
    } else if (event.key === 'Escape') {
        event.preventDefault();
        cancelRename(id);
    }
}

async function saveRename(id) {
    const renameInput = document.getElementById(`rename-input-${id}`);
    const nameDisplay = document.getElementById(`name-display-${id}`);
    if (!renameInput) return;

    const newName = renameInput.value.trim();
    if (!newName) {
        showToast('Il nome del terminale non può essere vuoto', 'warning');
        renameInput.focus();
        return;
    }

    if (nameDisplay && newName === nameDisplay.textContent.trim()) {
        cancelRename(id);
        return;
    }

    try {
        const response = await fetch(`/api/terminals/${encodeURIComponent(id)}/name`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: newName })
        });

        const data = await response.json();
        if (response.ok) {
            if (nameDisplay) {
                nameDisplay.textContent = newName;
                nameDisplay.title = `Clicca per modificare il nome: ${newName}`;
            }
            cancelRename(id);
            showToast(`Nome aggiornato in "${newName}"`, 'success');
        } else {
            showToast(data.detail || 'Errore durante la rinomina del terminale', 'error');
        }
    } catch (err) {
        showToast('Errore di rete durante il salvataggio del nome', 'error');
    }
}

/* Modal Open/Close Controls */
function openCreateModal() {
    document.getElementById('createModal').classList.add('open');
}

function closeCreateModal() {
    document.getElementById('createModal').classList.remove('open');
}

function closeAllModals() {
    closeCreateModal();
    closePasswordModal();
    closeTelemetryModal();
}

/* Cleanup Modal (Pulizia selettiva o completa di mt_instances e instances.json) */
let isCleanupSubmitting = false;

async function openCleanupModal() {
    const dialog = document.getElementById('cleanupModal');
    const listContainer = document.getElementById('cleanupListContainer');
    const clearAllCheckbox = document.getElementById('cleanupClearAll');
    const deleteFilesCheckbox = document.getElementById('cleanupDeleteFiles');
    const countLabel = document.getElementById('cleanupListCount');

    if (!dialog || !listContainer) return;

    if (clearAllCheckbox) {
        clearAllCheckbox.checked = false;
        clearAllCheckbox.indeterminate = false;
    }
    if (deleteFilesCheckbox) deleteFilesCheckbox.checked = false;
    if (countLabel) countLabel.textContent = 'Terminali trovati: ...';
    listContainer.innerHTML = '<div class="cleanup-empty-state"><i class="fa-solid fa-spinner fa-spin"></i><span>Caricamento istanze...</span></div>';
    updateCleanupSummary();

    if (!dialog.open) {
        dialog.showModal();
    }

    try {
        const response = await fetch('/api/terminals?_t=' + Date.now());
        if (!response.ok) throw new Error('Impossibile recuperare la lista dei terminali');
        const terminals = await response.json();
        renderCleanupList(terminals);
    } catch (err) {
        listContainer.innerHTML = `<div class="cleanup-empty-state"><i class="fa-solid fa-triangle-exclamation"></i><span>${escapeHtml(err.message)}</span></div>`;
        if (countLabel) countLabel.textContent = 'Terminali trovati: 0';
        updateCleanupSummary();
    }
}

function closeCleanupModal() {
    if (isCleanupSubmitting) return;
    const dialog = document.getElementById('cleanupModal');
    if (dialog?.open) {
        dialog.close();
    }
}

function renderCleanupList(terminals) {
    const listContainer = document.getElementById('cleanupListContainer');
    const countLabel = document.getElementById('cleanupListCount');
    if (!listContainer) return;

    const sorted = [...(terminals || [])].sort((a, b) => {
        if (Boolean(a.running) !== Boolean(b.running)) {
            return a.running ? -1 : 1;
        }
        return String(a.id || '').localeCompare(String(b.id || ''));
    });

    if (countLabel) {
        countLabel.textContent = `Terminali trovati: ${sorted.length}`;
    }

    if (sorted.length === 0) {
        listContainer.innerHTML = `
            <div class="cleanup-empty-state">
                <i class="fa-solid fa-inbox"></i>
                <span>Nessuna istanza MT5 presente al momento.</span>
                <span>Puoi comunque spuntare <strong>Pulisci tutto</strong> per azzerare il dizionario interno e <code>instances.json</code>.</span>
            </div>
        `;
        updateCleanupSummary();
        return;
    }

    const preSelectAll = Boolean(document.getElementById('cleanupClearAll')?.checked);

    listContainer.innerHTML = '';
    sorted.forEach((mt, idx) => {
        const isRunning = Boolean(mt.running) || mt.status === 'Running';
        const itemId = `cleanup-item-${idx}`;
        const rowHtml = `
            <label class="cleanup-item ${preSelectAll ? 'is-selected' : ''}" for="${itemId}">
                <input type="checkbox" id="${itemId}" class="cleanup-item-checkbox"
                    value="${escapeHtml(mt.id)}" data-running="${isRunning ? '1' : '0'}"
                    ${preSelectAll ? 'checked' : ''}
                    onchange="handleCleanupItemChange()">
                <div class="cleanup-item-info">
                    <div class="cleanup-item-title-row">
                        <span class="cleanup-item-name">${escapeHtml(mt.name || mt.id)}</span>
                        <span class="id-pill"><i class="fa-solid fa-fingerprint"></i> ${escapeHtml(mt.id)}</span>
                    </div>
                    <div class="cleanup-item-meta">
                        <span><i class="fa-solid fa-server"></i> ${escapeHtml(mt.server || 'Standard')}</span>
                        <span><i class="fa-solid fa-hashtag"></i> Conto: ${escapeHtml(mt.account_id || mt.login || '-')}</span>
                    </div>
                </div>
                <div class="status-indicator ${isRunning ? 'status-running' : 'status-stopped'}">
                    <span class="status-pulse-dot"></span>
                    <span class="status-label">${isRunning ? 'Running' : 'Stopped'}</span>
                </div>
            </label>
        `;
        listContainer.insertAdjacentHTML('beforeend', rowHtml);
    });

    updateCleanupSummary();
}

function handleCleanupClearAllChange(isChecked) {
    const clearAllCheckbox = document.getElementById('cleanupClearAll');
    if (clearAllCheckbox) {
        clearAllCheckbox.indeterminate = false;
    }
    const checkboxes = document.querySelectorAll('#cleanupListContainer .cleanup-item-checkbox');
    checkboxes.forEach(cb => {
        cb.checked = isChecked;
        cb.closest('.cleanup-item')?.classList.toggle('is-selected', isChecked);
    });
    updateCleanupSummary();
}

function handleCleanupItemChange() {
    const checkboxes = Array.from(document.querySelectorAll('#cleanupListContainer .cleanup-item-checkbox'));
    const clearAllCheckbox = document.getElementById('cleanupClearAll');

    let checkedCount = 0;
    checkboxes.forEach(cb => {
        cb.closest('.cleanup-item')?.classList.toggle('is-selected', cb.checked);
        if (cb.checked) {
            checkedCount += 1;
        }
    });

    if (clearAllCheckbox && checkboxes.length > 0) {
        const allChecked = checkedCount === checkboxes.length;
        const someChecked = checkedCount > 0 && checkedCount < checkboxes.length;
        clearAllCheckbox.checked = allChecked;
        clearAllCheckbox.indeterminate = someChecked;
    }

    updateCleanupSummary();
}

function updateCleanupSummary() {
    const checkboxes = Array.from(document.querySelectorAll('#cleanupListContainer .cleanup-item-checkbox'));
    const selected = checkboxes.filter(cb => cb.checked);
    const runningSelected = selected.filter(cb => cb.dataset.running === '1');

    const clearAll = Boolean(document.getElementById('cleanupClearAll')?.checked);
    const deleteFiles = Boolean(document.getElementById('cleanupDeleteFiles')?.checked);
    const deleteFilesRow = document.getElementById('cleanupDeleteFilesRow');
    const selectedPill = document.getElementById('cleanupSelectedCount');
    const warningBanner = document.getElementById('cleanupWarningBanner');
    const submitBtn = document.getElementById('cleanupSubmitBtn');

    if (deleteFilesRow) {
        deleteFilesRow.classList.toggle('is-active', deleteFiles);
    }

    const effectiveSelection = clearAll || selected.length > 0;

    if (selectedPill) {
        if (clearAll) {
            selectedPill.textContent = checkboxes.length > 0
                ? `Tutte (${checkboxes.length}) + Reset`
                : 'Reset completo';
        } else {
            selectedPill.textContent = selected.length === 1
                ? '1 selezionato'
                : `${selected.length} selezionati`;
        }
        selectedPill.classList.toggle('has-selection', effectiveSelection);
    }

    if (warningBanner) {
        const notices = [];
        if (runningSelected.length > 0) {
            notices.push(
                runningSelected.length === 1
                    ? '1 terminale selezionato è attivo e verrà fermato automaticamente prima della rimozione.'
                    : `${runningSelected.length} terminali selezionati sono attivi e verranno fermati automaticamente prima della rimozione.`
            );
        }
        if (deleteFiles && effectiveSelection) {
            notices.push('Azione irreversibile: verranno eliminate anche le cartelle su disco dei terminali rimossi.');
        }

        if (notices.length > 0) {
            warningBanner.hidden = false;
            warningBanner.classList.toggle('is-danger', deleteFiles && effectiveSelection);
            warningBanner.innerHTML = `<i class="fa-solid fa-triangle-exclamation"></i><span>${notices.map(escapeHtml).join(' ')}</span>`;
        } else {
            warningBanner.hidden = true;
            warningBanner.classList.remove('is-danger');
            warningBanner.innerHTML = '';
        }
    }

    if (submitBtn && !isCleanupSubmitting) {
        submitBtn.disabled = !effectiveSelection;
        let label = 'Rimuovi Selezionati';
        if (clearAll) {
            label = deleteFiles ? 'Pulisci Tutto ed Elimina File' : 'Pulisci Tutto';
        } else if (selected.length === 1) {
            label = deleteFiles ? 'Rimuovi 1 Istanza ed Elimina File' : 'Rimuovi 1 Istanza';
        } else if (selected.length > 1) {
            label = deleteFiles
                ? `Rimuovi ${selected.length} Istanze ed Elimina File`
                : `Rimuovi ${selected.length} Istanze`;
        }
        submitBtn.innerHTML = `<i class="fa-solid fa-trash-can"></i> ${label}`;
    }
}

async function handleCleanupSubmit(event) {
    event.preventDefault();
    if (isCleanupSubmitting) return;

    const selectedIds = Array.from(
        document.querySelectorAll('#cleanupListContainer .cleanup-item-checkbox:checked')
    ).map(cb => cb.value);
    const clearAll = Boolean(document.getElementById('cleanupClearAll')?.checked);
    const deleteFiles = Boolean(document.getElementById('cleanupDeleteFiles')?.checked);

    if (!clearAll && selectedIds.length === 0) {
        showToast('Seleziona almeno un terminale oppure attiva "Pulisci tutto".', 'warning');
        return;
    }

    const dialog = document.getElementById('cleanupModal');
    const submitBtn = document.getElementById('cleanupSubmitBtn');
    isCleanupSubmitting = true;
    dialog?.setAttribute('closedby', 'none');
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Pulizia in corso...';
    }

    try {
        const response = await fetch('/api/instances/clear', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                instance_ids: selectedIds,
                clear_all: clearAll,
                delete_files: deleteFiles
            })
        });

        const resData = await response.json();
        if (response.ok) {
            showToast(resData.message || 'Pulizia completata con successo!', 'success');
            isCleanupSubmitting = false;
            dialog?.setAttribute('closedby', 'any');
            closeCleanupModal();
            lastTerminalsJson = null;
            await loadTerminals();
        } else {
            showToast(resData.detail || 'Errore durante la pulizia delle istanze', 'error');
        }
    } catch (err) {
        showToast(`Errore di rete durante la pulizia: ${err.message}`, 'error');
    } finally {
        isCleanupSubmitting = false;
        dialog?.setAttribute('closedby', 'any');
        updateCleanupSummary();
    }
}

/* Backup Export */
async function exportBackup() {
    try {
        showToast('Preparazione export configurazione...', 'info');
        const res = await fetch('/api/status/terminals');
        if (!res.ok) throw new Error('Errore export API');
        const exportData = await res.json();

        const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `mt5_backup_${new Date().toISOString().slice(0, 10)}.json`;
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

/* Telemetry Modal & Data Fetching (Posizioni, Storico, Expert e Grafici, Log) */
let currentTelemetryTerminalId = null;
let currentTelemetryTerminalName = null;
let activeTelemetryTab = 'positions';
let currentCachedLogs = { terminal_logs: {}, mql5_logs: {} };

async function openTelemetryModal(id, name) {
    currentTelemetryTerminalId = id;
    currentTelemetryTerminalName = name || id;

    const sub = document.getElementById('telemetrySubtitle');
    if (sub) sub.textContent = `Terminale: ${currentTelemetryTerminalName} (${id})`;

    document.getElementById('telemetryModal').classList.add('open');
    switchTelemetryTab(activeTelemetryTab || 'positions');
}

function closeTelemetryModal() {
    document.getElementById('telemetryModal')?.classList.remove('open');
    currentTelemetryTerminalId = null;
}

function switchTelemetryTab(tabName) {
    activeTelemetryTab = tabName;

    document.querySelectorAll('.telemetry-tabs .tab-btn').forEach(btn => btn.classList.remove('active'));
    document.querySelectorAll('.telemetry-body .tab-pane').forEach(pane => pane.classList.remove('active'));

    document.getElementById(`tabBtn-${tabName}`)?.classList.add('active');
    document.getElementById(`pane-${tabName}`)?.classList.add('active');

    loadActiveTelemetryTabData();
}

function refreshCurrentTelemetry() {
    const icon = document.getElementById('telemetryRefreshIcon');
    if (icon) icon.classList.add('fa-spin');
    loadActiveTelemetryTabData().finally(() => {
        setTimeout(() => icon?.classList.remove('fa-spin'), 400);
    });
}

async function loadActiveTelemetryTabData() {
    if (!currentTelemetryTerminalId) return;
    const id = currentTelemetryTerminalId;

    if (activeTelemetryTab === 'positions') {
        await loadTelemetryPositions(id);
    } else if (activeTelemetryTab === 'history') {
        await loadTelemetryHistory(id);
    } else if (activeTelemetryTab === 'charts') {
        await loadTelemetryCharts(id);
    } else if (activeTelemetryTab === 'logs') {
        await loadTelemetryLogs(id);
    }
}

async function loadTelemetryPositions(id) {
    const posContainer = document.getElementById('positionsTableContainer');
    const ordContainer = document.getElementById('ordersTableContainer');
    const badge = document.getElementById('openPositionsCount');

    try {
        const res = await fetch(`/api/terminals/${id}/positions`);
        if (!res.ok) throw new Error('Errore recupero posizioni');
        const data = await res.json();

        const positions = data.positions || {};
        const orders = data.orders || {};
        const posKeys = Object.keys(positions);
        const ordKeys = Object.keys(orders);

        if (badge) badge.textContent = posKeys.length;

        // Render positions
        if (posKeys.length === 0) {
            posContainer.innerHTML = '<div class="empty-tab-state"><i class="fa-solid fa-inbox"></i> Nessuna posizione a mercato attiva</div>';
        } else {
            let html = `
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Ticket</th>
                            <th>Simbolo</th>
                            <th>Tipo</th>
                            <th>Volume</th>
                            <th>Prezzo Apertura</th>
                            <th>S/L</th>
                            <th>T/P</th>
                            <th>Prezzo Attuale</th>
                            <th>Profitto</th>
                        </tr>
                    </thead>
                    <tbody>
            `;
            posKeys.forEach(k => {
                const p = positions[k];
                const isBuy = p.type === 0 || String(p.type).toLowerCase().includes('buy');
                const profit = Number(p.profit || 0);
                const profitClass = profit > 0 ? 'profit-positive' : (profit < 0 ? 'profit-negative' : '');
                html += `
                    <tr>
                        <td><code>#${p.ticket || k}</code></td>
                        <td><strong>${p.symbol || '-'}</strong></td>
                        <td><span class="badge-trade ${isBuy ? 'trade-buy' : 'trade-sell'}">${isBuy ? 'BUY' : 'SELL'}</span></td>
                        <td>${p.volume !== undefined ? p.volume : '-'}</td>
                        <td>${p.price_open !== undefined ? p.price_open : '-'}</td>
                        <td>${p.sl !== undefined ? p.sl : '-'}</td>
                        <td>${p.tp !== undefined ? p.tp : '-'}</td>
                        <td>${p.price_current !== undefined ? p.price_current : '-'}</td>
                        <td class="${profitClass}"><strong>${profit >= 0 ? '+$' : '-$'}${Math.abs(profit).toFixed(2)}</strong></td>
                    </tr>
                `;
            });
            html += '</tbody></table>';
            posContainer.innerHTML = html;
        }

        // Render pending orders
        if (ordKeys.length === 0) {
            ordContainer.innerHTML = '<div class="empty-tab-state"><i class="fa-solid fa-inbox"></i> Nessun ordine pendente attivo</div>';
        } else {
            let html = `
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Ticket</th>
                            <th>Simbolo</th>
                            <th>Tipo Ordine</th>
                            <th>Volume</th>
                            <th>Prezzo Ordine</th>
                            <th>S/L</th>
                            <th>T/P</th>
                            <th>Stato</th>
                        </tr>
                    </thead>
                    <tbody>
            `;
            ordKeys.forEach(k => {
                const o = orders[k];
                html += `
                    <tr>
                        <td><code>#${o.ticket || k}</code></td>
                        <td><strong>${o.symbol || '-'}</strong></td>
                        <td><span class="badge-trade trade-pending">${o.type || 'Ordine'}</span></td>
                        <td>${o.volume_initial || o.volume || '-'}</td>
                        <td>${o.price_open !== undefined ? o.price_open : '-'}</td>
                        <td>${o.sl !== undefined ? o.sl : '-'}</td>
                        <td>${o.tp !== undefined ? o.tp : '-'}</td>
                        <td>Attivo</td>
                    </tr>
                `;
            });
            html += '</tbody></table>';
            ordContainer.innerHTML = html;
        }
    } catch (e) {
        posContainer.innerHTML = `<div class="empty-tab-state text-danger"><i class="fa-solid fa-triangle-exclamation"></i> ${e.message}</div>`;
    }
}

async function loadTelemetryHistory(id) {
    const container = document.getElementById('historyTableContainer');
    try {
        const res = await fetch(`/api/terminals/${id}/history`);
        if (!res.ok) throw new Error('Errore recupero storico');
        const data = await res.json();

        const history = data.history || {};
        const keys = Object.keys(history);

        if (keys.length === 0) {
            container.innerHTML = '<div class="empty-tab-state"><i class="fa-solid fa-inbox"></i> Nessuna transazione registrata nello storico</div>';
            return;
        }

        let html = `
            <table class="data-table">
                <thead>
                    <tr>
                        <th>Pos ID</th>
                        <th>Simbolo</th>
                        <th>Volume In/Out</th>
                        <th>Prezzo Entrata</th>
                        <th>Prezzo Uscita</th>
                        <th>Profitto Realizzato</th>
                    </tr>
                </thead>
                <tbody>
        `;
        keys.forEach(k => {
            const h = history[k];
            const dealIn = h.in || {};
            const dealOut = h.out || {};
            const symbol = dealIn.symbol || dealOut.symbol || '-';
            const profit = Number(dealOut.profit || 0);
            const profitClass = profit > 0 ? 'profit-positive' : (profit < 0 ? 'profit-negative' : '');
            html += `
                <tr>
                    <td><code>#${k}</code></td>
                    <td><strong>${symbol}</strong></td>
                    <td>${dealIn.volume || '-'}${dealOut.volume ? ' / ' + dealOut.volume : ''}</td>
                    <td>${dealIn.price || '-'}</td>
                    <td>${dealOut.price || '-'}</td>
                    <td class="${profitClass}"><strong>${profit >= 0 ? '+$' : '-$'}${Math.abs(profit).toFixed(2)}</strong></td>
                </tr>
            `;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    } catch (e) {
        container.innerHTML = `<div class="empty-tab-state text-danger"><i class="fa-solid fa-triangle-exclamation"></i> ${e.message}</div>`;
    }
}

async function loadTelemetryCharts(id) {
    const container = document.getElementById('chartsContainer');
    try {
        const res = await fetch(`/api/terminals/${id}/charts`);
        if (!res.ok) throw new Error('Errore recupero grafici');
        const data = await res.json();

        const charts = data.configured_charts || [];
        if (charts.length === 0) {
            container.innerHTML = '<div class="empty-tab-state"><i class="fa-solid fa-layer-group"></i> Nessun grafico configurato nel profilo</div>';
            return;
        }

        let html = '<div class="charts-grid">';
        charts.forEach(c => {
            html += `
                <div class="chart-summary-card">
                    <div class="chart-header">
                        <span class="chart-symbol">${c.symbol}</span>
                        <span class="chart-tf">${c.time_frame}</span>
                    </div>
                    <div class="chart-details">
                        <div><i class="fa-solid fa-robot"></i> Expert: <strong>${c.expert_name || 'Nessuno'}</strong></div>
                        <div><i class="fa-solid fa-wave-square"></i> Indicatore: <strong>${c.indicator_name || 'Nessuno'}</strong></div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    } catch (e) {
        container.innerHTML = `<div class="empty-tab-state text-danger"><i class="fa-solid fa-triangle-exclamation"></i> ${e.message}</div>`;
    }
}

async function loadTelemetryLogs(id) {
    const viewer = document.getElementById('logViewerContainer');
    viewer.innerHTML = '<div class="log-line text-muted"><i class="fa-solid fa-spinner fa-spin"></i> Caricamento file di log...</div>';

    try {
        const res = await fetch(`/api/terminals/${id}/logs`);
        if (!res.ok) throw new Error('Errore recupero log');
        currentCachedLogs = await res.json();
        renderActiveLogs();
    } catch (e) {
        viewer.innerHTML = `<div class="log-line text-danger"><i class="fa-solid fa-triangle-exclamation"></i> ${e.message}</div>`;
    }
}

function renderActiveLogs() {
    const viewer = document.getElementById('logViewerContainer');
    const selectedSource = document.querySelector('input[name="logSource"]:checked')?.value || 'terminal';

    const logsObj = selectedSource === 'mql5' ? (currentCachedLogs.mql5_logs || {}) : (currentCachedLogs.terminal_logs || {});
    const fileNames = Object.keys(logsObj);

    if (fileNames.length === 0) {
        viewer.innerHTML = `<div class="log-line text-muted">Nessun file di log trovato per ${selectedSource === 'mql5' ? 'MQL5/Experts' : 'Terminale MT5'}.</div>`;
        return;
    }

    let html = '';
    fileNames.forEach(name => {
        html += `<div class="log-file-header"><i class="fa-regular fa-file-lines"></i> ${name}</div>`;
        const lines = logsObj[name] || [];
        if (lines.length === 0) {
            html += `<div class="log-line text-muted">File vuoto</div>`;
        } else {
            lines.forEach((line, idx) => {
                html += `<div class="log-line"><span class="log-num">${idx + 1}</span><span class="log-text">${escapeHtml(line)}</span></div>`;
            });
        }
    });

    viewer.innerHTML = html;
    viewer.scrollTop = viewer.scrollHeight;
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
