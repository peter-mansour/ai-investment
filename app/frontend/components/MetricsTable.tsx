const PCT_METRICS = new Set([
  "revenue_growth", "fcf_growth", "roic", "operating_margin", "fcf_yield",
]);

const LABELS: Record<string, string> = {
  revenue: "Revenue (TTM)",
  revenue_growth: "Revenue Growth (YoY TTM)",
  net_income: "Net Income (TTM)",
  eps: "EPS (Diluted)",
  operating_cash_flow: "Operating Cash Flow (TTM)",
  capex: "CapEx (TTM)",
  fcf: "Free Cash Flow (TTM)",
  fcf_growth: "FCF Growth (YoY TTM)",
  roic: "ROIC",
  operating_margin: "Operating Margin",
  debt_equity: "Debt / Equity",
  cash: "Cash & Equivalents",
  pe: "P/E Ratio",
  fcf_yield: "FCF Yield",
};

function fmt(name: string, value: number | null): string {
  if (value == null) return "N/A";
  if (PCT_METRICS.has(name)) return `${(value * 100).toFixed(1)}%`;
  if (name === "pe" || name === "debt_equity") return value.toFixed(2);
  if (Math.abs(value) >= 1e9) return `$${(value / 1e9).toFixed(2)}B`;
  if (Math.abs(value) >= 1e6) return `$${(value / 1e6).toFixed(2)}M`;
  return value.toFixed(2);
}

export function MetricsTable({ metrics }: { metrics: Record<string, number | null> }) {
  const entries = Object.entries(LABELS)
    .map(([key, label]) => ({ key, label, value: metrics[key] ?? null }));

  return (
    <div>
      <h2 className="text-xs font-semibold text-[#8b949e] uppercase tracking-wide mb-3">
        Financial Metrics
      </h2>
      <div className="border border-[#30363d] rounded divide-y divide-[#21262d]">
        {entries.map(({ key, label, value }) => (
          <div key={key} className="flex justify-between px-4 py-2.5 text-sm">
            <span className="text-[#8b949e]">{label}</span>
            <span className={`font-mono ${value == null ? "text-[#484f58]" : "font-medium text-[#e6edf3]"}`}>
              {fmt(key, value)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
