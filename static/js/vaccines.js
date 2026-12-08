let vaccineData = { vaccines: [], rules: [], batches: [], refrigerators: [] };

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("addVaccineButton").addEventListener("click", () => openVaccineDialog());
    document.getElementById("addBatchButton").addEventListener("click", () => openBatchDialog());
    document.getElementById("refreshVaccineData").addEventListener("click", () => {
        setVaccineNotice("", "");
        loadVaccineData();
    });
    document.getElementById("batchSearch").addEventListener("input", renderBatchTable);
    document.getElementById("vaccineForm").addEventListener("submit", saveVaccine);
    document.getElementById("batchForm").addEventListener("submit", saveBatch);

    document.addEventListener("click", event => {
        const closeButton = event.target.closest("[data-close-dialog]");
        if (closeButton) document.getElementById(closeButton.dataset.closeDialog).close();

        const actionButton = event.target.closest("[data-action]");
        if (actionButton) handleVaccineAction(actionButton.dataset.action, Number(actionButton.dataset.id));
    });

    loadVaccineData();
});

async function vaccineApi(path, options = {}) {
    const response = await fetch(path, {
        ...options,
        headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers || {}) }
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.success === false) throw new Error(payload.error || `Request failed (${response.status})`);
    return payload;
}

async function loadVaccineData() {
    setVaccineNotice("", "");
    try {
        const [vaccines, rules, batches, refrigerators] = await Promise.all([
            vaccineApi("/api/vaccines"),
            vaccineApi("/api/storage-rules"),
            vaccineApi("/api/vaccine-batches"),
            vaccineApi("/api/refrigerators")
        ]);
        vaccineData = {
            vaccines: vaccines.items || [],
            rules: rules.items || [],
            batches: batches.items || [],
            refrigerators: refrigerators.items || []
        };
        renderVaccineModule();
        populateBatchSelects();
    } catch (error) {
        setVaccineNotice(error.message || "Unable to load vaccine inventory.", "error");
        document.getElementById("vaccineCatalogGrid").innerHTML = '<div class="vaccine-empty-state">Vaccine data could not be loaded.</div>';
        document.getElementById("vaccineBatchRows").innerHTML = '<tr><td colspan="8" class="vaccine-empty-state">Batch data could not be loaded.</td></tr>';
    }
}

function renderVaccineModule() {
    const { vaccines, rules, batches } = vaccineData;
    const catalog = document.getElementById("vaccineCatalogGrid");
    document.getElementById("vaccineProductCount").textContent = vaccines.length;
    document.getElementById("vaccineBatchCount").textContent = batches.length;
    document.getElementById("vaccineDoseCount").textContent = batches.reduce((total, batch) => total + Number(batch.doses_remaining || 0), 0).toLocaleString();

    const now = new Date();
    now.setHours(0, 0, 0, 0);
    const ninetyDays = new Date(now);
    ninetyDays.setDate(ninetyDays.getDate() + 90);
    const expiring = batches.filter(batch => {
        const expiry = new Date(`${batch.expiry_date}T00:00:00`);
        return expiry >= now && expiry <= ninetyDays;
    }).length;
    document.getElementById("vaccineExpiryCount").textContent = expiring;
    document.getElementById("catalogCount").textContent = `${vaccines.length} ${vaccines.length === 1 ? "product" : "products"}`;

    if (!vaccines.length) {
        catalog.innerHTML = '<div class="vaccine-empty-state">No vaccine products yet. Add a vaccine to get started.</div>';
    } else {
        catalog.innerHTML = vaccines.map(vaccine => {
            const rule = rules.find(item => item.vaccine_id === vaccine.id);
            const stock = batches.filter(batch => batch.vaccine_id === vaccine.id).reduce((sum, batch) => sum + Number(batch.doses_remaining || 0), 0);
            const batchCount = batches.filter(batch => batch.vaccine_id === vaccine.id).length;
            return `<article class="vaccine-product-card">
                <div class="vaccine-product-mark"><i class="fa-solid fa-syringe"></i></div>
                <div class="vaccine-product-copy"><span class="vaccine-product-code">${escapeVaccineText(vaccine.code)}</span><h3>${escapeVaccineText(vaccine.name)}</h3><p>${escapeVaccineText(vaccine.manufacturer)}</p></div>
                <div class="vaccine-product-stats"><span><small>Storage</small><strong>${rule ? `${Number(rule.min_temp_c).toFixed(1)}°–${Number(rule.max_temp_c).toFixed(1)}°C` : "Not set"}</strong></span><span><small>Batches · doses</small><strong>${batchCount} · ${stock.toLocaleString()}</strong></span></div>
                <div class="vaccine-card-actions"><button class="btn btn-sm btn-outline" data-action="edit-vaccine" data-id="${vaccine.id}"><i class="fa-solid fa-pen"></i> Edit</button><button class="vaccine-icon-button danger" title="Delete vaccine" aria-label="Delete ${escapeVaccineText(vaccine.name)}" data-action="delete-vaccine" data-id="${vaccine.id}"><i class="fa-solid fa-trash"></i></button></div>
            </article>`;
        }).join("");
    }
    renderBatchTable();
}

