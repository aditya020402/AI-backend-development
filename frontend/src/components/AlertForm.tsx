import React, { useState } from "react";

interface Props {
  onSubmit: (alertText: string) => void;
  loading: boolean;
}

const EXAMPLE = `CRITICAL: Disk usage at 97% on prod-web-01
Host: prod-web-01.internal
Service: nginx / log aggregator
Path: /var/log
Alert source: Prometheus node_exporter
Threshold breached: 95%`;

export function AlertForm({ onSubmit, loading }: Props) {
  const [text, setText] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (text.trim()) onSubmit(text.trim());
  };

  return (
    <div className="w-full max-w-2xl mx-auto">
      <div className="mb-8 text-center">
        <div className="inline-flex items-center gap-2 bg-sky-500/10 border border-sky-500/20 rounded-full px-4 py-1.5 mb-4">
          <span className="w-2 h-2 rounded-full bg-sky-400 animate-pulse" />
          <span className="text-sky-400 text-sm font-mono">Agent ready</span>
        </div>
        <h1 className="text-3xl font-bold text-white mb-2">SRE Remediation Agent</h1>
        <p className="text-slate-400 text-sm">
          Paste your raw alert text — the agent analyses, plans, and executes a remediation
          workflow with your approval.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="relative">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={EXAMPLE}
            rows={8}
            className="w-full bg-slate-900 border border-slate-700 rounded-xl p-4 font-mono text-sm text-slate-200 placeholder-slate-600 resize-none focus:outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500 transition-colors"
            disabled={loading}
          />
          {!text && (
            <button
              type="button"
              onClick={() => setText(EXAMPLE)}
              className="absolute bottom-3 right-3 text-xs text-slate-500 hover:text-slate-300 transition-colors"
            >
              Use example
            </button>
          )}
        </div>

        <button
          type="submit"
          disabled={!text.trim() || loading}
          className="w-full py-3 px-6 rounded-xl font-semibold text-sm transition-all
            bg-sky-500 hover:bg-sky-400 text-white
            disabled:opacity-40 disabled:cursor-not-allowed
            focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 focus:ring-offset-slate-950"
        >
          {loading ? (
            <span className="flex items-center justify-center gap-2">
              <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
              </svg>
              Connecting…
            </span>
          ) : (
            "Analyze & Remediate →"
          )}
        </button>
      </form>
    </div>
  );
}
