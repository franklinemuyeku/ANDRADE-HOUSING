// Andrade Housing System UI Helper & AJAX Actions

// Toast Notification Manager
function showToast(message, type = 'success') {
    let alertContainer = document.querySelector('.alert-container');
    if (!alertContainer) {
        alertContainer = document.createElement('div');
        alertContainer.className = 'alert-container';
        document.body.appendChild(alertContainer);
    }
    
    const toast = document.createElement('div');
    toast.className = `alert-toast ${type}`;
    
    let icon = '✓';
    if (type === 'error') icon = '✕';
    if (type === 'warning') icon = '⚠';

    const iconSpan = document.createElement('span');
    iconSpan.style.fontWeight = 'bold';
    iconSpan.style.fontSize = '1.1rem';
    iconSpan.style.color = 'var(--text-primary)';
    iconSpan.textContent = icon;

    const msgSpan = document.createElement('span');
    msgSpan.style.fontSize = '0.9rem';
    msgSpan.style.fontWeight = '500';
    msgSpan.textContent = message;

    toast.appendChild(iconSpan);
    toast.appendChild(msgSpan);
    
    alertContainer.appendChild(toast);
    
    // Auto-remove after 4 seconds
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s reverse forwards';
        setTimeout(() => {
            toast.remove();
        }, 300);
    }, 4000);
}

// Theme Management (Light / Dark)
function updateThemeButton(theme) {
    const btn = document.getElementById('theme-toggle-btn');
    if (!btn) return;
    btn.textContent = theme === 'dark' ? '☀️ Light' : '🌙 Dark';
    btn.setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
}

function toggleTheme() {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const nextTheme = isDark ? 'light' : 'dark';
    if (nextTheme === 'dark') {
        document.documentElement.setAttribute('data-theme', 'dark');
    } else {
        document.documentElement.removeAttribute('data-theme');
    }
    localStorage.setItem('andrade-theme', nextTheme);
    updateThemeButton(nextTheme);
}

document.addEventListener('DOMContentLoaded', () => {
    const currentTheme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    updateThemeButton(currentTheme);
});

// Keyless Leaflet Tile Layer (OpenStreetMap with Esri Street Map fallback)
function addKeylessTileLayer(mapInstance) {
    const osmLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        maxZoom: 19
    });

    let switchedToFallback = false;
    osmLayer.on('tileerror', () => {
        if (switchedToFallback) return;
        switchedToFallback = true;
        mapInstance.removeLayer(osmLayer);
        L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}', {
            attribution: 'Tiles &copy; Esri',
            maxZoom: 19
        }).addTo(mapInstance);
    });

    osmLayer.addTo(mapInstance);
}

// Toggle password field visibility
function togglePasswordVisibility(inputId, btn) {
    const input = document.getElementById(inputId);
    if (!input) return;
    if (input.type === 'password') {
        input.type = 'text';
        btn.textContent = 'Hide';
    } else {
        input.type = 'password';
        btn.textContent = 'Show';
    }
}

// Toggle mobile navigation drawer
function toggleMobileNav() {
    const navLinks = document.getElementById('navbar-links');
    if (navLinks) {
        navLinks.classList.toggle('open');
    }
}

// Copy Text helper
function copyToClipboard(elementId, label = 'Text') {
    const el = document.getElementById(elementId);
    if (!el) return;
    const text = (el.innerText || el.value || '').trim();
    navigator.clipboard.writeText(text).then(() => {
        showToast(`${label} copied to clipboard!`, 'success');
    }).catch(() => {
        showToast('Failed to copy text', 'error');
    });
}

