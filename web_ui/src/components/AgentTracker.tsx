import { Check, X, Clock, Loader2, Circle } from "lucide-react";
import type { PipelineEvent } from "../App";

interface Props {
  agents: string[];
  currentEvent: PipelineEvent;
  generatedFiles?: Record<string, string>;
}

function AgentStep({
  name,
  status,
}: {
  name: string;
  status:
    "pending" | "running" | "passed" | "failed" | "awaiting_review" | "skipped";
}) {
  const labels: Record<string, string> = {
    planner: "Planner",
    database: "Database",
    backend: "Backend",
    frontend: "Frontend",
    qa: "QA",
  };

  return (
    <div className="flex items-center gap-3 py-2">
      {/* Status icon */}
      <div className="w-6 h-6 flex items-center justify-center">
        {status === "pending" && <Circle className="w-5 h-5 text-zinc-300" />}
        {status === "running" && (
          <Loader2 className="w-5 h-5 text-blue-600 animate-spin" />
        )}
        {status === "passed" && <Check className="w-5 h-5 text-green-600" />}
        {status === "failed" && <X className="w-5 h-5 text-red-600" />}
        {status === "awaiting_review" && (
          <Clock className="w-5 h-5 text-amber-500" />
        )}
        {status === "skipped" && <Circle className="w-5 h-5 text-zinc-400" />}
      </div>

      {/* Label and status text */}
      <div className="flex-1">
        <span
          className={`text-sm font-medium ${
            status === "pending"
              ? "text-zinc-400"
              : status === "failed"
                ? "text-red-600"
                : status === "awaiting_review"
                  ? "text-amber-600"
                  : "text-zinc-900"
          }`}
        >
          {labels[name] || name}
        </span>
        <span className="text-xs text-zinc-400 ml-2">
          {status === "pending" && "Pending"}
          {status === "running" && "Running…"}
          {status === "passed" && "Passed"}
          {status === "failed" && "Failed"}
          {status === "awaiting_review" && "Awaiting Review"}
          {status === "skipped" && "Skipped"}
        </span>
      </div>
    </div>
  );
}

function getAgentStatus(
  agent: string,
  event: PipelineEvent,
): "pending" | "running" | "passed" | "failed" | "awaiting_review" | "skipped" {
  const saved = event.agent_status?.[agent];
  if (saved === "failed") return "failed";
  if (saved === "passed") return "passed";
  if (event.status === "failed" && agent !== event.agent) return "skipped";
  if (event.status === "cancelled") return "skipped";
  // Trang mẫu không chạy agent nào nên không có agent_status
  if (event.status === "completed") return event.agent_status ? "passed" : "skipped";

  const agentOrder = ["planner", "database", "backend", "frontend", "qa"];
  const idx = agentOrder.indexOf(agent);

  if (event.status === "awaiting_review" && agent === "planner") {
    return "awaiting_review";
  }

  if (event.agent === agent && ["running", "approved"].includes(event.status)) {
    return "running";
  }

  if (event.agent && agentOrder.indexOf(event.agent) > idx) {
    return "passed";
  }

  if (event.agent === agent && event.status === "completed") {
    return "passed";
  }

  return "pending";
}

export default function AgentTracker({ agents, currentEvent, generatedFiles }: Props) {
  const fileCount = generatedFiles ? Object.keys(generatedFiles).length : 0;

  return (
    <section className="bg-white border border-zinc-200 rounded-lg p-6">
      <h2 className="text-base font-semibold mb-4">Pipeline Progress</h2>

      <div className="space-y-1">
        {agents.map((agent) => (
          <AgentStep
            key={agent}
            name={agent}
            status={getAgentStatus(agent, currentEvent)}
          />
        ))}
      </div>

      {currentEvent.agent === "frontend" && fileCount > 0 && (
        <p className="mt-2 text-xs text-zinc-500">
          {fileCount} file{fileCount !== 1 ? "s" : ""} generated…
        </p>
      )}

      {currentEvent.message && ["running", "approved"].includes(currentEvent.status) && (
        <p className="mt-3 text-sm text-blue-700">{currentEvent.message}</p>
      )}

      {currentEvent.error && (
        <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-md">
          <p className="text-sm text-red-700 font-medium">Error</p>
          <p className="text-sm text-red-600 mt-1">{currentEvent.error}</p>
        </div>
      )}
    </section>
  );
}
