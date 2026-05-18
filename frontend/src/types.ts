export type NodeName =
  | "triage_research"
  | "rationalizer"
  | "operator_matcher"
  | "dag_generator"
  | "human_gate"
  | "execute_and_reflect";

export type NodeStatus = "pending" | "active" | "complete" | "error" | "retrying";

export interface NodeState {
  name: NodeName;
  status: NodeStatus;
  correctionAttempts: number;
}

export interface MissingParameter {
  target_step: string;
  field_name: string;
  prompt_message: string;
}

export interface SuggestedParameter {
  target_step: string;
  field_name: string;
  suggested_value: string;
  prompt_message: string;
  reasoning: string;
}

export interface HumanGateData {
  thread_id: string;
  final_yaml: string;
  is_destructive: boolean;
  missing_parameters: MissingParameter[];
  suggested_parameters: SuggestedParameter[];
}

// Output payload carried by each node_complete event
export interface NodeOutput {
  // triage_research
  severity?: string;
  service?: string;
  hostname?: string;
  alert_type?: string;
  impacted?: string[];
  error_message?: string;
  articles_found?: number;
  articles?: string[];
  // rationalizer
  rationale?: string;
  capabilities?: string[];
  // operator_matcher
  operators?: string[];
  patterns?: Array<{ name: string; alert_type: string; description: string; yaml: string }>;
  lessons?: Array<{ type: string; failure: string; fix: string }>;
  // dag_generator
  yaml?: string;
  is_destructive?: boolean;
  missing_count?: number;
  suggested_count?: number;
  validation_error?: string;
  // human_gate
  approved?: boolean;
  // execute_and_reflect
  airflow_run_id?: string;
  final_yaml?: string;
}

export type SSEEvent =
  | { event: "started"; thread_id: string }
  | { event: "node_start"; node: NodeName }
  | { event: "node_complete"; node: NodeName; status: string; correction_attempts: number; output: NodeOutput }
  | ({ event: "human_gate" } & HumanGateData)
  | { event: "resuming" }
  | { event: "complete"; status: string; airflow_run_id: string }
  | { event: "error"; message: string };

// ── App-level state machine ──────────────────────────────────────────────────

export type NodeOutputMap = Partial<Record<NodeName, NodeOutput>>;

export type AppPhase =
  | { phase: "idle" }
  | { phase: "processing"; threadId: string; nodes: NodeState[]; nodeOutputs: NodeOutputMap; finalYaml: string }
  | { phase: "human_gate"; threadId: string; nodes: NodeState[]; gate: HumanGateData; nodeOutputs: NodeOutputMap }
  | { phase: "resuming"; threadId: string; nodes: NodeState[]; nodeOutputs: NodeOutputMap; finalYaml: string }
  | { phase: "complete"; threadId: string; status: string; airflowRunId: string; nodeOutputs: NodeOutputMap; finalYaml: string }
  | { phase: "error"; message: string };

export const NODE_META: Record<NodeName, { label: string; description: string }> = {
  triage_research:    { label: "Triage & Research",   description: "Parsing alert · searching knowledge base" },
  rationalizer:       { label: "Rationalizing",        description: "Building SRE remediation strategy" },
  operator_matcher:   { label: "Operator Matching",    description: "Fetching operators, patterns & past lessons" },
  dag_generator:      { label: "DAG Generation",       description: "Compiling & validating execution plan" },
  human_gate:         { label: "Human Review",         description: "Awaiting operator approval" },
  execute_and_reflect:{ label: "Execute & Learn",      description: "Triggering Airflow · persisting lesson" },
};

export const NODE_ORDER: NodeName[] = [
  "triage_research",
  "rationalizer",
  "operator_matcher",
  "dag_generator",
  "human_gate",
  "execute_and_reflect",
];

export function buildInitialNodes(): NodeState[] {
  return NODE_ORDER.map((name) => ({ name, status: "pending", correctionAttempts: 0 }));
}
