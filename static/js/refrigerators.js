let refrigState = {
    refrigerators: [],
    facilities: [],
    vaccines: [],
    rules: [],
    batches: [],
    devices: [],
    assignMode: "new",
    pendingDeleteId: null,
    activeDetailId: null
};

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("addRefrigeratorButton").addEventListener("click", () => openRefrigeratorDialog());
    document.getElementById("refreshRefrigeratorData").addEventListener("click", () => {
        setRefrigeratorNotice("", "");
        loadRefrigeratorData();
    });
    document.getElementById("refrigeratorSearch").addEventListener("input", renderRefrigeratorGrid);
    document.getElementById("refrigeratorStatusFilter").addEventListener("change", renderRefrigeratorGrid);
    document.getElementById("refrigeratorForm").addEventListener("submit", saveRefrigerator);
    document.getElementById("assignVaccineForm").addEventListener("submit", saveVaccineAssignment);
    document.getElementById("confirmDeleteRefrigeratorBtn").addEventListener("click", confirmDeleteRefrigerator);

    document.querySelectorAll("[data-assign-mode]").forEach(btn => {
        btn.addEventListener("click", () => switchAssignMode(btn.dataset.assignMode));
    });

    document.querySelector('#assignVaccineForm [name="vaccine_id"]').addEventListener("change", checkAssignTempCompatibility);
    document.querySelector('#assignVaccineForm [name="existing_batch_id"]').addEventListener("change", checkAssignTempCompatibility);

    document.getElementById("detailsAssignVaccineBtn").addEventListener("click", () => {
        const refrig = refrigState.refrigerators.find(r => r.id === refrigState.activeDetailId);
        if (!refrig) return;
        document.getElementById("refrigeratorDetailsDialog").close();
        openAssignVaccineDialog(refrig);
    });

    document.getElementById("detailsEditBtn").addEventListener("click", () => {
        const refrig = refrigState.refrigerators.find(r => r.id === refrigState.activeDetailId);
        if (!refrig) return;
        document.getElementById("refrigeratorDetailsDialog").close();
        openRefrigeratorDialog(refrig);
    });

    document.addEventListener("click", event => {
        const closeButton = event.target.closest("[data-close-dialog]");
        if (closeButton) document.getElementById(closeButton.dataset.closeDialog).close();

        const actionButton = event.target.closest("[data-refrig-action]");
        if (actionButton) {
            handleRefrigeratorAction(actionButton.dataset.refrigAction, Number(actionButton.dataset.id));
        }
    });

    loadRefrigeratorData();
});

