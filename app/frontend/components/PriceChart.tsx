"use client";
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from "recharts";

interface PriceBar {
  date: string;
  close: number;
  adjusted_close?: number;
}

export function PriceChart({ prices }: { prices: PriceBar[] }) {
  const data = prices.map((p) => ({ date: p.date.slice(0, 10), price: p.close }));
  const min = Math.min(...data.map((d) => d.price));
  const max = Math.max(...data.map((d) => d.price));
  const pad = (max - min) * 0.05;

  const isDown = data.length >= 2 && data[data.length - 1].price < data[0].price;
  const lineColor = isDown ? "#f85149" : "#3fb950";

  return (
    <div>
      <h2 className="text-xs font-semibold text-[#8b949e] uppercase tracking-wide mb-3">
        Price — 1 Year
      </h2>
      <div className="border border-[#30363d] rounded p-4 bg-[#161b22]">
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#21262d" />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 11, fill: "#8b949e" }}
              tickFormatter={(v) => v.slice(5)}
              interval={Math.floor(data.length / 6)}
            />
            <YAxis
              domain={[min - pad, max + pad]}
              tick={{ fontSize: 11, fill: "#8b949e" }}
              tickFormatter={(v) => `$${v.toFixed(0)}`}
              width={56}
            />
            <Tooltip
              formatter={(v: number) => [`$${v.toFixed(2)}`, "Close"]}
              labelFormatter={(l) => `Date: ${l}`}
              contentStyle={{ fontSize: 12, background: "#161b22", border: "1px solid #30363d", color: "#e6edf3" }}
            />
            <Line
              type="monotone"
              dataKey="price"
              stroke={lineColor}
              dot={false}
              strokeWidth={1.5}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
