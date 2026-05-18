import { useState, useEffect } from "react";
import { HumanGateData } from "../types";

interface Props {
  data: HumanGateData;
  onApprove: (paramValues: Record<string, string>) => void;
  onReject: () => void;
  onRequestChanges: (feedback: string) => void;
  submitting: boolean;
}

type Mode = "review" | "feedback";

export function HumanGate({ data, onApprove, onReject, onRequestChanges, submitting }: Props) {
  const [mode, setMode] = useState<Mode>("review");
  const [params, setParams] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState("");

  // Pre-fill suggested parameter values from LLM on mount / when data changes
  useEffect(() => {
    const defaults: Record<string, string> = {};
    for (const sp of data.suggested_parameters ?? []) {
      defaults[sp.field_name] = sp.suggested_value;
    }
    setParams((prev) => ({ ...defaults, ...prev }));
  }, [data]);
  const [destructiveOk, setDestructiveOk] = useState(false);
  const [copied, setCopied] = useState(false);

  const allFilled = data.missing_parameters.every((p) => params[p.field_name]?.trim());
  const canApprove = allFilled && (!data.is_destructive || destructiveOk) && !submitting;
  const canSubmitFeedback = feedback.trim().length > 0 && !submitting;

  const copyYaml = () => {
    navigator.clipboard.writeText(data.final_yaml).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const handleSubmitFeedback = () => {
    if (canSubmitFeedback) {
      onRequestChanges(feedback.trim());
    }
  };

  return (
    <div className="w-full max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">
            {mode === "feedback" ? "Request Plan Changes" : "Review Remediation Plan"}
          </h2>
          <p className="text-sm text-slate-400 mt-0.5">
            Thread&nbsp;
            <code className="font-mono text-sky-400 text-xs">{data.thread_id}</code>
          </p>
        </div>
        <span
          className={`text-xs font-semibold px-3 py-1 rounded-full border ${
            data.is_destructive
              ? "bg-red-500/10 border-red-500/40 text-red-400"
              : "bg-emerald-500/10 border-emerald-500/40 text-emerald-400"
          }`}
        >
          {data.is_destructive ? "⚠ Destructive" : "✓ Safe"}
        </span>
      </div>

      {/* Destructive warning (review mode only) */}
      {mode === "review" && data.is_destructive && (
        <div className="bg-red-950/50 border border-red-500/40 rounded-xl p-4">
          <div className="flex items-start gap-3">
            <svg className="w-5 h-5 text-red-400 mt-0.5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v4m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
            </svg>
            <div className="flex-1">
              <p className="text-red-300 font-semibold text-sm">Destructive actions detected</p>
              <p className="text-red-400/80 text-xs mt-1">
                One or more steps will permanently delete, purge, or terminate resources. Review
                carefully before authorizing.
              </p>
              <label className="flex items-center gap-2 mt-3 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={destructiveOk}
                  onChange={(e) => setDestructiveOk(e.target.checked)}
                  className="w-4 h-4 accent-red-500 cursor-pointer"
                />
                <span className="text-red-300 text-sm">
                  I understand and authorize this destructive action
                </span>
              </label>
            </div>
          </div>
        </div>
      )}

      {/* YAML viewer (always visible) */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold text-slate-400 uppercase tracking-widest">
            {mode === "feedback" ? "Current Plan (to be revised)" : "Generated Execution Plan"}
          </span>
          <button
            onClick={copyYaml}
            className="text-xs text-slate-500 hover:text-slate-300 transition-colors flex items-center gap-1"
          >
            {copied ? (
              <>
                <svg className="w-3.5 h-3.5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                </svg>
                <span className="text-emerald-400">Copied</span>
              </>
            ) : (
              <>
                <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                  <path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1" />
                </svg>
                Copy YAML
              </>
            )}
          </button>
        </div>
        <pre className="bg-slate-900 border border-slate-800 rounded-xl p-4 overflow-auto text-xs font-mono text-slate-300 max-h-64 leading-relaxed">
          {data.final_yaml || "(no YAML generated)"}
        </pre>
      </div>

      {/* ── REVIEW MODE ─────────────────────────────────────────────────────── */}
      {mode === "review" && (
        <>
          {/* AI-suggested parameters — pre-filled, operator can override */}
          {(data.suggested_parameters ?? []).length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-3">
                <p className="text-xs font-semibold text-amber-400 uppercase tracking-widest">
                  AI-Suggested Values ({data.suggested_parameters.length})
                </p>
                <span className="text-xs text-slate-500">— review and override if needed</span>
              </div>
              <div className="space-y-3">
                {data.suggested_parameters.map((sp) => {
                  const isModified = params[sp.field_name] !== undefined && params[sp.field_name] !== sp.suggested_value;
                  return (
                    <div key={sp.field_name} className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <label className="text-sm text-slate-200 font-medium">
                          {sp.prompt_message}
                          <span className="ml-2 font-mono text-xs text-slate-500">({sp.field_name})</span>
                        </label>
                        {isModified && (
                          <span className="text-xs text-amber-400 bg-amber-500/10 border border-amber-500/30 px-1.5 py-0.5 rounded flex-shrink-0">
                            modified
                          </span>
                        )}
                      </div>
                      <input
                        type="text"
                        value={params[sp.field_name] ?? sp.suggested_value}
                        onChange={(e) =>
                          setParams((prev) => ({ ...prev, [sp.field_name]: e.target.value }))
                        }
                        className="w-full bg-slate-900 border border-amber-500/30 rounded-lg px-3 py-2 text-sm font-mono text-slate-200
                          focus:outline-none focus:border-amber-400 focus:ring-1 focus:ring-amber-400 transition-colors"
                      />
                      <p className="text-xs text-slate-500 leading-relaxed">
                        <span className="text-amber-500/70">AI reasoning:</span> {sp.reasoning}
                        <span className="ml-2 text-slate-600">· step: <code>{sp.target_step}</code></span>
                      </p>
                      {isModified && (
                        <button
                          onClick={() => setParams((prev) => ({ ...prev, [sp.field_name]: sp.suggested_value }))}
                          className="text-xs text-slate-500 hover:text-amber-400 transition-colors"
                        >
                          ↩ Restore AI suggestion ({sp.suggested_value})
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Missing parameters — operator MUST fill */}
          {data.missing_parameters.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-3">
                <p className="text-xs font-semibold text-red-400 uppercase tracking-widest">
                  Required Inputs ({data.missing_parameters.length})
                </p>
                <span className="text-xs text-slate-500">— cannot be inferred, must be provided</span>
              </div>
              <div className="space-y-3">
                {data.missing_parameters.map((p) => (
                  <div key={p.field_name} className="rounded-lg border border-red-500/20 bg-red-500/5 p-3 space-y-2">
                    <label className="block text-sm text-slate-200 font-medium">
                      {p.prompt_message}
                      <span className="ml-2 font-mono text-xs text-slate-500">({p.field_name})</span>
                    </label>
                    <input
                      type="text"
                      value={params[p.field_name] ?? ""}
                      onChange={(e) =>
                        setParams((prev) => ({ ...prev, [p.field_name]: e.target.value }))
                      }
                      placeholder={`Enter ${p.field_name}…`}
                      className="w-full bg-slate-900 border border-red-500/30 rounded-lg px-3 py-2 text-sm font-mono text-slate-200
                        placeholder-slate-600 focus:outline-none focus:border-red-400 focus:ring-1 focus:ring-red-400 transition-colors"
                    />
                    <p className="text-xs text-slate-600">
                      Step: <code className="text-slate-500">{p.target_step}</code>
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Action buttons */}
          <div className="flex gap-3 pt-2">
            <button
              onClick={() => onApprove(params)}
              disabled={!canApprove}
              className="flex-1 py-3 px-6 rounded-xl font-semibold text-sm transition-all
                bg-emerald-600 hover:bg-emerald-500 text-white
                disabled:opacity-40 disabled:cursor-not-allowed
                focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:ring-offset-2 focus:ring-offset-slate-950"
            >
              {submitting ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                  </svg>
                  Submitting…
                </span>
              ) : (
                "Approve & Execute"
              )}
            </button>

            <button
              onClick={() => setMode("feedback")}
              disabled={submitting}
              className="px-6 py-3 rounded-xl font-semibold text-sm transition-all
                bg-amber-500/10 hover:bg-amber-500/20 text-amber-400
                disabled:opacity-40 disabled:cursor-not-allowed
                border border-amber-500/30 hover:border-amber-500/50
                focus:outline-none focus:ring-2 focus:ring-amber-500 focus:ring-offset-2 focus:ring-offset-slate-950"
            >
              Request Changes
            </button>

            <button
              onClick={onReject}
              disabled={submitting}
              className="px-6 py-3 rounded-xl font-semibold text-sm transition-all
                bg-slate-800 hover:bg-slate-700 text-slate-300
                disabled:opacity-40 disabled:cursor-not-allowed
                border border-slate-700 hover:border-slate-600
                focus:outline-none focus:ring-2 focus:ring-slate-500 focus:ring-offset-2 focus:ring-offset-slate-950"
            >
              Reject
            </button>
          </div>
        </>
      )}

      {/* ── FEEDBACK MODE ───────────────────────────────────────────────────── */}
      {mode === "feedback" && (
        <>
          <div className="bg-amber-500/5 border border-amber-500/20 rounded-xl p-4 space-y-1">
            <p className="text-amber-300 text-sm font-semibold">AI-powered plan revision</p>
            <p className="text-amber-400/70 text-xs">
              Describe what you want changed. The DAG Generator agent will re-read all previous
              analysis (triage, strategy, operator matches) and produce a revised plan incorporating
              your feedback.
            </p>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-400 uppercase tracking-widest mb-2">
              Your Feedback
            </label>
            <textarea
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder={
                "Example: Remove the service restart step — only rotate logs and check disk space. " +
                "Also add a health check at the end."
              }
              rows={5}
              disabled={submitting}
              className="w-full bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-200
                placeholder-slate-600 leading-relaxed resize-none
                focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500
                disabled:opacity-50 transition-colors"
            />
            <p className="text-xs text-slate-600 mt-1">
              Be specific. The agent will explicitly address each point in its reasoning before generating the revised plan.
            </p>
          </div>

          <div className="flex gap-3">
            <button
              onClick={handleSubmitFeedback}
              disabled={!canSubmitFeedback}
              className="flex-1 py-3 px-6 rounded-xl font-semibold text-sm transition-all
                bg-amber-600 hover:bg-amber-500 text-white
                disabled:opacity-40 disabled:cursor-not-allowed
                focus:outline-none focus:ring-2 focus:ring-amber-500 focus:ring-offset-2 focus:ring-offset-slate-950"
            >
              {submitting ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                  </svg>
                  Regenerating…
                </span>
              ) : (
                "Submit Feedback & Regenerate"
              )}
            </button>

            <button
              onClick={() => { setMode("review"); setFeedback(""); }}
              disabled={submitting}
              className="px-6 py-3 rounded-xl font-semibold text-sm transition-all
                bg-slate-800 hover:bg-slate-700 text-slate-300
                disabled:opacity-40 disabled:cursor-not-allowed
                border border-slate-700 hover:border-slate-600
                focus:outline-none focus:ring-2 focus:ring-slate-500 focus:ring-offset-2 focus:ring-offset-slate-950"
            >
              Back
            </button>
          </div>
        </>
      )}
    </div>
  );
}