async function refrigApi(path, options = {}) {
    const response = await fetch(path, {
        ...options,
        headers: {
            ...(options.body ? { "Content-Type": "application/json" } : {}),
            ...(options.headers || {})
        }
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.success === false) {
        throw new Error(payload.error || `Request failed (${response.status})`);
    }
    return payload;
}

async function loadRefrigeratorData() {
    setRefrigeratorNotice("", "");
    try {
        const [refrigerators, facilities, vaccines, rules, batches, devices] = await Promise.all([
            refrigApi("/api/refrigerators"),
            refrigApi("/api/facilities"),
            refrigApi("/api/vaccines"),
            refrigApi("/api/storage-rules"),
            refrigApi("/api/vaccine-batches"),
            refrigApi("/api/devices")
        ]);
        refrigState.refrigerators = refrigerators.items || [];
        refrigState.facilities = facilities.items || [];
        refrigState.vaccines = vaccines.items || [];
        refrigState.rules = rules.items || [];
        refrigState.batches = batches.items || [];
        refrigState.devices = devices.items || [];

        populateFacilitySelect();
        renderRefrigeratorSummary();
        renderRefrigeratorGrid();
    } catch (error) {
        setRefrigeratorNotice(error.message || "Unable to load refrigerator data.", "error");
        document.getElementById("refrigeratorGrid").innerHTML =
            '<div class="vaccine-empty-state">Refrigerator data could not be loaded.</div>';
    }
}

function populateFacilitySelect() {
    const select = document.querySelector('#refrigeratorForm [name="facility_id"]');
    select.innerHTML = '<option value="">Select facility</option>' +
        refrigState.facilities.map(f =>
            `<option value="${f.id}">${escapeText(f.name)} (${escapeText(f.code)})</option>`
        ).join("");
}

function renderRefrigeratorSummary() {
    const { refrigerators, batches } = refrigState;
    const activeCount = refrigerators.filter(r => r.status === "Active").length;
    const totalCapacity = refrigerators.reduce((sum, r) => sum + Number(r.capacity_liters || 0), 0);

    document.getElementById("refrigTotalCount").textContent = refrigerators.length;
    document.getElementById("refrigActiveCount").textContent = activeCount;
    document.getElementById("refrigBatchCount").textContent = batches.length;
    document.getElementById("refrigCapacityTotal").textContent = totalCapacity.toLocaleString(undefined, { maximumFractionDigits: 1 });
}

function renderRefrigeratorGrid() {
    const grid = document.getElementById("refrigeratorGrid");
    const search = document.getElementById("refrigeratorSearch").value.trim().toLowerCase();
    const statusFilter = document.getElementById("refrigeratorStatusFilter").value;

    const filtered = refrigState.refrigerators.filter(r => {
        if (statusFilter && r.status !== statusFilter) return false;
        if (!search) return true;
        return [r.unit_code, r.name, r.model_type, r.facility_name]
            .some(v => String(v || "").toLowerCase().includes(search));
    });

    if (!filtered.length) {
        grid.innerHTML = `<div class="vaccine-empty-state">${
            search || statusFilter ? "No refrigerators match your filter." : "No refrigerators configured yet. Add a refrigerator to get started."
        }</div>`;
        return;
    }

    grid.innerHTML = filtered.map(r => {
        const unitBatches = refrigState.batches.filter(b => b.refrigerator_id === r.id);
        const totalDoses = unitBatches.reduce((sum, b) => sum + Number(b.doses_remaining || 0), 0);
        const deviceCount = refrigState.devices.filter(d => d.refrigerator_id === r.id).length;
        const statusSlug = String(r.status || "Active").toLowerCase().replace(/\s+/g, "-");

        return `<article class="vaccine-product-card refrig-card">
            <div class="vaccine-product-mark refrig-mark"><i class="fa-solid fa-temperature-low"></i></div>
            <div class="vaccine-product-copy">
                <div class="refrig-card-top">
                    <span class="vaccine-product-code">${escapeText(r.unit_code)}</span>
                    <span class="refrig-status-badge status-${statusSlug}">${escapeText(r.status)}</span>
                </div>
                <h3>${escapeText(r.name)}</h3>
                <p>${escapeText(r.model_type)} · ${escapeText(r.facility_name || "Unassigned")}</p>
            </div>
            <div class="vaccine-product-stats refrig-stats">
                <span><small>Target range</small><strong>${Number(r.target_min_temp).toFixed(1)}°–${Number(r.target_max_temp).toFixed(1)}°C</strong></span>
                <span><small>Capacity</small><strong>${r.capacity_liters != null ? `${Number(r.capacity_liters).toFixed(0)} L` : "—"}</strong></span>
                <span><small>Vaccines · doses</small><strong>${unitBatches.length} · ${totalDoses.toLocaleString()}</strong></span>
                <span><small>IoT devices</small><strong>${deviceCount}</strong></span>
            </div>
            <div class="vaccine-card-actions refrig-card-actions">
                <button class="btn btn-sm btn-outline" data-refrig-action="details" data-id="${r.id}"><i class="fa-solid fa-eye"></i> Details</button>
                <button class="btn btn-sm btn-outline" data-refrig-action="assign" data-id="${r.id}"><i class="fa-solid fa-syringe"></i> Assign</button>
                <button class="vaccine-icon-button" title="Edit refrigerator" aria-label="Edit ${escapeText(r.name)}" data-refrig-action="edit" data-id="${r.id}"><i class="fa-solid fa-pen"></i></button>
                <button class="vaccine-icon-button danger" title="Delete refrigerator" aria-label="Delete ${escapeText(r.name)}" data-refrig-action="delete" data-id="${r.id}"><i class="fa-solid fa-trash"></i></button>
            </div>
        </article>`;
    }).join("");
}

function handleRefrigeratorAction(action, id) {
    const refrig = refrigState.refrigerators.find(r => r.id === id);
    if (!refrig) return;
    if (action === "details") openRefrigeratorDetails(refrig);
    else if (action === "assign") openAssignVaccineDialog(refrig);
    else if (action === "edit") openRefrigeratorDialog(refrig);
    else if (action === "delete") openDeleteRefrigeratorDialog(refrig);
}

function openRefrigeratorDialog(refrig = null) {
    const form = document.getElementById("refrigeratorForm");
    form.reset();
    form.elements.id.value = refrig?.id || "";
    form.elements.unit_code.value = refrig?.unit_code || "";
    form.elements.name.value = refrig?.name || "";
    form.elements.model_type.value = refrig?.model_type || "Ice-Lined Refrigerator";
    form.elements.facility_id.value = refrig?.facility_id || (refrigState.facilities[0]?.id || "");
    form.elements.target_min_temp.value = refrig?.target_min_temp ?? 2.0;
    form.elements.target_max_temp.value = refrig?.target_max_temp ?? 8.0;
    form.elements.capacity_liters.value = refrig?.capacity_liters ?? 60;
    form.elements.status.value = refrig?.status || "Active";

    document.getElementById("refrigeratorDialogTitle").textContent = refrig ? "Edit refrigerator" : "Add refrigerator";
    document.getElementById("saveRefrigeratorButton").textContent = refrig ? "Save changes" : "Save refrigerator";
    document.getElementById("refrigeratorDialog").showModal();
}

async function saveRefrigerator(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const id = form.elements.id.value;
    const minTemp = Number(form.elements.target_min_temp.value);
    const maxTemp = Number(form.elements.target_max_temp.value);
    if (minTemp >= maxTemp) {
        setRefrigeratorNotice("Target minimum temperature must be lower than target maximum temperature.", "error");
        return;
    }

    const payload = {
        unit_code: form.elements.unit_code.value.trim(),
        name: form.elements.name.value.trim(),
        model_type: form.elements.model_type.value,
        facility_id: Number(form.elements.facility_id.value),
        target_min_temp: minTemp,
        target_max_temp: maxTemp,
        capacity_liters: Number(form.elements.capacity_liters.value),
        status: form.elements.status.value
    };

    const button = document.getElementById("saveRefrigeratorButton");
    button.disabled = true;
    try {
        if (id) {
            await refrigApi(`/api/refrigerators/${id}`, { method: "PUT", body: JSON.stringify(payload) });
        } else {
            await refrigApi("/api/refrigerators", { method: "POST", body: JSON.stringify(payload) });
        }
        document.getElementById("refrigeratorDialog").close();
        await loadRefrigeratorData();
        setRefrigeratorNotice(id ? "Refrigerator updated." : "Refrigerator added.", "success");
    } catch (error) {
        setRefrigeratorNotice(error.message || "Could not save refrigerator.", "error");
    } finally {
        button.disabled = false;
    }
}

function openDeleteRefrigeratorDialog(refrig) {
    refrigState.pendingDeleteId = refrig.id;
    const batchCount = refrigState.batches.filter(b => b.refrigerator_id === refrig.id).length;
    const extra = batchCount > 0
        ? ` This unit currently holds ${batchCount} assigned vaccine ${batchCount === 1 ? "batch" : "batches"} which will also be removed.`
        : "";
    document.getElementById("deleteRefrigeratorMessage").textContent =
        `Are you sure you want to delete ${refrig.name} (${refrig.unit_code})?${extra}`;
    document.getElementById("deleteRefrigeratorDialog").showModal();
}

async function confirmDeleteRefrigerator() {
    const id = refrigState.pendingDeleteId;
    if (!id) return;
    const btn = document.getElementById("confirmDeleteRefrigeratorBtn");
    btn.disabled = true;
    try {
        await refrigApi(`/api/refrigerators/${id}`, { method: "DELETE" });
        document.getElementById("deleteRefrigeratorDialog").close();
        refrigState.pendingDeleteId = null;
        await loadRefrigeratorData();
        setRefrigeratorNotice("Refrigerator deleted.", "success");
    } catch (error) {
        setRefrigeratorNotice(error.message || "Could not delete refrigerator.", "error");
    } finally {
        btn.disabled = false;
    }
}

function openAssignVaccineDialog(refrig) {
    const form = document.getElementById("assignVaccineForm");
    form.reset();
    form.elements.refrigerator_id.value = refrig.id;

    document.getElementById("assignTargetBanner").innerHTML =
        `<strong>${escapeText(refrig.unit_code)}</strong> · ${escapeText(refrig.name)} <span>(${Number(refrig.target_min_temp).toFixed(1)}°–${Number(refrig.target_max_temp).toFixed(1)}°C)</span>`;

    const vaccineSelect = form.elements.vaccine_id;
    vaccineSelect.innerHTML = '<option value="">Select vaccine product</option>' +
        refrigState.vaccines.map(v => {
            const rule = refrigState.rules.find(r => r.vaccine_id === v.id);
            const range = rule ? ` · ${Number(rule.min_temp_c).toFixed(1)}°–${Number(rule.max_temp_c).toFixed(1)}°C` : "";
            return `<option value="${v.id}">${escapeText(v.name)} (${escapeText(v.code)})${range}</option>`;
        }).join("");

    const otherBatches = refrigState.batches.filter(b => b.refrigerator_id !== refrig.id);
    const batchSelect = form.elements.existing_batch_id;
    if (otherBatches.length) {
        batchSelect.innerHTML = '<option value="">Select batch to transfer</option>' +
            otherBatches.map(b =>
                `<option value="${b.id}">${escapeText(b.batch_number)} · ${escapeText(b.vaccine_name || "Vaccine")} (currently in ${escapeText(b.refrigerator_code || "Unit #" + b.refrigerator_id)}, ${b.doses_remaining} doses)</option>`
            ).join("");
    } else {
        batchSelect.innerHTML = '<option value="">No batches in other units available</option>';
    }

    switchAssignMode("new");
    document.getElementById("assignTempWarning").hidden = true;
    document.getElementById("assignVaccineDialog").showModal();
}

function switchAssignMode(mode) {
    refrigState.assignMode = mode;
    document.querySelectorAll("[data-assign-mode]").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.assignMode === mode);
    });
    const newFields = document.getElementById("assignNewBatchFields");
    const transferFields = document.getElementById("assignTransferBatchFields");
    const form = document.getElementById("assignVaccineForm");

    if (mode === "new") {
        newFields.hidden = false;
        transferFields.hidden = true;
        form.elements.vaccine_id.required = true;
        form.elements.batch_number.required = true;
        form.elements.doses_initial.required = true;
        form.elements.expiry_date.required = true;
        form.elements.existing_batch_id.required = false;
    } else {
        newFields.hidden = true;
        transferFields.hidden = false;
        form.elements.vaccine_id.required = false;
        form.elements.batch_number.required = false;
        form.elements.doses_initial.required = false;
        form.elements.expiry_date.required = false;
        form.elements.existing_batch_id.required = true;
    }
    checkAssignTempCompatibility();
}

