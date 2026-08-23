"use client";
import { useState } from "react";

interface Evidence {
  id: number;
  filing_id: number;
  chunk_id: number;
  claim: string;
}

interface Report {
  ticker: string;
  price_at_time: number | null;
  quant_score: number | null;
  structured_output: string | null;
}

interface ResearchRun {
  run_id: number;
  status: string;
  completed_at: string | null;
  error_message: string | null;
  report: Report | null;
  evidence?: Evidence[];
}

interface Props {
  ticker: string;
  research: ResearchRun | null;
  runStatus: ResearchRun | null;
  polling: boolean;
  onGenerate: () => void;
  generating: boolean;
}

function Section({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h3 className="font-semibold text-sm mb-2 text-[#e6edf3]">{title}</h3>
      <ul className="space-y-1.5">
        {items.map((item, i) => (
          <li key={i} className="text-sm text-[#8b949e] flex gap-2">
            <span className="text-[#484f58] shrink-0">•</span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ResearchSection({ ticker, research, runStatus, polling, onGenerate, generating }: Props) {
  const [showEvidence, setShowEvidence] = useState(false);

  const activeRun = runStatus ?? research;
  const report = activeRun?.report;
  const structured = report?.structured_output ? JSON.parse(report.structured_output) : null;

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xs font-semibold text-[#8b949e] uppercase tracking-wide">
          AI Research Report
        </h2>
        <button
          onClick={onGenerate}
          disabled={generating}
          className="bg-[#238636] text-white px-5 py-2 rounded text-sm hover:bg-[#2ea043] font-medium disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {generating ? (polling ? "Generating…" : "Starting…") : "Generate AI Research"}
        </button>
      </div>

      {polling && (
        <div className="border border-[#1f6feb] bg-[#0d2340] rounded px-4 py-3 text-sm text-[#58a6ff] mb-4">
          ⏳ Gemini is analyzing {ticker}… This takes 30–60 seconds.
        </div>
      )}

      {runStatus?.status === "failed" && (
        <div className="border border-[#f85149] bg-[#2d0000] rounded px-4 py-3 text-sm text-[#f85149] mb-4">
          ❌ Research failed: {runStatus.error_message}
        </div>
      )}

      {structured ? (
        <div className="space-y-6 border border-[#30363d] rounded p-6 bg-[#161b22]">

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <Section title="🟢 Bull Case" items={structured.bull_case ?? []} />
            <Section title="🔴 Bear Case" items={structured.bear_case ?? []} />
          </div>

          <div>
            <h3 className="font-semibold text-sm mb-2 text-[#e6edf3]">Investment Thesis</h3>
            <p className="text-sm text-[#8b949e] leading-relaxed">{structured.thesis}</p>
          </div>

          <Section title="⚠️ Risks" items={structured.risks ?? []} />
          <Section title="🚀 Catalysts" items={structured.catalysts ?? []} />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <h3 className="font-semibold text-sm mb-2 text-[#e6edf3]">Financial Assessment</h3>
              <p className="text-sm text-[#8b949e] leading-relaxed">{structured.financial_assessment}</p>
            </div>
            <div>
              <h3 className="font-semibold text-sm mb-2 text-[#e6edf3]">Quantitative Assessment</h3>
              <p className="text-sm text-[#8b949e] leading-relaxed">{structured.quant_assessment}</p>
            </div>
          </div>

          {activeRun?.evidence && activeRun.evidence.length > 0 && (
            <div>
              <button
                onClick={() => setShowEvidence(!showEvidence)}
                className="text-xs text-[#58a6ff] hover:underline mb-2"
              >
                {showEvidence ? "Hide" : "Show"} {activeRun.evidence.length} evidence link(s)
              </button>
              {showEvidence && (
                <div className="space-y-2">
                  {activeRun.evidence.map((e) => (
                    <div key={e.id} className="text-xs border border-[#21262d] rounded px-3 py-2 bg-[#0d1117]">
                      <span className="text-[#484f58] mr-2 font-mono">
                        [filing={e.filing_id} chunk={e.chunk_id}]
                      </span>
                      <span className="text-[#8b949e]">{e.claim}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <p className="text-xs text-[#484f58] border-t border-[#21262d] pt-3">
            Generated {activeRun?.completed_at?.slice(0, 19).replace("T", " ")} UTC ·{" "}
            Price at time: ${report?.price_at_time?.toFixed(2) ?? "—"} ·{" "}
            Quant score: {report?.quant_score?.toFixed(1) ?? "—"}
          </p>
        </div>
      ) : (
        !polling && (
          <p className="text-[#484f58] text-sm py-6 text-center border border-dashed border-[#30363d] rounded">
            No research report yet. Click "Generate AI Research" to start.
          </p>
        )
      )}
    </div>
  );
}
