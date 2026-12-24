import { useState, useCallback, useEffect } from "react";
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
  preview_url?: string;
  error?: string;
  awaiting_review?: boolean;
  run_id?: string;
  event?: string;
  path?: string;
  message?: string;
  content?: string;
  agent_status?: Record<string, string>;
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

const LAST_RUN_KEY = "lastRunId";
const LAST_REQUEST_KEY = "lastRequest";

export default function App() {
  const [runId, setRunId] = useState<string | null>(() => {
    try { return localStorage.getItem(LAST_RUN_KEY); } catch { return null; }
  });
  const [events, setEvents] = useState<PipelineEvent>({ status: "idle" });
  // Tăng lên để theo dõi lại một run đã dừng rồi được chạy tiếp
  const [watchKey, setWatchKey] = useState(0);
  const [modifications, setModifications] = useState("");
  const [generatedFiles, setGeneratedFiles] = useState<Record<string, string>>({});
  const [lastRequest, setLastRequest] = useState<string>(() => {
    try { return localStorage.getItem(LAST_REQUEST_KEY) || ""; } catch { return ""; }
  });

  const agentOrder = ["planner", "database", "backend", "frontend", "qa"];

  const handleEvent = useCallback((event: PipelineEvent) => {
    setEvents((prev) => ({ ...prev, ...event }));

    // Handle incremental file_created events from SSE
    if (event.event === "file_created" && event.path && event.content !== undefined) {
      setGeneratedFiles((prev) => ({ ...prev, [event.path!]: event.content! }));
    }
  }, []);

  // Try to reconnect: if we have a runId, fetch its current state from backend
  // Also poll while pipeline is running to catch updates if SSE drops.
  useEffect(() => {
    if (!runId) return;
    let cancelled = false;
    const terminalReachedRef = { current: false };

    async function refresh() {
      try {
        const r = await fetch(`/api/runs/${runId}`);
        if (!r.ok) return;
        const state = await r.json();
        if (cancelled) return;
        if (state) {
          // Check terminal state from response
          if (state.status && ["completed", "failed", "cancelled"].includes(state.status)) {
            terminalReachedRef.current = true;
          }
          setEvents((prev) => ({
            ...prev,
            status: state.status,
            plan: state.plan,
            files: state.files,
            qa_result: state.qa_result,
            preview_url: state.preview_url,
            agent_status: state.agent_status,
            error: state.error ?? undefined,
            awaiting_review: state.status === "awaiting_review" ? true : (state.status === "running" ? prev.awaiting_review : false),
          }));
          if (state.files) {
            setGeneratedFiles(state.files);
          }
        }
      } catch {}
    }

    refresh();
    // Poll every 3s. Uses a ref-tracked terminal state to know when to stop.
    const interval = setInterval(() => {
      if (terminalReachedRef.current || cancelled) return;
      refresh();
    }, 3000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [runId, watchKey]);

  useSSE(runId, handleEvent, watchKey);

  const handleRunStarted = useCallback((id: string | null, request: string) => {
    setRunId(id);
    setLastRequest(request);
    setGeneratedFiles({});
    setEvents({ status: "running" });
    try {
      if (id) localStorage.setItem(LAST_RUN_KEY, id);
      if (request) localStorage.setItem(LAST_REQUEST_KEY, request);
    } catch {}
  }, []);

  // Sandbox E2B có thời hạn; chạy lại các file đã lưu trên sandbox mới.
  const handleRestartPreview = useCallback(async () => {
    // Run bị lỗi thì chạy tiếp từ agent lỗi, phần đã xong được giữ lại.
    const failed = events.status === "failed";
    const r = await fetch(`/api/runs/${runId}/${failed ? "continue" : "preview"}`, { method: "POST" });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || "Không chạy lại được");
    if (failed) {
      setEvents((prev) => ({
        ...prev, status: "running", error: undefined, qa_result: undefined, agent_status: data.agent_status,
      }));
      setWatchKey((k) => k + 1);
    } else {
      setEvents((prev) => ({ ...prev, ...data }));
    }
  }, [runId, events.status]);

  return (
    <div className="min-h-screen bg-white text-zinc-900">
      <header className="border-b border-zinc-200 px-6 py-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Multi-Agent Web Generator</h1>
          <p className="text-sm text-zinc-500">
            AI-powered full-stack website generation
          </p>
        </div>
        {runId && (
          <div className="text-xs text-zinc-500 text-right">
            <div className="flex items-center gap-2 justify-end">
              <span>Reconnected to run</span>
              <button
                onClick={() => {
                  // Force refresh state from backend
                  fetch(`/api/runs/${runId}`)
                    .then((r) => r.json())
                    .then((state) => {
                      if (state) {
                        setEvents((prev) => ({
                          ...prev,
                          status: state.status,
                          plan: state.plan,
                          files: state.files,
                          qa_result: state.qa_result,
                          preview_url: state.preview_url,
                          awaiting_review: state.status === "awaiting_review",
                        }));
                        if (state.files) setGeneratedFiles(state.files);
                      }
                    })
                    .catch(() => {});
                }}
                className="text-blue-600 hover:underline"
                title="Refresh state from backend"
              >
                ↻ Refresh
              </button>
            </div>
            <code className="text-[10px] text-zinc-400">{runId.slice(0, 8)}</code>
            {lastRequest && (
              <div className="mt-1 max-w-[200px] truncate" title={lastRequest}>
                "{lastRequest.slice(0, 40)}{lastRequest.length > 40 ? "…" : ""}"
              </div>
            )}
            <button
              onClick={() => {
                try {
                  localStorage.removeItem(LAST_RUN_KEY);
                  localStorage.removeItem(LAST_REQUEST_KEY);
                } catch {}
                setRunId(null);
                setEvents({ status: "idle" });
                setLastRequest("");
              }}
              className="mt-1 text-blue-600 hover:underline"
            >
              New run
            </button>
          </div>
        )}
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 p-6">
        <div className="space-y-6">
          <RequestForm onRunStarted={handleRunStarted} initialRequest={lastRequest} runStatus={events.status} />
          <AgentTracker agents={agentOrder} currentEvent={events} generatedFiles={generatedFiles} />
        </div>

        <div className="space-y-6">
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
          <Preview
              qaResult={events.qa_result}
              previewUrl={events.preview_url}
              status={events.status}
              error={events.error}
              agentStatus={events.agent_status}
              onRestart={handleRestartPreview}
            />
        </div>
      </div>
    </div>
  );
}
