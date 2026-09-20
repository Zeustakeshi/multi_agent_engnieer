import { useState, useCallback } from "react";
import RequestForm from "./components/RequestForm";
import AgentTracker from "./components/AgentTracker";
import PlanReview from "./components/PlanReview";
import Preview from "./components/Preview";
import { useSSE } from "./hooks/useSSE";

export interface PipelineEvent {
  agent?: string;
  status: string;
  plan?: Plan;
  files?: Record<string, string>;
  qa_result?: QAResult;
  error?: string;
  awaiting_review?: boolean;
  run_id?: string;
}

export interface Plan {
  pages?: Array<{ name: string; route: string; components?: string[] }>;
  endpoints?: Array<{ path: string; method: string; purpose?: string }>;
  schema?: {
    tables?: Array<{
      name: string;
      columns?: Array<{ name: string; type: string }>;
    }>;
  };
}

export interface QAResult {
  build_success?: boolean;
  screenshot_path?: string;
  build_output?: string;
  error?: string;
}

export default function App() {
  const [runId, setRunId] = useState<string | null>(null);
  const [events, setEvents] = useState<PipelineEvent>({ status: "idle" });
  const [modifications, setModifications] = useState("");

  const agentOrder = ["planner", "database", "backend", "frontend", "qa"];

  // Stable callback — useSSE depends on this identity
  const handleEvent = useCallback((event: PipelineEvent) => {
    setEvents((prev) => ({ ...prev, ...event }));
  }, []);

  // Connect SSE when runId is set
  useSSE(runId, handleEvent);

  return (
    <div className="min-h-screen bg-white text-zinc-900">
      {/* Header */}
      <header className="border-b border-zinc-200 px-6 py-4">
        <h1 className="text-xl font-semibold">Multi-Agent Web Generator</h1>
        <p className="text-sm text-zinc-500">
          AI-powered full-stack website generation
        </p>
      </header>

      {/* Main grid: 2 columns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 p-6">
        {/* Left column */}
        <div className="space-y-6">
          <RequestForm onRunStarted={setRunId} />
          <AgentTracker agents={agentOrder} currentEvent={events} />
        </div>

        {/* Right column */}
        <div className="space-y-6">
          {/* PlanReview: shown when awaiting_review */}
          {events.awaiting_review && events.plan && (
            <PlanReview
              plan={events.plan}
              runId={runId!}
              modifications={modifications}
              onModificationsChange={setModifications}
              onApproved={() => {
                setEvents((prev) => ({ ...prev, awaiting_review: false }));
              }}
            />
          )}
          <Preview qaResult={events.qa_result} />
        </div>
      </div>
    </div>
  );
}
