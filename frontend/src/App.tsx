import { useCallback, useReducer, useRef } from "react";
import { triggerStream, resumeStream } from "./api/stream";
import { AlertForm } from "./components/AlertForm";
import { ProgressTracker } from "./components/ProgressTracker";
import { HumanGate } from "./components/HumanGate";
import { ExecutionResult } from "./components/ExecutionResult";
import { AgentOutputFeed } from "./components/AgentOutputFeed";
import {
  AppPhase,
  NodeState,
  NodeName,
  NodeOutput,
  NodeOutputMap,
  SSEEvent,
  buildInitialNodes,
  HumanGateData,
} from "./types";

// ── Reducer ──────────────────────────────────────────────────────────────────

type Action =
  | { type: "START"; threadId: string }
  | { type: "NODE_START"; node: NodeName }
  | { type: "NODE_COMPLETE"; node: NodeName; status: string; attempts: number; output: NodeOutput }
  | { type: "HUMAN_GATE"; gate: HumanGateData; nodes: NodeState[]; nodeOutputs: NodeOutputMap }
  | { type: "RESUMING"; threadId: string; nodes: NodeState[]; nodeOutputs: NodeOutputMap }
  | { type: "FEEDBACK_RESUMING"; threadId: string; nodes: NodeState[]; nodeOutputs: NodeOutputMap }
  | { type: "COMPLETE"; status: string; airflowRunId: string }
  | { type: "ERROR"; message: string }
  | { type: "RESET" };

function updateNode(nodes: NodeState[], name: NodeName, patch: Partial<NodeState>): NodeState[] {
  return nodes.map((n) => (n.name === name ? { ...n, ...patch } : n));
}

function reducer(state: AppPhase, action: Action): AppPhase {
  switch (action.type) {
    case "START":
      return {
        phase: "processing",
        threadId: action.threadId,
        nodes: buildInitialNodes(),
        nodeOutputs: {},
        finalYaml: "",
      };

    case "NODE_START": {
      if (state.phase !== "processing" && state.phase !== "resuming") return state;
      const nodes = updateNode(state.nodes, action.node, { status: "active" });
      return { ...state, nodes };
    }

    case "NODE_COMPLETE": {
      if (state.phase !== "processing" && state.phase !== "resuming") return state;
      const status =
        action.status.includes("failed") && action.attempts >= 3
          ? "error"
          : action.status.includes("failed")
          ? "retrying"
          : "complete";
      const nodes = updateNode(state.nodes, action.node, {
        status,
        correctionAttempts: action.attempts,
      });
      const nodeOutputs: NodeOutputMap = { ...state.nodeOutputs, [action.node]: action.output };
      // Extract finalYaml from the node that produces it
      let finalYaml = state.finalYaml;
      if (action.node === "dag_generator" && action.output.yaml) {
        finalYaml = action.output.yaml;
      }
      if (action.node === "execute_and_reflect" && action.output.final_yaml) {
        finalYaml = action.output.final_yaml;
      }
      return { ...state, nodes, nodeOutputs, finalYaml };
    }

    case "HUMAN_GATE":
      return {
        phase: "human_gate",
        threadId: action.gate.thread_id,
        nodes: action.nodes,
        gate: action.gate,
        nodeOutputs: action.nodeOutputs,
      };

    case "RESUMING":
      return {
        phase: "resuming",
        threadId: action.threadId,
        nodes: action.nodes,
        nodeOutputs: action.nodeOutputs,
        finalYaml: "",
      };

    case "FEEDBACK_RESUMING":
      // Reset dag_generator to pending so it visually re-runs
      return {
        phase: "resuming",
        threadId: action.threadId,
        nodes: action.nodes.map((n) =>
          n.name === "dag_generator" ? { ...n, status: "pending", correctionAttempts: 0 } : n
        ),
        nodeOutputs: action.nodeOutputs,
        finalYaml: "",
      };

    case "COMPLETE":
      if (state.phase !== "processing" && state.phase !== "resuming") return state;
      return {
        phase: "complete",
        threadId: state.threadId,
        status: action.status,
        airflowRunId: action.airflowRunId,
        nodeOutputs: state.nodeOutputs,
        finalYaml: state.finalYaml,
      };

    case "ERROR":
      return { phase: "error", message: action.message };

    case "RESET":
      return { phase: "idle" };

    default:
      return state;
  }
}