// Safaricom M-Pesa STK Push Simulator
function triggerSTKPushSimulation(houseId, amount) {
    const phoneInput = document.getElementById('mpesa_phone');
    const phone = phoneInput ? phoneInput.value.trim() : '';
    if (!phone || phone.length < 9) {
        showToast('Please enter a valid M-Pesa phone number (e.g. 0712345678)', 'error');
        return;
    }
    window.mpesaPhoneNumber = phone;

    // Step 1: Trigger STK Push initiation notice
    showToast('Initiating Safaricom Daraja STK Push...', 'success');

    // Create overlay modal
    const overlay = document.createElement('div');
    overlay.id = 'stk-overlay';
    overlay.style.position = 'fixed';
    overlay.style.top = '0';
    overlay.style.left = '0';
    overlay.style.width = '100vw';
    overlay.style.height = '100vh';
    overlay.style.backgroundColor = 'rgba(24, 24, 27, 0.55)';
    overlay.style.display = 'flex';
    overlay.style.justifyContent = 'center';
    overlay.style.alignItems = 'center';
    overlay.style.zIndex = '9999';
    overlay.style.backdropFilter = 'blur(4px)';
    overlay.style.padding = '1rem';

    overlay.innerHTML = `
        <div class="glass-card" style="width: 100%; max-width: 420px; text-align: center; border-color: var(--primary);">
            <div style="background: var(--primary-soft); color: var(--primary); width: 56px; height: 56px; border-radius: 50%; display: flex; justify-content: center; align-items: center; margin: 0 auto 1.25rem;">
                <span style="font-size: 1.6rem;">📲</span>
            </div>
            <h3 style="font-size: 1.5rem; margin-bottom: 0.5rem; font-family: var(--font-heading);">STK Push Sent</h3>
            <p style="color: var(--text-secondary); font-size: 0.95rem; margin-bottom: 1.5rem; line-height: 1.5;">
                An STK Push has been sent to <strong id="stk-phone-display"></strong>.<br>
                Enter your <strong>M-Pesa PIN</strong> to authorize <strong>KES ${Number(amount).toLocaleString()}</strong>, then enter the 10-character M-Pesa confirmation code below.
            </p>
            <div class="form-group" style="text-align: left;">
                <label class="form-label" style="text-align: center;">10-Character M-Pesa Transaction Code</label>
                <input type="text" id="actual_mpesa_code" class="form-input" placeholder="e.g. SAB123XYZ9" maxlength="10" style="text-align: center; font-size: 1.25rem; letter-spacing: 0.25em; text-transform: uppercase;" autofocus>
            </div>
            <div id="stk-actions" style="display: flex; gap: 1rem; margin-top: 1.5rem;">
                <button type="button" onclick="submitActualMpesaCode(${houseId})" class="btn-primary" style="flex: 1; justify-content: center;">Complete Payment</button>
                <button type="button" onclick="cancelSTKPush()" class="btn-secondary" style="flex: 1; justify-content: center;">Cancel</button>
            </div>
        </div>
    `;

    document.body.appendChild(overlay);
    const phoneDisplay = document.getElementById('stk-phone-display');
    if (phoneDisplay) phoneDisplay.textContent = phone;

    const codeInput = document.getElementById('actual_mpesa_code');
    if (codeInput) {
        codeInput.focus();
        codeInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                submitActualMpesaCode(houseId);
            }
        });
    }
}

function cancelSTKPush() {
    const overlay = document.getElementById('stk-overlay');
    if (overlay) overlay.remove();
    showToast('Transaction cancelled by user', 'warning');
}

