interface QuantScore {
  composite: number | null;
  growth: number | null;
  quality: number | null;
  financial_health: number | null;
  valuation: number | null;
  momentum: number | null;
  data_coverage: number | null;
  scoring_version: string;
  as_of_date: string;
}

interface Props {
  score: QuantScore;
  researchConfidence?: number | null; // 0.0–1.0 deterministic, from latest research report
}

function ScoreBar({ label, score }: { label: string; score: number | null }) {
  const pct = score ?? 0;
  const color =
    pct >= 70 ? "bg-green-500" : pct >= 45 ? "bg-yellow-400" : "bg-red-500";
  return (
    <div className="flex items-center gap-3 text-sm">
      <span className="w-40 text-[#8b949e] shrink-0">{label}</span>
      <div className="flex-1 bg-[#21262d] rounded-full h-2">
        <div className={`${color} h-2 rounded-full transition-all`} style={{ width: `${pct}%` }} />
      </div>
      <span className="w-8 text-right font-mono font-semibold text-[#e6edf3]">
        {score != null ? Math.round(score) : "—"}
      </span>
    </div>
  );
}

export function QuantScoreCard({ score, researchConfidence }: Props) {
  const composite = score.composite != null ? Math.round(score.composite) : null;
  const coveragePct = score.data_coverage != null ? Math.round(score.data_coverage * 100) : null;
  const compositeColor =
    composite != null && composite >= 70
      ? "text-green-400"
      : composite != null && composite >= 45
      ? "text-yellow-400"
      : "text-red-400";

  return (
    <div className="border border-[#30363d] rounded p-5 bg-[#161b22]">
      {/* Header row: title left, scores right */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xs font-semibold text-[#8b949e] uppercase tracking-wide">
          Quant Score
        </h2>
        <div className="flex items-center gap-4">
          {coveragePct != null && (
            <span className="text-xs text-[#8b949e]">Coverage: {coveragePct}%</span>
          )}
          <span className="text-xs text-[#8b949e] bg-[#21262d] px-2 py-0.5 rounded">
            {score.scoring_version}
          </span>
          {/* Quant composite */}
          <div className="text-center">
            <div className={`text-2xl font-bold ${compositeColor}`}>{composite ?? "—"}</div>
            <div className="text-xs text-[#8b949e]">Quant</div>
          </div>
          {/* Divider */}
          {researchConfidence != null && (
            <>
              <div className="w-px h-8 bg-[#30363d]" />
              {/* AI confidence */}
              <div className="text-center">
                <div className={`text-2xl font-bold ${
                  researchConfidence >= 0.70 ? "text-green-400"
                  : researchConfidence >= 0.45 ? "text-yellow-400"
                  : "text-red-400"
                }`}>
                  {Math.round(researchConfidence * 100)}%
                </div>
                <div className="text-xs text-[#8b949e]">AI Confidence</div>
              </div>
            </>
          )}
        </div>
      </div>
      <div className="space-y-2.5">
        <ScoreBar label="Growth (25%)" score={score.growth} />
        <ScoreBar label="Quality (25%)" score={score.quality} />
        <ScoreBar label="Financial Health (20%)" score={score.financial_health} />
        <ScoreBar label="Valuation (20%)" score={score.valuation} />
        <ScoreBar label="Momentum (10%)" score={score.momentum} />
      </div>
      <p className="text-xs text-[#8b949e] mt-3">
        Heuristic thresholds — not optimised. As of {score.as_of_date}.
      </p>
    </div>
  );
}