// ── App ───────────────────────────────────────────────────────────────────────

export default function App() {
  const [state, dispatch] = useReducer(reducer, { phase: "idle" });
  const abortRef = useRef<AbortController | null>(null);
  const nodesRef = useRef<NodeState[]>([]);
  const nodeOutputsRef = useRef<NodeOutputMap>({});

  const handleEvent = useCallback((e: SSEEvent) => {
    switch (e.event) {
      case "started":
        dispatch({ type: "START", threadId: e.thread_id });
        nodesRef.current = buildInitialNodes();
        nodeOutputsRef.current = {};
        break;

      case "node_start":
        dispatch({ type: "NODE_START", node: e.node });
        break;

      case "node_complete": {
        const attempts = e.correction_attempts ?? 0;
        const output = e.output ?? {};
        dispatch({ type: "NODE_COMPLETE", node: e.node, status: e.status, attempts, output });
        nodesRef.current = nodesRef.current.map((n) =>
          n.name === e.node
            ? { ...n, status: e.status.includes("failed") ? "retrying" : "complete", correctionAttempts: attempts }
            : n
        );
        nodeOutputsRef.current = { ...nodeOutputsRef.current, [e.node]: output };
        break;
      }

      case "human_gate":
        dispatch({
          type: "HUMAN_GATE",
          gate: e,
          nodes: nodesRef.current,
          nodeOutputs: nodeOutputsRef.current,
        });
        break;

      case "resuming":
        break;

      case "complete":
        dispatch({ type: "COMPLETE", status: e.status, airflowRunId: e.airflow_run_id });
        break;

      case "error":
        dispatch({ type: "ERROR", message: e.message });
        break;
    }
  }, []);

  const handleSubmit = useCallback(
    async (alertText: string) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      dispatch({ type: "START", threadId: "…" });
      try {
        await triggerStream(alertText, handleEvent, ctrl.signal);
      } catch (err: unknown) {
        if (err instanceof Error && err.name !== "AbortError") {
          dispatch({ type: "ERROR", message: err.message });
        }
      }
    },
    [handleEvent]
  );

  const handleApprove = useCallback(
    async (paramValues: Record<string, string>) => {
      if (state.phase !== "human_gate") return;
      const { threadId, nodes, nodeOutputs } = state;
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      dispatch({ type: "RESUMING", threadId, nodes, nodeOutputs });
      nodesRef.current = nodes;
      nodeOutputsRef.current = nodeOutputs;
      try {
        await resumeStream(threadId, true, paramValues, handleEvent, ctrl.signal);
      } catch (err: unknown) {
        if (err instanceof Error && err.name !== "AbortError") {
          dispatch({ type: "ERROR", message: err.message });
        }
      }
    },
    [state, handleEvent]
  );

  const handleReject = useCallback(async () => {
    if (state.phase !== "human_gate") return;
    const { threadId } = state;
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      await resumeStream(threadId, false, {}, handleEvent, ctrl.signal);
    } catch (err: unknown) {
      if (err instanceof Error && err.name !== "AbortError") {
        dispatch({ type: "ERROR", message: err.message });
      }
    }
  }, [state, handleEvent]);

  const handleRequestChanges = useCallback(
    async (feedback: string) => {
      if (state.phase !== "human_gate") return;
      const { threadId, nodes, nodeOutputs } = state;
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      dispatch({ type: "FEEDBACK_RESUMING", threadId, nodes, nodeOutputs });
      nodesRef.current = nodes.map((n) =>
        n.name === "dag_generator" ? { ...n, status: "pending", correctionAttempts: 0 } : n
      );
      nodeOutputsRef.current = nodeOutputs;
      try {
        await resumeStream(threadId, false, {}, handleEvent, ctrl.signal, feedback);
      } catch (err: unknown) {
        if (err instanceof Error && err.name !== "AbortError") {
          dispatch({ type: "ERROR", message: err.message });
        }
      }
    },
    [state, handleEvent]
  );

  const reset = useCallback(() => {
    abortRef.current?.abort();
    dispatch({ type: "RESET" });
  }, []);

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-800/60 px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-sky-500 flex items-center justify-center text-white text-sm font-bold">
              SRE
            </div>
            <span className="font-semibold text-white">Agentic Remediation</span>
          </div>
          <nav className="flex items-center gap-5 text-xs text-slate-500">
            <a href="http://localhost:8080" target="_blank" rel="noreferrer" className="hover:text-slate-300 transition-colors">Airflow</a>
            <a href="http://localhost:3001" target="_blank" rel="noreferrer" className="hover:text-slate-300 transition-colors">Grafana</a>
            <a href="http://localhost:9091" target="_blank" rel="noreferrer" className="hover:text-slate-300 transition-colors">Prometheus</a>
            <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="hover:text-slate-300 transition-colors">API Docs</a>
          </nav>
        </div>
      </header>

      {/* Main */}
      <main className="flex-1 flex">
        <div className="max-w-6xl w-full mx-auto px-6 py-10 flex gap-10">

          {/* Left: primary content */}
          <div className="flex-1 min-w-0">

            {/* IDLE */}
            {state.phase === "idle" && (
              <div className="flex items-start justify-center pt-8">
                <AlertForm onSubmit={handleSubmit} loading={false} />
              </div>
            )}

            {/* PROCESSING / RESUMING */}
            {(state.phase === "processing" || state.phase === "resuming") && (
              <div className="space-y-6">
                <div className="flex items-center justify-between">
                  <p className="text-sm text-slate-400">
                    {state.phase === "resuming" ? "Executing approved plan…" : "Analyzing incident…"}
                  </p>
                  <button onClick={reset} className="text-xs text-slate-600 hover:text-slate-400 transition-colors">
                    Cancel
                  </button>
                </div>

                {/* Mobile-only tracker */}
                <div className="lg:hidden">
                  <ProgressTracker nodes={state.nodes} />
                </div>

                {/* Agent output feed */}
                <AgentOutputFeed nodes={state.nodes} nodeOutputs={state.nodeOutputs} />
              </div>
            )}

            {/* HUMAN GATE */}
            {state.phase === "human_gate" && (
              <div className="space-y-8">
                <HumanGate
                  data={state.gate}
                  onApprove={handleApprove}
                  onReject={handleReject}
                  onRequestChanges={handleRequestChanges}
                  submitting={false}
                />
                {/* Agent analysis below gate form */}
                {Object.keys(state.nodeOutputs).length > 0 && (
                  <div>
                    <p className="text-xs font-semibold text-slate-500 uppercase tracking-widest mb-4">
                      Agent Analysis
                    </p>
                    <AgentOutputFeed nodes={state.nodes} nodeOutputs={state.nodeOutputs} />
                  </div>
                )}
              </div>
            )}

            {/* COMPLETE */}
            {state.phase === "complete" && (
              <ExecutionResult
                status={state.status}
                airflowRunId={state.airflowRunId}
                threadId={state.threadId}
                finalYaml={state.finalYaml}
                nodeOutputs={state.nodeOutputs}
                nodes={buildInitialNodes().map(n => ({
                  ...n,
                  status: state.nodeOutputs[n.name] ? "complete" : "pending",
                }))}
                onReset={reset}
              />
            )}

            {/* ERROR */}
            {state.phase === "error" && (
              <div className="w-full max-w-2xl">
                <div className="bg-red-950/40 border border-red-500/30 rounded-xl p-6 space-y-4">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-full bg-red-500/20 flex items-center justify-center flex-shrink-0">
                      <svg className="w-4 h-4 text-red-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v4m0 4h.01" />
                        <path strokeLinecap="round" strokeLinejoin="round" d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
                      </svg>
                    </div>
                    <h3 className="text-red-300 font-semibold">Agent Error</h3>
                  </div>
                  <pre className="text-red-400/80 text-xs font-mono whitespace-pre-wrap break-words">
                    {state.message}
                  </pre>
                  <button onClick={reset} className="text-sm px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition-colors">
                    ← Try Again
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Right: pipeline tracker (visible during processing/resuming/gate) */}
          {(state.phase === "processing" || state.phase === "resuming" || state.phase === "human_gate") && (
            <aside className="hidden lg:block w-64 shrink-0 pt-1">
              <ProgressTracker
                nodes={state.nodes}
              />
            </aside>
          )}
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-800/60 px-6 py-3">
        <div className="max-w-6xl mx-auto flex items-center justify-between text-xs text-slate-600">
          <span>SRE Agentic Remediation · FastAPI + LangGraph + OpenAI</span>
          {state.phase !== "idle" && (
            <button onClick={reset} className="hover:text-slate-400 transition-colors">Reset</button>
          )}
        </div>
      </footer>
    </div>
  );
}
