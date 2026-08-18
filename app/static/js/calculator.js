/* Module 5 — calculator front end.
   Talks to /api/v1/calculator/*. All arithmetic stays on the server; this file
   only collects the form and draws the result. */

const form = document.getElementById('calc-form');
const results = document.getElementById('results');
const placeholder = document.getElementById('placeholder');
const errorBox = document.getElementById('error-box');
const calcBtn = document.getElementById('calc-btn');
const saveBtn = document.getElementById('save-btn');
const loadReadout = document.getElementById('load-readout');

let lastPayload = null;

const pkr = n => 'PKR ' + Math.round(n).toLocaleString('en-PK');
const num = n => Number(n).toLocaleString('en-PK');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/* ---------------------------------------------------------------- payload */
function collect() {
  const appliances = {};
  document.querySelectorAll('[data-appliance]').forEach(input => {
    const qty = parseInt(input.value, 10);
    if (qty > 0) appliances[input.dataset.appliance] = qty;
  });
  return {
    city: form.city.value,
    property_type: form.property_type.value,
    system_type: form.querySelector('input[name="system_type"]:checked').value,
    monthly_units: form.monthly_units.value,
    monthly_bill: form.monthly_bill.value,
    roof_area_sqft: form.roof_area_sqft.value,
    backup_hours: form.backup_hours.value,
    budget: form.budget.value,
    panel_code: form.panel_code.value,
    appliances
  };
}

/* -------------------------------------------------- live appliance readout */
let loadTimer;
document.getElementById('appliance-grid').addEventListener('input', () => {
  clearTimeout(loadTimer);
  loadTimer = setTimeout(async () => {
    const appliances = collect().appliances;
    if (!Object.keys(appliances).length) { loadReadout.style.display = 'none'; return; }
    const res = await fetch('/api/v1/calculator/appliance-load', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ appliances })
    });
    const json = await res.json();
    if (!json.ok) return;
    const d = json.data;
    loadReadout.style.display = 'flex';
    loadReadout.innerHTML =
      `<span>Connected load <strong class="mono">${num(d.connected_load_w)} W</strong> ·
       surge <strong class="mono">${num(d.surge_load_w)} W</strong> ·
       about <strong class="mono">${d.monthly_units} units</strong> a month</span>`;
  }, 320);
});

/* ------------------------------------------------------------------ submit */
form.addEventListener('submit', async e => {
  e.preventDefault();
  lastPayload = collect();
  calcBtn.disabled = true;
  calcBtn.innerHTML = '<span class="spinner"></span> Calculating';
  errorBox.classList.add('is-hidden');

  try {
    const res = await fetch('/api/v1/calculator/estimate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(lastPayload)
    });
    const json = await res.json();
    if (!json.ok) {
      errorBox.textContent = json.error;
      errorBox.classList.remove('is-hidden');
      results.classList.add('is-hidden');
      saveBtn.disabled = true;
      return;
    }
    render(json.data);
    saveBtn.disabled = false;
  } catch (err) {
    errorBox.textContent = 'Could not reach the calculator. Check that the server is running.';
    errorBox.classList.remove('is-hidden');
  } finally {
    calcBtn.disabled = false;
    calcBtn.textContent = 'Calculate my system';
  }
});

/* -------------------------------------------------------------------- save */
saveBtn.addEventListener('click', async () => {
  if (!lastPayload) return;
  saveBtn.disabled = true;
  saveBtn.textContent = 'Saving…';
  const res = await fetch('/api/v1/calculator/estimates', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(lastPayload)
  });
  const json = await res.json();
  if (json.ok) {
    saveBtn.outerHTML =
      `<a class="btn btn-ghost btn-block btn-sm" href="/calculator/estimates/${json.data.reference}">
         Saved as ${json.data.reference} — open it</a>`;
  } else {
    saveBtn.textContent = json.error;
  }
});

