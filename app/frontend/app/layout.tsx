import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "AI Investment Research",
  description: "Quantitative + AI investment research platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#0d1117] text-[#e6edf3]">
        <Providers>
          <nav className="border-b border-[#30363d] px-6 py-3 flex items-center gap-4 text-sm bg-[#161b22]">
            <a href="/" className="font-semibold text-base shrink-0 text-[#e6edf3]">📈 AI Research</a>
          </nav>
          <main className="max-w-5xl mx-auto px-4 py-8">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