function renderBatchTable() {
    const body = document.getElementById("vaccineBatchRows");
    const search = document.getElementById("batchSearch").value.trim().toLowerCase();
    const vaccinesById = new Map(vaccineData.vaccines.map(item => [item.id, item]));
    const rulesById = new Map(vaccineData.rules.map(item => [item.vaccine_id, item]));
    const filtered = vaccineData.batches.filter(batch => {
        const vaccine = vaccinesById.get(batch.vaccine_id) || {};
        return [batch.batch_number, vaccine.name, vaccine.manufacturer, vaccine.code].some(value => String(value || "").toLowerCase().includes(search));
    });
    if (!filtered.length) {
        body.innerHTML = `<tr><td colspan="8" class="vaccine-empty-state">${search ? "No batches match your search." : "No batches in inventory yet."}</td></tr>`;
        return;
    }
    body.innerHTML = filtered.map(batch => {
        const vaccine = vaccinesById.get(batch.vaccine_id) || {};
        const rule = rulesById.get(batch.vaccine_id);
        const expiry = new Date(`${batch.expiry_date}T00:00:00`);
        const today = new Date(); today.setHours(0, 0, 0, 0);
        const daysLeft = Math.ceil((expiry - today) / 86400000);
        const expiryClass = daysLeft < 0 ? "expired" : daysLeft <= 90 ? "expiring" : "";
        const expiryLabel = Number.isNaN(expiry.getTime()) ? "—" : expiry.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
        const storage = rule ? `${Number(rule.min_temp_c).toFixed(1)}°–${Number(rule.max_temp_c).toFixed(1)}°C` : "Not set";
        return `<tr>
            <td><strong class="batch-number">${escapeVaccineText(batch.batch_number)}</strong></td>
            <td>${escapeVaccineText(vaccine.name || batch.vaccine_name || "Vaccine")}</td>
            <td>${escapeVaccineText(vaccine.manufacturer || "—")}</td>
            <td><span class="storage-range"><i class="fa-solid fa-temperature-half"></i> ${storage}</span></td>
            <td><span class="expiry-date ${expiryClass}">${expiryLabel}</span></td>
            <td><strong>${Number(batch.doses_remaining || 0).toLocaleString()}</strong><small class="dose-total"> / ${Number(batch.doses_initial || 0).toLocaleString()} doses</small></td>
            <td>${escapeVaccineText(batch.refrigerator_code || "—")}</td>
            <td><div class="batch-row-actions"><button class="vaccine-icon-button" title="Edit batch" aria-label="Edit batch ${escapeVaccineText(batch.batch_number)}" data-action="edit-batch" data-id="${batch.id}"><i class="fa-solid fa-pen"></i></button><button class="vaccine-icon-button danger" title="Delete batch" aria-label="Delete batch ${escapeVaccineText(batch.batch_number)}" data-action="delete-batch" data-id="${batch.id}"><i class="fa-solid fa-trash"></i></button></div></td>
        </tr>`;
    }).join("");
}

