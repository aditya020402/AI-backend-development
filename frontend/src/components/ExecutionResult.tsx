import { useState } from "react";
import { NodeOutputMap, NodeState } from "../types";
import { AgentOutputFeed } from "./AgentOutputFeed";

interface Props {
  status: string;
  airflowRunId: string;
  threadId: string;
  finalYaml: string;
  nodeOutputs: NodeOutputMap;
  nodes: NodeState[];
  onReset: () => void;
}

function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };
  return (
    <button
      onClick={copy}
      className="text-xs text-slate-500 hover:text-slate-300 transition-colors flex items-center gap-1"
    >
      {copied ? (
        <span className="text-emerald-400 flex items-center gap-1">
          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
          </svg>
          Copied
        </span>
      ) : (
        <>
          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
            <path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1" />
          </svg>
          {label}
        </>
      )}
    </button>
  );
}

function ExternalLink({ href, label }: { href: string; label: string }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="text-sky-400 hover:text-sky-300 transition-colors flex items-center gap-1 text-sm"
    >
      {label}
      <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
      </svg>
    </a>
  );
}

export function ExecutionResult({ status, airflowRunId, threadId, finalYaml, nodeOutputs, nodes, onReset }: Props) {
  const [yamlOpen, setYamlOpen] = useState(true);

  const rejected = status === "rejected";
  const success = !rejected && status !== "error";

  return (
    <div className="w-full space-y-8">

      {/* ── Status banner ── */}
      <div className="flex items-start gap-5">
        {/* Icon */}
        <div className="flex-shrink-0">
          {success ? (
            <div className="w-14 h-14 rounded-full bg-emerald-500/10 border-2 border-emerald-500 flex items-center justify-center">
              <svg className="w-7 h-7 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
              </svg>
            </div>
          ) : (
            <div className="w-14 h-14 rounded-full bg-slate-800 border-2 border-slate-600 flex items-center justify-center">
              <svg className="w-7 h-7 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636" />
              </svg>
            </div>
          )}
        </div>

        {/* Title + meta */}
        <div className="flex-1 min-w-0 pt-1">
          <h2 className={`text-xl font-bold ${success ? "text-white" : "text-slate-400"}`}>
            {success ? "Remediation Dispatched" : "Plan Rejected"}
          </h2>
          <p className="text-sm text-slate-400 mt-0.5">
            {success
              ? "Execution plan approved and sent to Airflow."
              : "The plan was rejected — no changes were made."}
          </p>

          {success && (
            <div className="mt-3 grid grid-cols-1 gap-1.5 text-xs">
              <div className="flex items-center gap-2">
                <span className="text-slate-500 w-24">Airflow Run</span>
                <span className="text-slate-200 font-mono truncate">{airflowRunId || "—"}</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-slate-500 w-24">Thread ID</span>
                <span className="text-slate-400 font-mono truncate text-xs">{threadId}</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-slate-500 w-24">Status</span>
                <span className="text-emerald-400 font-semibold">{status}</span>
              </div>
            </div>
          )}

          {success && (
            <div className="flex items-center gap-4 mt-4">
              <ExternalLink href="http://localhost:8080" label="Open Airflow" />
              <span className="text-slate-700">·</span>
              <ExternalLink href="http://localhost:3001" label="Open Grafana" />
            </div>
          )}
        </div>
      </div>

      {/* ── Final YAML sent to Airflow ── */}
      {finalYaml && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden">
          <button
            onClick={() => setYamlOpen(!yamlOpen)}
            className="w-full flex items-center justify-between px-4 py-3 border-b border-slate-800/60 bg-slate-900 hover:bg-slate-800/60 transition-colors"
          >
            <div className="flex items-center gap-2">
              <svg className={`w-3.5 h-3.5 text-slate-500 transition-transform ${yamlOpen ? "rotate-90" : ""}`} fill="currentColor" viewBox="0 0 20 20">
                <path d="M6 6l8 4-8 4V6z" />
              </svg>
              <span className="text-xs font-semibold text-slate-300 uppercase tracking-widest">
                Execution Plan Sent to Airflow
              </span>
              <span className="text-xs text-slate-500">(with operator-supplied parameters merged)</span>
            </div>
            <CopyButton text={finalYaml} label="Copy YAML" />
          </button>
          {yamlOpen && (
            <pre className="px-4 py-4 text-xs font-mono text-slate-300 overflow-auto max-h-96 leading-relaxed">
              {finalYaml}
            </pre>
          )}
        </div>
      )}

      {/* ── Agent run history ── */}
      {Object.keys(nodeOutputs).length > 0 && (
        <div>
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-widest mb-4">
            Agent Run History
          </p>
          <AgentOutputFeed nodes={nodes} nodeOutputs={nodeOutputs} />
        </div>
      )}

      {/* ── Actions ── */}
      <button
        onClick={onReset}
        className="px-6 py-2.5 rounded-xl text-sm font-semibold
          bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700
          transition-colors focus:outline-none"
      >
        Start New Incident
      </button>
    </div>
  );
}