function checkAssignTempCompatibility() {
    const form = document.getElementById("assignVaccineForm");
    const warningEl = document.getElementById("assignTempWarning");
    const refrigId = Number(form.elements.refrigerator_id.value);
    const refrig = refrigState.refrigerators.find(r => r.id === refrigId);
    if (!refrig) {
        warningEl.hidden = true;
        return;
    }

    let vaccineId = null;
    if (refrigState.assignMode === "new") {
        vaccineId = Number(form.elements.vaccine_id.value);
    } else {
        const batchId = Number(form.elements.existing_batch_id.value);
        const batch = refrigState.batches.find(b => b.id === batchId);
        vaccineId = batch?.vaccine_id || null;
    }

    const rule = vaccineId ? refrigState.rules.find(r => r.vaccine_id === vaccineId) : null;
    if (!rule) {
        warningEl.hidden = true;
        return;
    }

    if (refrig.target_min_temp < rule.min_temp_c || refrig.target_max_temp > rule.max_temp_c) {
        warningEl.innerHTML = `<i class="fa-solid fa-triangle-exclamation"></i> Temperature mismatch: this vaccine requires <strong>${Number(rule.min_temp_c).toFixed(1)}°–${Number(rule.max_temp_c).toFixed(1)}°C</strong>, while ${escapeText(refrig.unit_code)} targets <strong>${Number(refrig.target_min_temp).toFixed(1)}°–${Number(refrig.target_max_temp).toFixed(1)}°C</strong>.`;
        warningEl.hidden = false;
    } else {
        warningEl.hidden = true;
    }
}