function populateBatchSelects() {
    const vaccineSelect = document.querySelector('#batchForm [name="vaccine_id"]');
    const refrigeratorSelect = document.querySelector('#batchForm [name="refrigerator_id"]');
    vaccineSelect.innerHTML = '<option value="">Select vaccine</option>' + vaccineData.vaccines.map(item => `<option value="${item.id}">${escapeVaccineText(item.name)} · ${escapeVaccineText(item.code)}</option>`).join("");
    refrigeratorSelect.innerHTML = '<option value="">Select storage unit</option>' + vaccineData.refrigerators.map(item => `<option value="${item.id}">${escapeVaccineText(item.unit_code || item.name || `Unit ${item.id}`)}</option>`).join("");
    document.getElementById("addBatchButton").disabled = !vaccineData.vaccines.length || !vaccineData.refrigerators.length;
}

function openVaccineDialog(vaccine = null) {
    const form = document.getElementById("vaccineForm");
    form.reset();
    form.elements.id.value = vaccine?.id || "";
    form.elements.name.value = vaccine?.name || "";
    form.elements.code.value = vaccine?.code || "";
    form.elements.code.readOnly = Boolean(vaccine);
    form.elements.manufacturer.value = vaccine?.manufacturer || "";
    form.elements.description.value = vaccine?.description || "";
    const rule = vaccine ? vaccineData.rules.find(item => item.vaccine_id === vaccine.id) : null;
    form.elements.min_temp_c.value = rule?.min_temp_c ?? 2;
    form.elements.max_temp_c.value = rule?.max_temp_c ?? 8;
    document.getElementById("vaccineDialogTitle").textContent = vaccine ? "Edit vaccine" : "Add vaccine";
    document.getElementById("saveVaccineButton").textContent = vaccine ? "Save changes" : "Save vaccine";
    document.getElementById("vaccineDialog").showModal();
}

function openBatchDialog(batch = null) {
    if (!vaccineData.vaccines.length || !vaccineData.refrigerators.length) {
        setVaccineNotice("Add a vaccine and storage unit before creating a batch.", "error");
        return;
    }
    const form = document.getElementById("batchForm");
    form.reset();
    form.elements.id.value = batch?.id || "";
    form.elements.batch_number.value = batch?.batch_number || "";
    form.elements.batch_number.readOnly = Boolean(batch);
    form.elements.vaccine_id.value = batch?.vaccine_id || "";
    form.elements.vaccine_id.disabled = Boolean(batch);
    form.elements.refrigerator_id.value = batch?.refrigerator_id || "";
    form.elements.expiry_date.value = batch?.expiry_date || "";
    form.elements.quantity.value = batch ? batch.doses_remaining : "";
    form.elements.quantity.min = batch ? "0" : "1";
    document.getElementById("batchDialogTitle").textContent = batch ? "Edit batch inventory" : "Add vaccine batch";
    document.getElementById("saveBatchButton").textContent = batch ? "Save changes" : "Save batch";
    document.getElementById("batchDialog").showModal();
}

async function saveVaccine(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const id = form.elements.id.value;
    const minTemp = Number(form.elements.min_temp_c.value);
    const maxTemp = Number(form.elements.max_temp_c.value);
    if (minTemp >= maxTemp) {
        setVaccineNotice("Minimum storage temperature must be lower than the maximum.", "error");
        return;
    }
    const vaccinePayload = {
        code: form.elements.code.value.trim(),
        name: form.elements.name.value.trim(),
        manufacturer: form.elements.manufacturer.value.trim(),
        description: form.elements.description.value.trim()
    };
    const rulePayload = { vaccine_id: Number(id), min_temp_c: minTemp, max_temp_c: maxTemp };
    const button = document.getElementById("saveVaccineButton");
    button.disabled = true;
    try {
        if (id) {
            await vaccineApi(`/api/vaccines/${id}`, { method: "PUT", body: JSON.stringify(vaccinePayload) });
            const rule = vaccineData.rules.find(item => item.vaccine_id === Number(id));
            if (rule) await vaccineApi(`/api/storage-rules/${rule.id}`, { method: "PUT", body: JSON.stringify(rulePayload) });
            else await vaccineApi("/api/storage-rules", { method: "POST", body: JSON.stringify(rulePayload) });
        } else {
            const created = await vaccineApi("/api/vaccines", { method: "POST", body: JSON.stringify(vaccinePayload) });
            rulePayload.vaccine_id = created.item.id;
            await vaccineApi("/api/storage-rules", { method: "POST", body: JSON.stringify(rulePayload) });
        }
        document.getElementById("vaccineDialog").close();
        await loadVaccineData();
        setVaccineNotice(id ? "Vaccine details updated." : "Vaccine added to the catalog.", "success");
    } catch (error) {
        setVaccineNotice(error.message || "Could not save vaccine details.", "error");
    } finally {
        button.disabled = false;
    }
}

