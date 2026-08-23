"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";

interface StockSummary {
  ticker: string;
  name: string | null;
}

async function fetchStocks(): Promise<StockSummary[]> {
  const res = await fetch("/api/v1/stocks");
  if (!res.ok) throw new Error("Failed to load stocks");
  return res.json();
}

export default function Home() {
  const router = useRouter();
  const [input, setInput] = useState("");
  const { data: stocks = [], isLoading } = useQuery({
    queryKey: ["stocks"],
    queryFn: fetchStocks,
  });

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    const ticker = input.trim().toUpperCase();
    if (ticker) router.push(`/stocks/${ticker}`);
  }

  return (
    <div>
      <div className="max-w-lg mx-auto text-center pt-10 pb-8">
        <h1 className="text-2xl font-semibold mb-2 text-[#e6edf3]">AI Investment Research</h1>
        <p className="text-[#8b949e] text-sm mb-6">Quantitative + AI analysis for any stock</p>
        <form onSubmit={handleSearch} className="flex gap-2 justify-center">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Enter ticker (e.g. IBM)"
            className="border border-[#30363d] rounded px-4 py-2 w-64 text-sm bg-[#161b22] text-[#e6edf3] placeholder-[#8b949e] focus:outline-none focus:ring-2 focus:ring-[#58a6ff]"
            autoFocus
          />
          <button
            type="submit"
            className="bg-[#238636] text-white px-5 py-2 rounded text-sm hover:bg-[#2ea043] font-medium"
          >
            Research
          </button>
        </form>
      </div>

      {!isLoading && stocks.length > 0 && (
        <div className="max-w-lg mx-auto">
          <p className="text-xs text-[#8b949e] uppercase tracking-wide font-semibold mb-2">
            Previously researched
          </p>
          <div className="border border-[#30363d] rounded divide-y divide-[#21262d]">
            {stocks.map((s) => (
              <a
                key={s.ticker}
                href={`/stocks/${s.ticker}`}
                className="flex items-center justify-between px-4 py-3 hover:bg-[#161b22]"
              >
                <span className="font-mono font-semibold text-sm text-[#e6edf3]">{s.ticker}</span>
                <span className="text-[#8b949e] text-sm">{s.name}</span>
                <span className="text-[#58a6ff] text-xs">View →</span>
              </a>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
