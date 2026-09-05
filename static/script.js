document.addEventListener('DOMContentLoaded', () => {
    loadTerminals();
});

async function loadTerminals() {
    try {
        const response = await fetch('/api/terminals');
        const terminals = await response.json();
        renderTerminals(terminals);
    } catch (error) {
        console.error('Errore nel caricamento:', error);
    }
}

function renderTerminals(terminals) {
    const container = document.getElementById('terminalsContainer');
    container.innerHTML = '';

    terminals.forEach(mt => {
        const isRunning = mt.status === 'Running';
        const cardHtml = `
            <div class="terminal-card">
                <div class="card-header">
                    <div class="card-title-group">
                        <span class="instance-badge">...${mt.id}</span>
                        <span class="card-title">${mt.name}</span>
                    </div>
                    <div class="card-controls">
                        <span class="status-badge ${isRunning ? 'running' : 'stopped'}">
                            <i class="fa-solid fa-square"></i> ${mt.status}
                        </span>
                        <button class="icon-btn" title="Start MT" onclick="startMT('${mt.id}')" ${isRunning ? 'disabled style="opacity:0.4;"' : ''}>
                            <i class="fa-solid fa-play"></i>
                        </button>
                        <button class="icon-btn" title="Stop MT" onclick="stopMT('${mt.id}')" ${!isRunning ? 'disabled style="opacity:0.4;"' : ''}>
                            <i class="fa-solid fa-pause"></i>
                        </button>
                        <button class="icon-btn delete-btn" title="Elimina MT" onclick="deleteMT('${mt.id}')">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </div>
                </div>
                <div class="metrics-grid">
                    <div class="metric-item">
                        <span class="metric-label">Balance:</span>
                        <span class="metric-value">${mt.balance !== '-' ? '$' + mt.balance : '-'}</span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-label">Profit:</span>
                        <span class="metric-value" style="color: ${mt.profit > 0 ? '#10b981' : '#4b5563'}">
                            ${mt.profit !== '-' ? '$' + mt.profit : '-'}
                        </span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-label">Equity:</span>
                        <span class="metric-value ${mt.equity !== '-' ? 'equity-badge' : ''}">
                            ${mt.equity !== '-' ? '$' + mt.equity : '- %'}
                        </span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-label">Margin:</span>
                        <span class="metric-value">${mt.margin !== '-' ? '$' + mt.margin : '-'}</span>
                    </div>
                </div>
            </div>
        `;
        container.insertAdjacentHTML('beforeend', cardHtml);
    });
}

// METODO: create_mt
async function handleCreateMT(event) {
    event.preventDefault();
    const payload = {
        name: document.getElementById('param_name').value,
        path: document.getElementById('param_path').value,
        login: parseInt(document.getElementById('param_login').value),
        password: document.getElementById('param_password').value,
        server: document.getElementById('param_server').value
    };

    const response = await fetch('/api/terminals', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });

    if (response.ok) {
        closeModal();
        document.getElementById('createForm').reset();
        loadTerminals();
    }
}
// METODO: start_mt
async function startMT(id) {
    const response = await fetch('/api/terminals/${id}/start', { method: 'POST' });
    if (response.ok) loadTerminals();
}

// METODO: stop_mt
async function stopMT(id) {
    const response = await fetch('/api/terminals/${id}/stop', { method: 'POST' });
    if (response.ok) loadTerminals();
}

// METODO: delete_mt
async function deleteMT(id) {
    if (!confirm('Sei sicuro di voler eliminare questo terminale?')) return;
    const response = await fetch('/api/terminals/${id}', { method: 'DELETE' });
    if (response.ok) loadTerminals();
}

function openModal() { document.getElementById('createModal').classList.add('open'); }
function closeModal() { document.getElementById('createModal').classList.remove('open'); }