async function saveVaccineAssignment(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const refrigId = Number(form.elements.refrigerator_id.value);
    const btn = document.getElementById("saveAssignButton");
    btn.disabled = true;

    try {
        if (refrigState.assignMode === "new") {
            const doses = Number(form.elements.doses_initial.value);
            await refrigApi("/api/vaccine-batches", {
                method: "POST",
                body: JSON.stringify({
                    batch_number: form.elements.batch_number.value.trim(),
                    vaccine_id: Number(form.elements.vaccine_id.value),
                    refrigerator_id: refrigId,
                    doses_initial: doses,
                    doses_remaining: doses,
                    expiry_date: form.elements.expiry_date.value,
                    status: form.elements.batch_status.value
                })
            });
        } else {
            const batchId = Number(form.elements.existing_batch_id.value);
            if (!batchId) throw new Error("Please select a batch to transfer.");
            await refrigApi(`/api/vaccine-batches/${batchId}`, {
                method: "PUT",
                body: JSON.stringify({ refrigerator_id: refrigId })
            });
        }
        document.getElementById("assignVaccineDialog").close();
        await loadRefrigeratorData();
        setRefrigeratorNotice("Vaccine assigned to refrigerator.", "success");
    } catch (error) {
        setRefrigeratorNotice(error.message || "Could not assign vaccine.", "error");
    } finally {
        btn.disabled = false;
    }
}

