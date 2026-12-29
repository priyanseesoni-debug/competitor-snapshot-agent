import Link from "next/link";
import { API_BASE_URL } from "@/lib/api";

export function Header() {
  return (
    <header className="no-print border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-sm font-bold text-white">
            CS
          </div>
          <div>
            <div className="text-sm font-semibold text-slate-900">Competitor Snapshot Agent</div>
            <div className="text-xs text-slate-500">Source-backed sales call research</div>
          </div>
        </Link>
        <nav className="flex items-center gap-4 text-sm">
          <Link href="/" className="font-medium text-slate-700 hover:text-slate-900">
            Dashboard
          </Link>
          <Link href="/changes" className="font-medium text-slate-700 hover:text-slate-900">
            Monitoring
          </Link>
          <a
            href={`${API_BASE_URL}/docs`}
            target="_blank"
            rel="noopener noreferrer"
            className="text-slate-500 hover:text-slate-900"
          >
            API Docs
          </a>
        </nav>
      </div>
    </header>
  );
}
