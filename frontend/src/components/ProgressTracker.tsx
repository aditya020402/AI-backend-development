import { NodeState, NODE_META, NodeStatus } from "../types";

interface Props {
  nodes: NodeState[];
}

function StatusIcon({ status }: { status: NodeStatus }) {
  if (status === "complete")
    return (
      <div className="w-8 h-8 rounded-full bg-emerald-500/20 border border-emerald-500 flex items-center justify-center flex-shrink-0">
        <svg className="w-4 h-4 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
        </svg>
      </div>
    );

  if (status === "active")
    return (
      <div className="w-8 h-8 rounded-full bg-sky-500/20 border border-sky-400 flex items-center justify-center flex-shrink-0 animate-pulse">
        <div className="w-2.5 h-2.5 rounded-full bg-sky-400" />
      </div>
    );

  if (status === "retrying")
    return (
      <div className="w-8 h-8 rounded-full bg-amber-500/20 border border-amber-400 flex items-center justify-center flex-shrink-0 animate-pulse">
        <svg className="w-4 h-4 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582M20 20v-5h-.581M4.582 9A7.5 7.5 0 0120 15m-.582-5A7.5 7.5 0 014 9" />
        </svg>
      </div>
    );

  if (status === "error")
    return (
      <div className="w-8 h-8 rounded-full bg-red-500/20 border border-red-500 flex items-center justify-center flex-shrink-0">
        <svg className="w-4 h-4 text-red-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </div>
    );

  // pending
  return (
    <div className="w-8 h-8 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center flex-shrink-0">
      <div className="w-2 h-2 rounded-full bg-slate-600" />
    </div>
  );
}

export function ProgressTracker({ nodes }: Props) {
  return (
    <div className="w-full max-w-2xl mx-auto">
      <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-widest mb-6">
        Pipeline Progress
      </h2>

      <div className="space-y-1">
        {nodes.map((node, i) => {
          const meta = NODE_META[node.name];
          const isLast = i === nodes.length - 1;
          const dim = node.status === "pending";

          return (
            <div key={node.name} className="flex gap-4">
              {/* Spine */}
              <div className="flex flex-col items-center">
                <StatusIcon status={node.status} />
                {!isLast && (
                  <div
                    className={`w-px flex-1 mt-1 mb-1 transition-colors duration-700 ${
                      node.status === "complete" ? "bg-emerald-500/40" : "bg-slate-800"
                    }`}
                    style={{ minHeight: "24px" }}
                  />
                )}
              </div>

              {/* Label */}
              <div className={`pb-6 transition-opacity duration-300 ${dim ? "opacity-40" : "opacity-100"}`}>
                <div className="flex items-center gap-2 mt-1">
                  <span
                    className={`text-sm font-semibold ${
                      node.status === "complete"
                        ? "text-emerald-400"
                        : node.status === "active" || node.status === "retrying"
                        ? "text-sky-300"
                        : "text-slate-300"
                    }`}
                  >
                    {meta.label}
                  </span>

                  {node.status === "retrying" && node.correctionAttempts > 0 && (
                    <span className="text-xs font-mono bg-amber-500/10 border border-amber-500/30 text-amber-400 px-2 py-0.5 rounded-full">
                      retry {node.correctionAttempts}
                    </span>
                  )}

                  {node.status === "active" && (
                    <span className="text-xs text-slate-500 animate-pulse">running…</span>
                  )}
                </div>
                <p className="text-xs text-slate-500 mt-0.5">{meta.description}</p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