/* ------------------------------------------------------- SVG: sun-path arc */
function sunArc(psh, gen, kw) {
  const W = 620, H = 210, cx = W / 2, cy = 172, r = 132;
  const pt = t => {
    const a = Math.PI * (1 - t);
    return [cx + r * Math.cos(a), cy - r * Math.sin(a)];
  };
  // Peak-sun window centred on solar noon.
  const half = Math.min(0.42, (psh / 12) / 2);
  const [sx, sy] = pt(0.5 - half), [ex, ey] = pt(0.5 + half);

  // Generation bell curve.
  let curve = '';
  for (let i = 0; i <= 40; i++) {
    const t = i / 40;
    const y = Math.exp(-Math.pow((t - 0.5) / 0.23, 2));
    const x = 40 + t * (W - 80);
    curve += `${i ? 'L' : 'M'}${x.toFixed(1)},${(cy + 6 - y * 96).toFixed(1)}`;
  }

  return `
  <svg viewBox="0 0 ${W} ${H}" width="100%" role="img"
       aria-label="Daily sun path with ${psh} peak sun hours and a ${kw} kilowatt generation curve">
    <defs>
      <linearGradient id="gfill" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#F2A104" stop-opacity=".38"/>
        <stop offset="1" stop-color="#F2A104" stop-opacity="0"/>
      </linearGradient>
    </defs>
    <path d="M40 ${cy + 6} H${W - 40}" stroke="#2C3E60" stroke-width="1"/>
    <path d="M${cx - r} ${cy} A${r} ${r} 0 0 1 ${cx + r} ${cy}"
          fill="none" stroke="#33456A" stroke-width="1.4" stroke-dasharray="3 5"/>
    <path d="M${sx.toFixed(1)} ${sy.toFixed(1)} A${r} ${r} 0 0 1 ${ex.toFixed(1)} ${ey.toFixed(1)}"
          fill="none" stroke="#FFC94A" stroke-width="4" stroke-linecap="round"/>
    <path d="${curve} L${W - 40},${cy + 6} L40,${cy + 6} Z" fill="url(#gfill)"/>
    <path d="${curve}" fill="none" stroke="#F2A104" stroke-width="2"/>
    <circle cx="${cx}" cy="${cy - r}" r="13" fill="#FFC94A"/>
    <g fill="#8FA3C2" font-family="IBM Plex Mono, monospace" font-size="10">
      <text x="40" y="${cy + 24}">Sunrise</text>
      <text x="${cx}" y="${cy + 24}" text-anchor="middle">Solar noon</text>
      <text x="${W - 40}" y="${cy + 24}" text-anchor="end">Sunset</text>
    </g>
    <g font-family="Archivo, sans-serif" text-anchor="middle">
      <text x="${cx}" y="${cy - 46}" fill="#FFC94A" font-size="26" font-weight="800">${psh} h</text>
      <text x="${cx}" y="${cy - 28}" fill="#8FA3C2" font-family="IBM Plex Mono, monospace"
            font-size="9" letter-spacing="1.6">PEAK SUN HOURS</text>
    </g>
    <g font-family="IBM Plex Mono, monospace" font-size="10" fill="#00A98F">
      <text x="${W - 44}" y="46" text-anchor="end">${gen.daily_kwh} kWh generated per day</text>
      <text x="${W - 44}" y="62" text-anchor="end">${num(gen.monthly_kwh)} kWh per month</text>
    </g>
  </svg>`;
}

/* --------------------------------------------------- SVG: panel array grid */
function panelArray(count, panelWatts, roof) {
  const cols = Math.min(10, Math.ceil(Math.sqrt(count * 1.7)));
  const rows = Math.ceil(count / cols);
  const pw = 46, ph = 30, gap = 5, pad = 22;
  const W = pad * 2 + cols * (pw + gap) - gap;
  const H = pad * 2 + rows * (ph + gap) - gap + 20;

  let cells = '';
  for (let i = 0; i < count; i++) {
    const x = pad + (i % cols) * (pw + gap);
    const y = pad + Math.floor(i / cols) * (ph + gap);
    cells += `<g><rect x="${x}" y="${y}" width="${pw}" height="${ph}" rx="2"
        fill="#1E3560" stroke="#4B6EA8" stroke-width=".9"/>
      <path d="M${x + pw / 3} ${y}v${ph}M${x + 2 * pw / 3} ${y}v${ph}M${x} ${y + ph / 2}h${pw}"
        stroke="#7FA0D6" stroke-width=".5" opacity=".5"/></g>`;
  }

  return `
  <svg viewBox="0 0 ${W} ${H}" width="100%" style="max-width:${W}px"
       role="img" aria-label="${count} solar panels of ${panelWatts} watts each">
    <rect x="6" y="6" width="${W - 12}" height="${H - 26}" rx="8"
          fill="none" stroke="#33456A" stroke-dasharray="4 5"/>
    ${cells}
    <text x="${W / 2}" y="${H - 6}" text-anchor="middle" fill="#8FA3C2"
          font-family="IBM Plex Mono, monospace" font-size="10">
      ${count} × ${panelWatts} W  ·  ${roof.required_sqft.toLocaleString()} sq ft needed
    </text>
  </svg>`;
}