function submitActualMpesaCode(houseId) {
    const codeInput = document.getElementById('actual_mpesa_code');
    if (!codeInput) return;
    const mpesaCode = codeInput.value.trim().toUpperCase();
    if (!/^[A-Z0-9]{10}$/.test(mpesaCode)) {
        showToast('Please enter a valid 10-character alphanumeric transaction code', 'error');
        return;
    }

    const overlay = document.getElementById('stk-overlay');
    const titleEl = overlay ? overlay.querySelector('h3') : null;
    const msgEl = overlay ? overlay.querySelector('p') : null;
    const formGroup = overlay ? overlay.querySelector('.form-group') : null;
    const actionsEl = document.getElementById('stk-actions');

    if (overlay) {
        if (titleEl) titleEl.innerText = 'Verifying...';
        if (msgEl) msgEl.textContent = `Verifying M-Pesa transaction ${mpesaCode} and finalizing tenancy record...`;
        if (formGroup) formGroup.style.display = 'none';
        if (actionsEl) actionsEl.style.display = 'none';
    }

    setTimeout(() => {
        fetch(`/tenant/pay-rent/${houseId}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                mpesa_code: mpesaCode,
                phone_number: window.mpesaPhoneNumber || ''
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                if (overlay) overlay.remove();
                showToast('Rent Paid Successfully! Welcome to your new home.', 'success');
                setTimeout(() => {
                    window.location.href = `/tenant/receipt/${data.payment_id}`;
                }, 1200);
            } else {
                if (overlay) {
                    if (titleEl) titleEl.innerText = 'Verification Failed';
                    if (msgEl) msgEl.textContent = data.message || 'Payment processing failed. Please try another code.';
                    if (formGroup) formGroup.style.display = 'block';
                    if (actionsEl) actionsEl.style.display = 'flex';
                }
                showToast(data.message || 'Payment processing failed', 'error');
            }
        })
        .catch(() => {
            if (overlay) overlay.remove();
            showToast('Network error during payment verification', 'error');
        });
    }, 1200);
}

// AJAX Toggle House Occupancy Status (Caretaker & Landlord Dashboards)
function toggleOccupancy(houseId, btnElement, action = null) {
    fetch(`/caretaker/toggle-occupancy/${houseId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: JSON.stringify(action ? { action } : {})
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            showToast(data.message, 'success');

            const parentRow = btnElement.closest('tr');
            if (parentRow) {
                const statusPill = parentRow.querySelector('.status-pill');
                if (statusPill) {
                    statusPill.className = `status-pill ${data.new_status}`;
                    statusPill.innerText = data.total_units > 1
                        ? `${data.available_units}/${data.total_units} avail`
                        : data.new_status;
                }
                const unitsText = parentRow.querySelector('.units-summary-col');
                if (unitsText && typeof data.available_units === 'number') {
                    unitsText.textContent = `${data.occupied_units} occupied · ${data.available_units} available`;
                }
                if (data.new_status === 'vacant' && data.total_units === 1) {
                    const tenantCol = parentRow.querySelector('.tenant-name-col');
                    if (tenantCol) {
                        tenantCol.innerHTML = '<span style="color: var(--text-muted); font-style: italic;">None</span>';
                    }
                }
            }

            if (!action) {
                if (data.new_status === 'occupied') {
                    btnElement.innerText = 'Mark Vacant';
                    btnElement.className = 'btn-secondary';
                } else {
                    btnElement.innerText = 'Mark Occupied';
                    btnElement.className = 'btn-primary';
                }
            }

            const occupiedCounter = document.getElementById('stat-occupied-count');
            const vacantCounter = document.getElementById('stat-vacant-count');
            if (occupiedCounter && vacantCounter) {
                const delta = action === 'vacate' ? -1 : (action === 'occupy' ? 1 : (data.new_status === 'occupied' ? 1 : -1));
                occupiedCounter.innerText = Math.max(0, parseInt(occupiedCounter.innerText, 10) + delta);
                vacantCounter.innerText = Math.max(0, parseInt(vacantCounter.innerText, 10) - delta);
            }
        } else {
            showToast(data.message || 'Operation failed', 'error');
        }
    })
    .catch(() => {
        showToast('Error communicating with server', 'error');
    });
}

// AJAX Update Maintenance Issue Status
function updateIssueStatus(issueId, newStatus) {
    fetch(`/caretaker/update-issue/${issueId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ status: newStatus })
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            showToast(data.message, 'success');
        } else {
            showToast(data.message || 'Failed to update issue status', 'error');
        }
    })
    .catch(err => {
        showToast('Network error updating issue status', 'error');
    });
}

// AJAX Resolve Support Ticket (Admin Portal)
function resolveSupportTicket(ticketId, btnElement) {
    fetch(`/admin/resolve-ticket/${ticketId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        }
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            showToast(data.message, 'success');
            btnElement.disabled = true;
            btnElement.innerText = 'Resolved';
            btnElement.className = 'btn-secondary';
            btnElement.style.cursor = 'not-allowed';
            
            const parentRow = btnElement.closest('tr');
            if (parentRow) {
                const statusPill = parentRow.querySelector('.status-pill');
                if (statusPill) {
                    statusPill.className = 'status-pill resolved';
                    statusPill.innerText = 'resolved';
                }
            }
        } else {
            showToast(data.message || 'Failed to resolve ticket', 'error');
        }
    })
    .catch(err => {
        showToast('Network error resolving ticket', 'error');
    });
}
