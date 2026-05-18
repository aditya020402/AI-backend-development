import type { SSEEvent } from "../types";

async function readSSE(
  response: Response,
  onEvent: (e: SSEEvent) => void
): Promise<void> {
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      try {
        onEvent(JSON.parse(line.slice(6)) as SSEEvent);
      } catch {
        /* skip malformed chunk */
      }
    }
  }
}

export async function triggerStream(
  alertText: string,
  onEvent: (e: SSEEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch("/api/incidents/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ alert_text: alertText }),
    signal,
  });
  if (!res.ok) throw new Error(`Server error ${res.status}`);
  await readSSE(res, onEvent);
}

export async function resumeStream(
  threadId: string,
  approved: boolean,
  parameterValues: Record<string, string>,
  onEvent: (e: SSEEvent) => void,
  signal?: AbortSignal,
  feedback?: string
): Promise<void> {
  const body: Record<string, unknown> = { approved, parameter_values: parameterValues };
  if (feedback) body.feedback = feedback;
  const res = await fetch(`/api/incidents/${threadId}/resume/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok) throw new Error(`Server error ${res.status}`);
  await readSSE(res, onEvent);
}