/* ------------------------------------------------------------------ render */
function render(d) {
  placeholder.style.display = 'none';
  results.classList.remove('is-hidden');

  const notes = d.notes.map(n =>
    `<div class="note note-${n.level}"><span>${esc(n.text)}</span></div>`).join('');

  const workings = d.workings.map((w, i) => `
    <div class="working">
      <div class="working-no">${String(i + 1).padStart(2, '0')}</div>
      <div>
        <div class="working-step">${esc(w.step)}</div>
        <div class="working-formula">${esc(w.formula)}</div>
        <div class="working-sub">${esc(w.substitution)}</div>
      </div>
      <div class="working-result">${esc(w.result)}</div>
    </div>`).join('');

  const battery = d.battery.units
    ? `<tr><td>Battery bank</td><td>${d.battery.unit.brand} ${d.battery.unit.code}</td>
         <td class="num">${d.battery.units} × ${d.battery.unit.kwh} kWh</td></tr>`
    : `<tr><td>Battery bank</td><td class="muted">Not required for this system</td><td class="num">—</td></tr>`;

  const packages = d.packages.map(p => `
    <tr>
      <td><strong>${esc(p.name)}</strong><br>
        <span class="muted small">${esc(p.panels)} · ${esc(p.inverter)} · ${esc(p.battery)}</span></td>
      <td><span class="badge ${p.fit === 'Best match' ? 'badge-signed' : 'badge-draft'}">${esc(p.fit)}</span></td>
      <td class="num">${pkr(p.price)}</td>
    </tr>`).join('');

  const appliances = d.consumption.appliances.length ? `
    <div class="card">
      <div class="card-head"><div><h2>Appliance load profile</h2>
        <p>Heaviest first — this is what sets your battery bank.</p></div></div>
      <table>
        <thead><tr><th>Appliance</th><th>Qty</th><th class="right">Watts</th>
          <th class="right">Hours</th><th class="right">kWh/day</th></tr></thead>
        <tbody>${d.consumption.appliances.map(a => `
          <tr><td>${esc(a.label)}</td><td class="mono">${a.quantity}</td>
            <td class="num">${num(a.total_watts)}</td>
            <td class="num">${a.daily_hours}</td>
            <td class="num">${a.daily_kwh}</td></tr>`).join('')}</tbody>
      </table>
    </div>` : '';

  const fin = d.financials;

  results.innerHTML = `
    <div class="card">
      <div class="card-head">
        <div>
          <div class="eyebrow">Recommendation · ${esc(d.basis)}</div>
          <h2>${d.capacity.recommended_kw} kW ${esc(d.system_type.label)} system in ${esc(d.location.city)}</h2>
        </div>
      </div>

      <div class="grid grid-4" style="gap:12px;">
        <div class="readout is-solar">
          <div class="readout-label">System size</div>
          <div class="readout-value">${d.capacity.recommended_kw}<small> kW</small></div>
          <div class="readout-note">${d.capacity.adjusted_kw} kW after losses</div>
        </div>
        <div class="readout">
          <div class="readout-label">Panels</div>
          <div class="readout-value">${d.array.panel_count}</div>
          <div class="readout-note">${d.array.panel.watts} W ${esc(d.array.panel.brand)}</div>
        </div>
        <div class="readout">
          <div class="readout-label">Inverter</div>
          <div class="readout-value">${d.inverter.size_kw}<small> kW</small></div>
          <div class="readout-note">DC/AC ratio ${d.inverter.dc_ac_ratio}</div>
        </div>
        <div class="readout is-volt">
          <div class="readout-label">Monthly saving</div>
          <div class="readout-value">${num(fin.monthly_saving)}<small> PKR</small></div>
          <div class="readout-note">${fin.payback_years ? fin.payback_years + ' year payback' : 'Payback not calculable'}</div>
        </div>
      </div>

      <div class="mt">${notes}</div>
    </div>

    <div class="card array-figure">
      ${sunArc(d.location.peak_sun_hours, d.generation, d.capacity.recommended_kw)}
      <figcaption>Sun path and generation curve — ${esc(d.location.city)}</figcaption>
    </div>

    <div class="grid grid-2">
      <div class="card">
        <div class="card-head"><div><h2>Array layout</h2>
          <p>${d.roof.checked
              ? (d.roof.fits ? 'Fits your roof' : 'Larger than the roof area you entered')
              : 'Enter your roof area to check the fit'}</p></div></div>
        <div class="array-figure">
          ${panelArray(d.array.panel_count, d.array.panel.watts, d.roof)}
        </div>
      </div>

      <div class="card">
        <div class="card-head"><div><h2>System components</h2></div></div>
        <table>
          <tbody>
            <tr><td>Solar panels</td><td>${esc(d.array.panel.brand)} ${esc(d.array.panel.code)}</td>
              <td class="num">${d.array.panel_count} × ${d.array.panel.watts} W</td></tr>
            <tr><td>Array output</td><td class="muted">Total DC capacity</td>
              <td class="num">${num(d.array.array_watts)} W</td></tr>
            <tr><td>Inverter</td><td>${esc(d.inverter.type)}</td>
              <td class="num">${d.inverter.size_kw} kW</td></tr>
            ${battery}
            <tr><td>Roof area needed</td><td class="muted">Including walkways and tilt spacing</td>
              <td class="num">${num(d.roof.required_sqft)} sq ft</td></tr>
            <tr><td>Connected load</td><td class="muted">From your appliance list</td>
              <td class="num">${num(d.consumption.connected_load_w)} W</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><div><h2>How we got there</h2>
        <p>Every step is a published formula. No estimation model, nothing hidden.</p></div></div>
      <div class="workings">${workings}</div>
    </div>

    ${appliances}

    <div class="card">
      <div class="card-head"><div><h2>Cost and return</h2>
        <p>Indicative only — the site survey and quotation confirm the final figure.</p></div></div>
      <div class="stat-strip mb">
        <div class="stat"><div class="stat-label">Estimated cost</div>
          <div class="stat-value">${pkr(fin.estimated_cost)}</div></div>
        <div class="stat"><div class="stat-label">Bill today</div>
          <div class="stat-value">${pkr(fin.current_monthly_bill)}</div></div>
        <div class="stat"><div class="stat-label">Bill after solar</div>
          <div class="stat-value">${pkr(fin.projected_monthly_bill)}</div></div>
        <div class="stat"><div class="stat-label">25-year net gain</div>
          <div class="stat-value">${pkr(fin.twenty_five_year_saving)}</div></div>
      </div>
      <table>
        <tbody>
          <tr><td>Equipment and installation</td><td class="num">${pkr(fin.equipment_and_installation)}</td></tr>
          <tr><td>Battery bank</td><td class="num">${fin.battery_cost ? pkr(fin.battery_cost) : '—'}</td></tr>
          <tr><td>Units offset each month</td><td class="num">${fin.units_offset} kWh</td></tr>
          <tr><td>Units exported to the grid</td><td class="num">${fin.units_exported} kWh</td></tr>
          <tr><td>Net-metering credit</td><td class="num">${fin.export_credit ? pkr(fin.export_credit) : '—'}</td></tr>
          <tr><td>Annual saving</td><td class="num">${pkr(fin.annual_saving)}</td></tr>
          <tr><td>CO₂ avoided each year</td><td class="num">${fin.co2_offset_tonnes_year} tonnes
            <span class="muted">(≈ ${num(fin.trees_equivalent)} trees)</span></td></tr>
        </tbody>
      </table>
    </div>

    <div class="card">
      <div class="card-head"><div><h2>Closest packages</h2>
        <p>Ready-made bundles near your calculated size.</p></div></div>
      <table>
        <thead><tr><th>Package</th><th>Fit</th><th class="right">Price</th></tr></thead>
        <tbody>${packages}</tbody>
      </table>
    </div>
  `;

  results.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
