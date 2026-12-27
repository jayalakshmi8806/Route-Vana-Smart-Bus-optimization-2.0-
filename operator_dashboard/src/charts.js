/**
 * Clean, lightweight SVG chart helpers for RouteVana dashboards.
 */

export function renderHorizontalBarChart(items, valueKey, labelKey, maxValue = null) {
  if (!items || items.length === 0) {
    return `<p style="color:var(--rv-text-muted);font-size:0.88rem">No chart data available yet.</p>`;
  }
  const computedMax = maxValue ?? Math.max(1, ...items.map((it) => Number(it[valueKey] || 0)));
  return items
    .map((it) => {
      const val = Number(it[valueKey] || 0);
      const pct = Math.min(100, Math.round((val / computedMax) * 100));
      return `<div style="margin-bottom:10px">
        <div style="display:flex;justify-content:space-between;font-size:0.84rem;margin-bottom:4px">
          <span><strong>${escapeHtml(it[labelKey])}</strong></span>
          <span>${val}</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${pct}%"></div>
        </div>
      </div>`;
    })
    .join("");
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