async function saveBatch(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const id = form.elements.id.value;
    const quantity = Number(form.elements.quantity.value);
    const button = document.getElementById("saveBatchButton");
    button.disabled = true;
    try {
        if (id) {
            const batch = vaccineData.batches.find(item => item.id === Number(id));
            if (quantity > Number(batch.doses_initial)) throw new Error(`Quantity cannot exceed the original ${batch.doses_initial} doses.`);
            await vaccineApi(`/api/vaccine-batches/${id}`, {
                method: "PUT",
                body: JSON.stringify({
                    doses_remaining: quantity,
                    expiry_date: form.elements.expiry_date.value,
                    refrigerator_id: Number(form.elements.refrigerator_id.value)
                })
            });
        } else {
            await vaccineApi("/api/vaccine-batches", {
                method: "POST",
                body: JSON.stringify({
                    batch_number: form.elements.batch_number.value.trim(),
                    vaccine_id: Number(form.elements.vaccine_id.value),
                    refrigerator_id: Number(form.elements.refrigerator_id.value),
                    expiry_date: form.elements.expiry_date.value,
                    doses_initial: quantity,
                    doses_remaining: quantity
                })
            });
        }
        document.getElementById("batchDialog").close();
        await loadVaccineData();
        setVaccineNotice(id ? "Batch inventory updated." : "Vaccine batch added to inventory.", "success");
    } catch (error) {
        setVaccineNotice(error.message || "Could not save batch details.", "error");
    } finally {
        button.disabled = false;
    }
}

async function handleVaccineAction(action, id) {
    if (action === "edit-vaccine") {
        const vaccine = vaccineData.vaccines.find(item => item.id === id);
        if (vaccine) openVaccineDialog(vaccine);
        return;
    }
    if (action === "edit-batch") {
        const batch = vaccineData.batches.find(item => item.id === id);
        if (batch) openBatchDialog(batch);
        return;
    }
    if (action === "delete-vaccine") {
        const vaccine = vaccineData.vaccines.find(item => item.id === id);
        if (!vaccine || !window.confirm(`Delete ${vaccine.name}? Its storage rule and associated batches will also be removed.`)) return;
        try {
            await vaccineApi(`/api/vaccines/${id}`, { method: "DELETE" });
            await loadVaccineData();
            setVaccineNotice("Vaccine and associated inventory deleted.", "success");
        } catch (error) { setVaccineNotice(error.message || "Could not delete vaccine.", "error"); }
        return;
    }
    if (action === "delete-batch") {
        const batch = vaccineData.batches.find(item => item.id === id);
        if (!batch || !window.confirm(`Delete batch ${batch.batch_number}?`)) return;
        try {
            await vaccineApi(`/api/vaccine-batches/${id}`, { method: "DELETE" });
            await loadVaccineData();
            setVaccineNotice("Batch removed from inventory.", "success");
        } catch (error) { setVaccineNotice(error.message || "Could not delete batch.", "error"); }
    }
}

function setVaccineNotice(message, type) {
    const notice = document.getElementById("vaccineNotice");
    notice.textContent = message;
    notice.className = `vaccine-notice ${type ? `vaccine-notice-${type}` : ""}`;
    notice.hidden = !message;
}

function escapeVaccineText(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[character]);
}
