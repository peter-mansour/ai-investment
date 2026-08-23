const LABELS: Record<string, string> = {
  current_price: "Current Price",
  sma20: "SMA 20",
  sma50: "SMA 50",
  sma200: "SMA 200",
  rsi14: "RSI (14)",
  momentum50d: "Momentum (50D)",
  max_drawdown_1y: "Max Drawdown (1Y)",
  price_vs_sma200: "Price vs SMA200",
};

function fmt(key: string, v: number | null): string {
  if (v == null) return "N/A";
  const pctKeys = new Set(["momentum50d", "max_drawdown_1y", "price_vs_sma200"]);
  if (pctKeys.has(key)) return `${(v * 100).toFixed(2)}%`;
  if (key === "rsi14") return v.toFixed(1);
  return `$${v.toFixed(2)}`;
}

export function TechnicalsTable({ technicals }: { technicals: Record<string, number | null> }) {
  const entries = Object.entries(LABELS).map(([key, label]) => ({
    key, label, value: technicals[key] ?? null,
  }));

  return (
    <div>
      <h2 className="text-xs font-semibold text-[#8b949e] uppercase tracking-wide mb-3">
        Technical Indicators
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