async function openRefrigeratorDetails(refrig) {
    refrigState.activeDetailId = refrig.id;
    document.getElementById("detailsUnitCode").textContent = refrig.unit_code;
    document.getElementById("detailsDialogTitle").textContent = refrig.name;
    const body = document.getElementById("refrigeratorDetailsBody");
    body.innerHTML = '<div class="vaccine-empty-state">Loading unit details…</div>';
    document.getElementById("refrigeratorDetailsDialog").showModal();

    try {
        const data = await refrigApi(`/api/refrigerators/${refrig.id}/details`);
        const unit = data.refrigerator;
        const tel = data.latest_telemetry;
        const devices = data.devices || [];
        const batches = data.vaccine_batches || [];
        const alerts = data.active_alerts || [];
        const statusSlug = String(unit.status || "Active").toLowerCase().replace(/\s+/g, "-");

        const telemetryHtml = tel
            ? `<div class="refrig-detail-metrics">
                <div><small>Latest Temp</small><strong>${Number(tel.temperature).toFixed(1)}°C</strong></div>
                <div><small>Humidity</small><strong>${Number(tel.humidity).toFixed(0)}%</strong></div>
                <div><small>Door</small><strong>${escapeText(tel.door_status)}</strong></div>
                <div><small>Recorded</small><strong>${escapeText(tel.recorded_at || "—")}</strong></div>
               </div>`
            : `<p class="refrig-muted-note">No telemetry readings recorded for this unit yet.</p>`;

        const batchesHtml = batches.length
            ? `<div class="table-responsive">
                <table class="data-table refrig-detail-table">
                    <thead><tr><th>Batch</th><th>Vaccine</th><th>Doses</th><th>Expiry</th><th>Status</th></tr></thead>
                    <tbody>
                        ${batches.map(b => `<tr>
                            <td><strong class="batch-number">${escapeText(b.batch_number)}</strong></td>
                            <td>${escapeText(b.vaccine_name || "—")}</td>
                            <td>${Number(b.doses_remaining).toLocaleString()} / ${Number(b.doses_initial).toLocaleString()}</td>
                            <td>${escapeText(b.expiry_date || "—")}</td>
                            <td>${escapeText(b.status)}</td>
                        </tr>`).join("")}
                    </tbody>
                </table>
               </div>`
            : `<p class="refrig-muted-note">No vaccine batches assigned to this unit yet.</p>`;

        body.innerHTML = `
            <div class="refrig-detail-overview">
                <div><small>Model</small><strong>${escapeText(unit.model_type)}</strong></div>
                <div><small>Facility</small><strong>${escapeText(unit.facility_name || "—")}</strong></div>
                <div><small>Target Range</small><strong>${Number(unit.target_min_temp).toFixed(1)}°–${Number(unit.target_max_temp).toFixed(1)}°C</strong></div>
                <div><small>Capacity</small><strong>${unit.capacity_liters != null ? `${Number(unit.capacity_liters).toFixed(1)} L` : "—"}</strong></div>
                <div><small>Status</small><span class="refrig-status-badge status-${statusSlug}">${escapeText(unit.status)}</span></div>
                <div><small>Active Alerts / Open Excursions</small><strong>${alerts.length} alerts · ${data.open_excursions_count} excursions</strong></div>
            </div>
            <div class="refrig-detail-section">
                <h3><i class="fa-solid fa-microchip"></i> Telemetry &amp; Connected Devices (${devices.length})</h3>
                ${devices.length ? `<p class="refrig-device-list">${devices.map(d => `<span><code>${escapeText(d.device_uid)}</code> · ${escapeText(d.name)}</span>`).join("")}</p>` : ""}
                ${telemetryHtml}
            </div>
            <div class="refrig-detail-section">
                <h3><i class="fa-solid fa-syringe"></i> Assigned Vaccine Batches (${batches.length})</h3>
                ${batchesHtml}
            </div>
        `;
    } catch (error) {
        body.innerHTML = `<div class="vaccine-empty-state">${escapeText(error.message || "Unable to load refrigerator details.")}</div>`;
    }
}

function setRefrigeratorNotice(message, type) {
    const notice = document.getElementById("refrigeratorNotice");
    notice.hidden = !message;
    notice.textContent = message;
    notice.className = `vaccine-notice${type ? ` vaccine-notice-${type}` : ""}`;
}

function escapeText(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[ch]));
}
