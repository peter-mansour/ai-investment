interface Filing {
  id: number;
  form: string;
  filing_date: string | null;
  period_end: string | null;
  filing_url: string | null;
}

export function FilingsList({ filings }: { filings: Filing[] }) {
  const relevant = filings.filter((f) => f.form === "10-K" || f.form === "10-Q").slice(0, 6);

  return (
    <div>
      <h2 className="text-xs font-semibold text-[#8b949e] uppercase tracking-wide mb-3">
        SEC Filings
      </h2>
      <div className="border border-[#30363d] rounded divide-y divide-[#21262d]">
        {relevant.map((f) => (
          <div key={f.id} className="flex items-center justify-between px-4 py-2.5 text-sm">
            <span className="font-mono font-semibold w-12 text-[#e6edf3]">{f.form}</span>
            <span className="text-[#8b949e]">Filed: {f.filing_date ?? "—"}</span>
            <span className="text-[#8b949e]">Period: {f.period_end ?? "—"}</span>
            {f.filing_url ? (
              <a
                href={f.filing_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[#58a6ff] hover:underline text-xs"
              >
                SEC ↗
              </a>
            ) : (
              <span className="text-[#484f58] text-xs">—</span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
