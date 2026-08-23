"use client";
import { useParams } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { PriceChart } from "@/components/PriceChart";
import { QuantScoreCard } from "@/components/QuantScoreCard";
import { MetricsTable } from "@/components/MetricsTable";
import { TechnicalsTable } from "@/components/TechnicalsTable";
import { FilingsList } from "@/components/FilingsList";
import { ResearchSection } from "@/components/ResearchSection";

const API = "/api/v1";

async function get<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export default function StockDetailPage() {
  const { ticker } = useParams<{ ticker: string }>();
  const qc = useQueryClient();

  const { data: stock, isLoading: stockLoading, error: stockError } = useQuery({
    queryKey: ["stock", ticker],
    queryFn: () => get<any>(`${API}/stocks/${ticker}`),
    retry: 1,
  });

  const { data: prices = [] } = useQuery({
    queryKey: ["prices", ticker],
    queryFn: () => get<any[]>(`${API}/stocks/${ticker}/prices`),
    enabled: !!stock,
  });

  const { data: metrics } = useQuery({
    queryKey: ["metrics", ticker],
    queryFn: () => get<Record<string, number | null>>(`${API}/stocks/${ticker}/metrics`),
    enabled: !!stock,
  });

  const { data: technicals } = useQuery({
    queryKey: ["technicals", ticker],
    queryFn: () => get<Record<string, number | null>>(`${API}/stocks/${ticker}/technicals`),
    enabled: !!stock,
  });

  const { data: filings = [] } = useQuery({
    queryKey: ["filings", ticker],
    queryFn: () => get<any[]>(`${API}/stocks/${ticker}/filings`),
    enabled: !!stock,
  });

  const { data: latestResearch, refetch: refetchResearch } = useQuery({
    queryKey: ["research", ticker],
    queryFn: () => get<any>(`${API}/stocks/${ticker}/research`),
    enabled: !!stock,
  });

  // ── Research generation ───────────────────────────────────────────────
  const [runId, setRunId] = useState<number | null>(null);
  const [polling, setPolling] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const startResearch = useMutation({
    mutationFn: async () => {
      const res = await fetch(`${API}/stocks/${ticker}/research`, { method: "POST" });
      if (!res.ok) throw new Error("Failed to start research");
      return res.json();
    },
    onSuccess: (data) => {
      setRunId(data.research_run_id);
      setPolling(true);
    },
  });

  // Poll for run completion
  const { data: runStatus } = useQuery({
    queryKey: ["run", runId],
    queryFn: () => get<any>(`${API}/research/${runId}`),
    enabled: polling && runId !== null,
    refetchInterval: polling ? 3000 : false,
  });

  useEffect(() => {
    if (runStatus?.status === "completed" || runStatus?.status === "failed") {
      setPolling(false);
      refetchResearch();
      qc.invalidateQueries({ queryKey: ["stock", ticker] });
    }
  }, [runStatus?.status]);

  if (stockLoading) return <p className="text-[#8b949e] text-sm py-12 text-center">Loading {ticker}…</p>;
  if (stockError) return <p className="text-[#f85149] py-12 text-center">Error: {String(stockError)}</p>;
  if (!stock) return null;

  const currentResearch = runStatus?.status === "completed" ? runStatus : latestResearch;
  const researchConfidence: number | null = currentResearch?.report?.research_confidence ?? null;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-[#e6edf3]">
            <span className="font-mono mr-2">{stock.ticker}</span>
            <span className="text-[#8b949e] font-normal">{stock.name}</span>
          </h1>
          <p className="text-[#8b949e] text-sm mt-1">
            {stock.sector} · {stock.industry}
          </p>
        </div>
        <div className="text-right">
          <div className="text-3xl font-semibold text-[#e6edf3]">
            {stock.latest_price != null ? `$${stock.latest_price.toFixed(2)}` : "—"}
          </div>
          <div className="text-[#8b949e] text-xs">{stock.price_date}</div>
        </div>
      </div>

      {/* Quant score + AI confidence together */}
      {stock.quant_score && <QuantScoreCard score={stock.quant_score} researchConfidence={researchConfidence} />}

      {/* Price chart */}
      {prices.length > 0 && <PriceChart prices={prices} />}

      {/* Financial metrics */}
      {metrics && <MetricsTable metrics={metrics} />}

      {/* Technicals */}
      {technicals && <TechnicalsTable technicals={technicals} />}

      {/* Filings */}
      {filings.length > 0 && <FilingsList filings={filings} />}

      <hr className="border-[#21262d]" />

      {/* Research section */}
      <ResearchSection
        ticker={ticker}
        research={currentResearch}
        runStatus={runStatus}
        polling={polling}
        onGenerate={() => startResearch.mutate()}
        generating={startResearch.isPending || polling}
      />
    </div>
  );
}
