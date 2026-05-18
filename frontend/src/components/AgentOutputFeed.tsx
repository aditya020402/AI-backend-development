import { useState } from "react";
import { NodeName, NodeOutput, NodeOutputMap, NodeState, NODE_META, NODE_ORDER } from "../types";

interface Props {
  nodes: NodeState[];
  nodeOutputs: NodeOutputMap;
}

// ── Severity badge ────────────────────────────────────────────────────────────

const SEVERITY_COLORS: Record<string, string> = {
  critical: "bg-red-500/15 text-red-400 border-red-500/30",
  high:     "bg-orange-500/15 text-orange-400 border-orange-500/30",
  medium:   "bg-yellow-500/15 text-yellow-400 border-yellow-500/30",
  low:      "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
};

function Badge({ label, color }: { label: string; color: string }) {
  return (
    <span className={`inline-flex text-xs font-semibold px-2 py-0.5 rounded-full border ${color}`}>
      {label}
    </span>
  );
}

function Chip({ label }: { label: string }) {
  return (
    <span className="inline-flex text-xs px-2 py-0.5 rounded-md bg-slate-800 border border-slate-700 text-slate-300 font-mono">
      {label}
    </span>
  );
}

// ── Per-node output renderers ─────────────────────────────────────────────────

function TriageOutput({ out }: { out: NodeOutput }) {
  const sevColor = SEVERITY_COLORS[out.severity ?? ""] ?? "bg-slate-800 text-slate-400 border-slate-700";
  const [articlesOpen, setArticlesOpen] = useState(false);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge label={(out.severity ?? "unknown").toUpperCase()} color={sevColor} />
        {out.alert_type && <Badge label={out.alert_type} color="bg-sky-500/10 text-sky-400 border-sky-500/30" />}
      </div>
      <div className="grid grid-cols-2 gap-x-6 gap-y-1 text-xs">
        {out.service && out.service !== "unknown" && (
          <KV label="Service" value={out.service} />
        )}
        {out.hostname && out.hostname !== "unknown" && (
          <KV label="Host" value={out.hostname} />
        )}
      </div>
      {out.error_message && (
        <p className="text-xs text-slate-400 italic leading-relaxed border-l-2 border-slate-700 pl-3">
          {out.error_message}
        </p>
      )}
      {out.impacted && out.impacted.length > 0 && (
        <div>
          <p className="text-xs text-slate-500 mb-1">Impacted systems</p>
          <div className="flex flex-wrap gap-1">
            {out.impacted.map((s) => <Chip key={s} label={s} />)}
          </div>
        </div>
      )}
      {/* KB articles with expandable list */}
      {(out.articles_found ?? 0) > 0 && (
        <div>
          <button
            onClick={() => setArticlesOpen(!articlesOpen)}
            className="flex items-center gap-1.5 text-xs text-sky-500 hover:text-sky-400 transition-colors"
          >
            <svg className={`w-3 h-3 transition-transform ${articlesOpen ? "rotate-90" : ""}`} fill="currentColor" viewBox="0 0 20 20">
              <path d="M6 6l8 4-8 4V6z" />
            </svg>
            <span>
              <span className="font-semibold">{out.articles_found}</span> KB{" "}
              {out.articles_found === 1 ? "article" : "articles"} retrieved
            </span>
          </button>
          {articlesOpen && out.articles && out.articles.length > 0 && (
            <ul className="mt-2 space-y-1">
              {out.articles.map((title, i) => (
                <li key={i} className="flex items-start gap-2 text-xs text-slate-300">
                  <svg className="w-3 h-3 text-sky-500 flex-shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20">
                    <path d="M9 4.804A7.968 7.968 0 005.5 4c-1.255 0-2.443.29-3.5.804v10A7.969 7.969 0 015.5 14c1.669 0 3.218.51 4.5 1.385A7.962 7.962 0 0114.5 14c1.255 0 2.443.29 3.5.804v-10A7.968 7.968 0 0014.5 4c-1.255 0-2.443.29-3.5.804V12a1 1 0 11-2 0V4.804z" />
                  </svg>
                  <span>{title}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

function RationalizerOutput({ out }: { out: NodeOutput }) {
  const rationale = out.rationale ?? "";
  return (
    <div className="space-y-3">
      <div className="max-h-96 overflow-y-auto pr-1 scrollbar-thin">
        <p className="text-xs text-slate-300 leading-relaxed whitespace-pre-wrap">{rationale}</p>
      </div>
      {out.capabilities && out.capabilities.length > 0 && (
        <div>
          <p className="text-xs text-slate-500 mb-1.5">Required capabilities</p>
          <div className="flex flex-wrap gap-1">
            {out.capabilities.map((c) => <Chip key={c} label={c} />)}
          </div>
        </div>
      )}
    </div>
  );
}

function MatcherOutput({ out }: { out: NodeOutput }) {
  const [expandedPattern, setExpandedPattern] = useState<number | null>(null);
  const [expandedLesson, setExpandedLesson] = useState<number | null>(null);

  return (
    <div className="space-y-4">
      {/* Operator chips */}
      {out.operators && out.operators.length > 0 && (
        <div>
          <p className="text-xs text-slate-500 mb-1.5">
            <span className="text-white font-semibold">{out.operators.length}</span> operators retrieved
          </p>
          <div className="flex flex-wrap gap-1">
            {out.operators.map((op) => <Chip key={op} label={op} />)}
          </div>
        </div>
      )}

      {/* Reference patterns */}
      {out.patterns && out.patterns.length > 0 && (
        <div>
          <p className="text-xs text-slate-500 mb-2">
            <span className="text-sky-400 font-semibold">{out.patterns.length}</span> reference{" "}
            {out.patterns.length === 1 ? "pattern" : "patterns"} retrieved from history
          </p>
          <div className="space-y-2">
            {out.patterns.map((p, i) => (
              <div key={i} className="rounded-lg border border-sky-500/20 bg-sky-500/5 overflow-hidden">
                <button
                  onClick={() => setExpandedPattern(expandedPattern === i ? null : i)}
                  className="w-full flex items-center justify-between px-3 py-2 text-left hover:bg-sky-500/10 transition-colors"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <svg className="w-3 h-3 text-sky-400 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20">
                      <path d="M9 4.804A7.968 7.968 0 005.5 4c-1.255 0-2.443.29-3.5.804v10A7.969 7.969 0 015.5 14c1.669 0 3.218.51 4.5 1.385A7.962 7.962 0 0114.5 14c1.255 0 2.443.29 3.5.804v-10A7.968 7.968 0 0014.5 4c-1.255 0-2.443.29-3.5.804V12a1 1 0 11-2 0V4.804z" />
                    </svg>
                    <span className="text-xs font-semibold text-sky-300 truncate">{p.name}</span>
                    {p.alert_type && (
                      <span className="text-xs text-slate-500 flex-shrink-0">{p.alert_type}</span>
                    )}
                  </div>
                  <svg className={`w-3 h-3 text-slate-500 flex-shrink-0 ml-2 transition-transform ${expandedPattern === i ? "rotate-90" : ""}`} fill="currentColor" viewBox="0 0 20 20">
                    <path d="M6 6l8 4-8 4V6z" />
                  </svg>
                </button>
                {expandedPattern === i && (
                  <div className="px-3 pb-3 space-y-2">
                    {p.description && (
                      <p className="text-xs text-slate-400 italic">{p.description}</p>
                    )}
                    <pre className="text-xs font-mono text-slate-300 bg-slate-900 border border-slate-800 rounded p-2 overflow-auto max-h-48 leading-relaxed">
                      {p.yaml}
                    </pre>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Past lessons */}
      {out.lessons && out.lessons.length > 0 && (
        <div>
          <p className="text-xs text-slate-500 mb-2">
            <span className="text-amber-400 font-semibold">{out.lessons.length}</span>{" "}
            past {out.lessons.length === 1 ? "lesson" : "lessons"} applied
          </p>
          <div className="space-y-2">
            {out.lessons.map((l, i) => (
              <div key={i} className="rounded-lg border border-amber-500/20 bg-amber-500/5 overflow-hidden">
                <button
                  onClick={() => setExpandedLesson(expandedLesson === i ? null : i)}
                  className="w-full flex items-center justify-between px-3 py-2 text-left hover:bg-amber-500/10 transition-colors"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <svg className="w-3 h-3 text-amber-400 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
                    </svg>
                    <span className="text-xs font-semibold text-amber-300 truncate">
                      {l.type || "Past incident"}
                    </span>
                  </div>
                  <svg className={`w-3 h-3 text-slate-500 flex-shrink-0 ml-2 transition-transform ${expandedLesson === i ? "rotate-90" : ""}`} fill="currentColor" viewBox="0 0 20 20">
                    <path d="M6 6l8 4-8 4V6z" />
                  </svg>
                </button>
                {expandedLesson === i && (
                  <div className="px-3 pb-3 space-y-1.5">
                    <div>
                      <p className="text-xs text-slate-500">What failed</p>
                      <p className="text-xs text-slate-300">{l.failure}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Corrective action</p>
                      <p className="text-xs text-emerald-300">{l.fix}</p>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function DagOutput({ out }: { out: NodeOutput }) {
  const [yamlOpen, setYamlOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const copy = () => {
    if (!out.yaml) return;
    navigator.clipboard.writeText(out.yaml).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  if (out.validation_error) {
    return (
      <div className="space-y-1">
        <p className="text-xs text-amber-400 font-semibold">Validation failed — retrying</p>
        <p className="text-xs text-slate-500 font-mono">{out.validation_error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-4 text-xs text-slate-400">
        {out.is_destructive && (
          <Badge label="⚠ Destructive" color="bg-red-500/10 text-red-400 border-red-500/30" />
        )}
        {!out.is_destructive && (
          <Badge label="✓ Safe" color="bg-emerald-500/10 text-emerald-400 border-emerald-500/30" />
        )}
        {(out.missing_count ?? 0) > 0 && (
          <span><span className="text-red-400 font-semibold">{out.missing_count}</span> inputs required</span>
        )}
        {(out.suggested_count ?? 0) > 0 && (
          <span><span className="text-amber-400 font-semibold">{out.suggested_count}</span> AI-suggested values</span>
        )}
      </div>
      {out.yaml && (
        <div>
          <button
            onClick={() => setYamlOpen(!yamlOpen)}
            className="flex items-center gap-1.5 text-xs text-sky-500 hover:text-sky-400 transition-colors"
          >
            <svg className={`w-3 h-3 transition-transform ${yamlOpen ? "rotate-90" : ""}`} fill="currentColor" viewBox="0 0 20 20">
              <path d="M6 6l8 4-8 4V6z" />
            </svg>
            {yamlOpen ? "Hide" : "View"} generated YAML
          </button>
          {yamlOpen && (
            <div className="mt-2">
              <div className="flex justify-end mb-1">
                <button onClick={copy} className="text-xs text-slate-500 hover:text-slate-300 flex items-center gap-1 transition-colors">
                  {copied ? <span className="text-emerald-400">✓ Copied</span> : "Copy"}
                </button>
              </div>
              <pre className="bg-slate-900 border border-slate-800 rounded-lg p-3 text-xs font-mono text-slate-300 overflow-auto max-h-64 leading-relaxed">
                {out.yaml}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function HumanGateOutput({ out }: { out: NodeOutput }) {
  return (
    <div>
      {out.approved ? (
        <Badge label="✓ Approved" color="bg-emerald-500/10 text-emerald-400 border-emerald-500/30" />
      ) : (
        <Badge label="✗ Rejected" color="bg-slate-700 text-slate-400 border-slate-600" />
      )}
    </div>
  );
}

function ExecuteOutput({ out }: { out: NodeOutput }) {
  const [copied, setCopied] = useState(false);
  const [yamlOpen, setYamlOpen] = useState(false);
  const copy = () => {
    if (!out.final_yaml) return;
    navigator.clipboard.writeText(out.final_yaml).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };
  return (
    <div className="space-y-3">
      <KV label="Airflow Run ID" value={out.airflow_run_id ?? "—"} mono />
      {out.final_yaml && (
        <div>
          <button
            onClick={() => setYamlOpen(!yamlOpen)}
            className="flex items-center gap-1.5 text-xs text-sky-500 hover:text-sky-400 transition-colors"
          >
            <svg className={`w-3 h-3 transition-transform ${yamlOpen ? "rotate-90" : ""}`} fill="currentColor" viewBox="0 0 20 20">
              <path d="M6 6l8 4-8 4V6z" />
            </svg>
            {yamlOpen ? "Hide" : "View"} executed YAML (with merged parameters)
          </button>
          {yamlOpen && (
            <div className="mt-2">
              <div className="flex justify-end mb-1">
                <button onClick={copy} className="text-xs text-slate-500 hover:text-slate-300 flex items-center gap-1 transition-colors">
                  {copied ? <span className="text-emerald-400">✓ Copied</span> : "Copy"}
                </button>
              </div>
              <pre className="bg-slate-900 border border-slate-800 rounded-lg p-3 text-xs font-mono text-slate-300 overflow-auto max-h-72 leading-relaxed">
                {out.final_yaml}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function KV({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex items-baseline gap-2">
      <span className="text-slate-500 shrink-0">{label}</span>
      <span className={`text-slate-300 ${mono ? "font-mono" : ""} break-all`}>{value}</span>
    </div>
  );
}

// ── Node card ────────────────────────────────────────────────────────────────

function NodeCard({ name, output }: { name: NodeName; output: NodeOutput }) {
  const meta = NODE_META[name];
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden">
      {/* Card header */}
      <div className="flex items-center gap-3 px-4 py-3 border-b border-slate-800/60 bg-slate-900">
        <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 flex-shrink-0" />
        <span className="text-sm font-semibold text-emerald-400">{meta.label}</span>
      </div>
      {/* Card body */}
      <div className="px-4 py-3">
        <NodeOutputBody name={name} output={output} />
      </div>
    </div>
  );
}

function NodeOutputBody({ name, output }: { name: NodeName; output: NodeOutput }) {
  switch (name) {
    case "triage_research":    return <TriageOutput out={output} />;
    case "rationalizer":       return <RationalizerOutput out={output} />;
    case "operator_matcher":   return <MatcherOutput out={output} />;
    case "dag_generator":      return <DagOutput out={output} />;
    case "human_gate":         return <HumanGateOutput out={output} />;
    case "execute_and_reflect":return <ExecuteOutput out={output} />;
    default:                   return null;
  }
}

// ── Main export ───────────────────────────────────────────────────────────────

export function AgentOutputFeed({ nodes, nodeOutputs }: Props) {
  const completedNames = NODE_ORDER.filter((name) => {
    const nodeState = nodes.find((n) => n.name === name);
    return nodeState && nodeState.status !== "pending" && nodeState.status !== "active" && nodeOutputs[name];
  });

  if (completedNames.length === 0) return null;

  return (
    <div className="space-y-3">
      <p className="text-xs font-semibold text-slate-500 uppercase tracking-widest">
        Agent Outputs
      </p>
      {completedNames.map((name) => (
        <NodeCard key={name} name={name} output={nodeOutputs[name]!} />
      ))}
    </div>
  );
}
