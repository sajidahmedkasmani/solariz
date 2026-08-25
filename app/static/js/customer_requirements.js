/* Module 4 front end.
   Uses Module 5's existing calculator API for live sizing. */

const form = document.getElementById('customer-requirement-form');
const results = document.getElementById('customer-results');
const placeholder = document.getElementById('customer-placeholder');
const errorBox = document.getElementById('customer-error');
const calcBtn = document.getElementById('customer-calc-btn');
const loadReadout = document.getElementById('customer-load-readout');
let lastResult = null;
let estimateTimer;

const num = n => Number(n || 0).toLocaleString('en-PK');
const pkr = n => 'PKR ' + Math.round(Number(n || 0)).toLocaleString('en-PK');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function collect() {
  const appliances = {};
  document.querySelectorAll('[data-appliance]').forEach(input => {
    const qty = parseInt(input.value, 10);
    if (qty > 0) appliances[input.dataset.appliance] = qty;
  });

  const system = form.querySelector('input[name="system_type"]:checked');

  return {
    city: form.city.value,
    property_type: form.property_type.value,
    system_type: system ? system.value : 'hybrid',
    monthly_units: form.monthly_units.value,
    monthly_bill: form.monthly_bill.value,
    roof_area_sqft: form.roof_area_sqft.value,
    backup_hours: form.backup_hours.value,
    budget: budgetAmount(form.budget_range.value),
    panel_code: form.panel_code.value,
    appliances
  };
}

function budgetAmount(label) {
  return {
    'Under 500,000': 500000,
    '500,000 - 1,000,000': 1000000,
    '1,000,000 - 2,000,000': 2000000,
    'Above 2,000,000': 2000000
  }[label] || 0;
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove('is-hidden');
}

function clearError() {
  errorBox.classList.add('is-hidden');
  errorBox.textContent = '';
}

async function runEstimate() {
  const payload = collect();
  const res = await fetch('/api/v1/calculator/estimate', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  });
  const json = await res.json();
  if (!json.ok) throw new Error(json.error);
  lastResult = json.data;
  renderLive(json.data);
}

async function updateLoad() {
  const appliances = collect().appliances;
  if (!Object.keys(appliances).length) {
    loadReadout.style.display = 'none';
    return;
  }

  const res = await fetch('/api/v1/calculator/appliance-load', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({appliances})
  });
  const json = await res.json();
  if (!json.ok) return;
  const d = json.data;
  loadReadout.style.display = 'block';
  loadReadout.innerHTML = `Connected load <strong class="mono">${num(d.connected_load_w)} W</strong> · surge <strong class="mono">${num(d.surge_load_w)} W</strong> · about <strong class="mono">${num(d.monthly_units)} units/month</strong>`;
}

function renderLive(d) {
  placeholder.style.display = 'none';
  results.classList.remove('is-hidden');
  const f = d.financials;
  const battery = d.battery.installed_kwh || 0;
  results.innerHTML = `
    <div class="card">
      <div class="card-head"><div>
        <div class="eyebrow">Live recommendation · ${esc(d.basis)}</div>
        <h2>You need a ${d.capacity.recommended_kw} kW ${esc(d.system_type.label)} system</h2>
        <p>Based on ${num(d.consumption.monthly_units)} units a month at ${esc(d.location.city)}.</p>
      </div></div>
      <div class="grid grid-4" style="gap:12px;">
        <div class="readout is-solar"><div class="readout-label">System size</div><div class="readout-value">${d.capacity.recommended_kw}<small> kW</small></div><div class="readout-note">${d.capacity.adjusted_kw} kW after losses</div></div>
        <div class="readout"><div class="readout-label">Panels</div><div class="readout-value">${d.array.panel_count}</div><div class="readout-note">${d.array.panel.watts} W ${esc(d.array.panel.brand)}</div></div>
        <div class="readout"><div class="readout-label">Battery</div><div class="readout-value">${num(battery)}<small> kWh</small></div><div class="readout-note">${d.battery.units || 0} battery units</div></div>
        <div class="readout"><div class="readout-label">Connected load</div><div class="readout-value">${num(d.consumption.connected_load_w)}<small> W</small></div><div class="readout-note">From appliance list</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><div><h2>How we got there</h2><p>Same rule-based calculation engine used by Module 5.</p></div></div>
      <div class="workings">
        ${d.workings.map((w, i) => `<div class="working"><div class="working-no">${String(i + 1).padStart(2, '0')}</div><div><div class="working-step">${esc(w.step)}</div><div class="working-formula">${esc(w.formula)}</div><div class="working-sub">${esc(w.substitution)}</div></div><div class="working-result">${esc(w.result)}</div></div>`).join('')}
      </div>
    </div>


    <div class="note note-info">Estimated cost: <strong>${pkr(f.estimated_cost)}</strong> · Monthly saving: <strong>${pkr(f.monthly_saving)}</strong> · Site survey and quotation confirm the final design.</div>

  `;

}

function scheduleEstimate() {
  clearTimeout(estimateTimer);
  estimateTimer = setTimeout(async () => {
    clearError();
    try {
      await updateLoad();
      const units = Number(form.monthly_units.value || 0);
      const bill = Number(form.monthly_bill.value || 0);
      const appliances = Object.keys(collect().appliances).length;
      if (units <= 0 && bill <= 0 && !appliances) return;
      await runEstimate();
    } catch (err) {
      showError(err.message || 'Could not calculate the estimate.');
    }
  }, 350);
}

document.querySelectorAll('#customer-requirement-form input, #customer-requirement-form select').forEach(el => {
  el.addEventListener('input', scheduleEstimate);
  el.addEventListener('change', scheduleEstimate);
});

document.getElementById('customer-appliance-grid').addEventListener('input', scheduleEstimate);

form.addEventListener('submit', () => {
  clearError();
  calcBtn.disabled = true;
  calcBtn.textContent = 'Calculating…';
});
