async function fetchFirstAvailable(paths) {
  for (const path of paths) {
    try {
      const res = await fetch(path);
      if (res.ok) return await res.json();
    } catch (_) {
      // Try next path
    }
  }
  throw new Error("Could not load data from: " + paths.join(", "));
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

let allModels = [];

function renderRegistryRows() {
  const query = document.getElementById("search-input").value.trim().toLowerCase();
  const tier = document.getElementById("tier-filter").value;
  const provider = document.getElementById("provider-filter").value;
  const sort = document.getElementById("sort-select").value;

  let filtered = allModels.filter((m) => {
    if (tier && m.tier_id !== tier) return false;
    if (provider && m.provider !== provider) return false;
    if (query) {
      const hay = `${m.model_name} ${m.id} ${m.provider}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  filtered.sort((a, b) => {
    if (sort === "score_desc") return (b.benchmark_score ?? -1) - (a.benchmark_score ?? -1);
    if (sort === "score_asc") return (a.benchmark_score ?? 1e9) - (b.benchmark_score ?? 1e9);
    if (sort === "date_desc") return (b.release_date ?? "").localeCompare(a.release_date ?? "");
    return a.model_name.localeCompare(b.model_name);
  });

  const tbody = document.getElementById("registry-tbody");
  if (!filtered.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="muted">No matching models found.</td></tr>';
  } else {
    tbody.innerHTML = filtered
      .map((m) => {
        const ci = m.confidence_interval
          ? ` <span class="muted">(${m.confidence_interval.low.toFixed(1)}&ndash;${m.confidence_interval.high.toFixed(1)})</span>`
          : "";
        const star = m.boundary_uncertain ? ' <strong title="Confidence interval straddles tier boundary">*</strong>' : "";
        const score = m.benchmark_score !== null ? `${m.benchmark_score.toFixed(2)}${star}${ci}` : "Unrated";
        return `<tr>
          <td><span class="badge-tier bg-${escapeHtml(m.tier_id)}">${escapeHtml(m.tier_id)} ${escapeHtml(m.tier_name)}</span></td>
          <td><strong>${escapeHtml(m.model_name)}</strong></td>
          <td>${escapeHtml(m.provider)}</td>
          <td><code>${escapeHtml(m.reasoning_configuration ?? "default")}</code></td>
          <td>${score}</td>
          <td>${escapeHtml(m.release_date ?? "—")}</td>
          <td><code>${escapeHtml(m.id)}</code></td>
        </tr>`;
      })
      .join("");
  }

  document.getElementById("visible-count").textContent = `Showing ${filtered.length} of ${allModels.length} models`;
}

async function init() {
  try {
    const registry = await fetchFirstAvailable(["data/models.json", "../data/models.json"]);
    allModels = registry.models || [];

    document.getElementById("meta-date").textContent = registry.classification_date;
    document.getElementById("meta-source").textContent = `${registry.benchmark_source}`;
    document.getElementById("meta-quality").textContent =
      `GVF ${registry.quality_metrics.gvf.toFixed(3)} / Sil ${registry.quality_metrics.silhouette.toFixed(3)}`;
    document.getElementById("meta-count").textContent = `${allModels.length} (cohort ${registry.cohort_size})`;

    document.getElementById("attribution-text").textContent = registry.source_attribution;
    document.getElementById("license-text").textContent = registry.source_license;

    const b = registry.boundaries;
    document.getElementById("range-T1").textContent = `Score < ${b.T1_T2.toFixed(2)}`;
    document.getElementById("range-T2").textContent = `${b.T1_T2.toFixed(2)} <= Score < ${b.T2_T3.toFixed(2)}`;
    document.getElementById("range-T3").textContent = `${b.T2_T3.toFixed(2)} <= Score < ${b.T3_T4.toFixed(2)}`;
    document.getElementById("range-T4").textContent = `Score >= ${b.T3_T4.toFixed(2)}`;

    const counts = { T1: 0, T2: 0, T3: 0, T4: 0 };
    const providers = new Set();
    for (const m of allModels) {
      if (counts[m.tier_id] !== undefined) counts[m.tier_id]++;
      providers.add(m.provider);
    }
    for (const tid of Object.keys(counts)) {
      document.getElementById(`count-${tid}`).textContent = `${counts[tid]} models`;
    }

    const pSelect = document.getElementById("provider-filter");
    for (const p of Array.from(providers).sort()) {
      const opt = document.createElement("option");
      opt.value = p;
      opt.textContent = p;
      pSelect.appendChild(opt);
    }

    for (const id of ["search-input", "tier-filter", "provider-filter", "sort-select"]) {
      document.getElementById(id).addEventListener("input", renderRegistryRows);
      document.getElementById(id).addEventListener("change", renderRegistryRows);
    }
    renderRegistryRows();
  } catch (err) {
    document.getElementById("registry-tbody").innerHTML =
      `<tr><td colspan="7" class="muted">Failed to load registry: ${escapeHtml(err.message)}</td></tr>`;
  }

  try {
    const history = await fetchFirstAvailable(["data/history/index.json", "../data/history/index.json"]);
    const snaps = history.snapshots || [];
    const el = document.getElementById("history-container");
    if (!snaps.length) {
      el.textContent = "No historical snapshots recorded yet.";
    } else {
      el.innerHTML = snaps
        .slice()
        .reverse()
        .map((s) => {
          const changes = s.tier_changes?.length
            ? `${s.tier_changes.length} tier change(s)`
            : "Initial baseline / no tier changes";
          return `<div style="margin-bottom:0.6rem">
            <strong>${escapeHtml(s.date)}</strong> &middot;
            Methodology <code>v${escapeHtml(s.methodology_version)}</code> &middot;
            ${s.model_count} models &middot;
            Bounds [${s.boundaries.T1_T2}, ${s.boundaries.T2_T3}, ${s.boundaries.T3_T4}] &middot;
            <span class="muted">${escapeHtml(changes)}</span>
          </div>`;
        })
        .join("");
    }
  } catch (_) {
    document.getElementById("history-container").textContent = "Historical index unavailable.";
  }
}

init();
