import { ExternalLink, AlertCircle, Loader2, RefreshCw, WifiOff } from "lucide-react";
import type { QAResult } from "../App";
import { useEffect, useRef, useState } from "react";

interface Props {
  qaResult?: QAResult;
  previewUrl?: string | null;
  status?: string;
  agentStatus?: Record<string, string>;
  /** Set to true when SSE has been disconnected and reconnection attempts failed */
  sseDisconnected?: boolean;
}

type BuildStage = "idle" | "generating" | "building" | "serving" | "success" | "failed";

function inferBuildStage(
  status: string | undefined,
  qaResult: QAResult | undefined,
  agentStatus: Record<string, string> | undefined,
): BuildStage {
  if (status === "failed") return "failed";
  if (status === "cancelled") return "failed";
  if (qaResult?.build_success === false) return "failed";
  if (qaResult?.build_success === true) return "success";

  // Infer stage from agent status
  if (!agentStatus) return "idle";

  const agents = ["planner", "database", "backend", "frontend", "qa"];
  const passedCount = agents.filter((a) => agentStatus[a] === "passed").length;

  if (passedCount === 0) return "generating"; // Planner running or pending
  if (passedCount === 1) return "generating"; // Database done, backend running
  if (passedCount === 2) return "generating"; // Backend done, frontend running
  if (passedCount === 3) return "generating"; // Frontend done, QA/E2B running

  return "building"; // QA/E2B stage
}

function SkeletonScreen({ stage }: { stage: BuildStage }) {
  return (
    <div className="w-full h-full flex flex-col items-center justify-center gap-4 bg-zinc-50">
      {/* Animated browser chrome */}
      <div className="w-full max-w-xl bg-white rounded-xl shadow-sm border border-zinc-200 overflow-hidden">
        {/* Browser title bar */}
        <div className="flex items-center gap-2 px-4 py-3 bg-zinc-100 border-b border-zinc-200">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-red-400" />
            <div className="w-3 h-3 rounded-full bg-yellow-400" />
            <div className="w-3 h-3 rounded-full bg-green-400" />
          </div>
          <div className="flex-1 mx-4">
            <div className="h-5 rounded-md bg-zinc-200 animate-pulse" />
          </div>
          <RefreshCw className="w-4 h-4 text-zinc-400 animate-spin" />
        </div>

        {/* Page content skeleton */}
        <div className="p-6 space-y-6">
          {/* Header skeleton */}
          <div className="flex items-center justify-between">
            <div className="h-6 w-40 rounded bg-zinc-200 animate-pulse" />
            <div className="flex gap-2">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-4 w-16 rounded bg-zinc-100 animate-pulse" />
              ))}
            </div>
          </div>

          {/* Hero skeleton */}
          <div className="space-y-3 pt-2">
            <div className="h-8 w-3/4 rounded bg-zinc-200 animate-pulse" />
            <div className="h-4 w-full rounded bg-zinc-100 animate-pulse" />
            <div className="h-4 w-5/6 rounded bg-zinc-100 animate-pulse" />
          </div>

          {/* CTA button skeleton */}
          <div className="flex gap-3 pt-2">
            <div className="h-10 w-32 rounded-lg bg-blue-500/20 animate-pulse" />
            <div className="h-10 w-32 rounded-lg bg-zinc-200 animate-pulse" />
          </div>

          {/* Cards skeleton */}
          <div className="grid grid-cols-3 gap-4 pt-4">
            {[1, 2, 3].map((i) => (
              <div key={i} className="space-y-2 p-4 rounded-lg bg-zinc-50 border border-zinc-100">
                <div className="h-20 w-full rounded bg-zinc-200 animate-pulse" />
                <div className="h-3 w-3/4 rounded bg-zinc-200 animate-pulse" />
                <div className="h-2 w-1/2 rounded bg-zinc-100 animate-pulse" />
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Stage label */}
      <div className="text-sm text-zinc-500 flex items-center gap-2">
        <Loader2 className="w-4 h-4 animate-spin" />
        {stage === "generating" && "Generating code with AI agents…"}
        {stage === "building" && "Installing dependencies & building…"}
        {stage === "serving" && "Starting preview server…"}
        {stage === "idle" && "Waiting for pipeline to start…"}
      </div>

      {/* Stage progress */}
      <div className="flex gap-1.5">
        {["planner", "database", "backend", "frontend", "qa"].map((_, i) => {
          const isActive = (stage === "generating" && i < 3) ||
            (stage === "building" && i >= 3);
          const isDone = stage === "success" || stage === "failed";
          return (
            <div key={_} className="flex items-center gap-1.5">
              <div className={`w-2 h-2 rounded-full ${
                isDone ? "bg-green-400" :
                isActive ? "bg-blue-500 animate-pulse" :
                "bg-zinc-300"
              }`} />
              {i < 4 && <div className={`w-6 h-0.5 ${isDone ? "bg-green-400" : "bg-zinc-200"}`} />}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function Preview({
  qaResult,
  previewUrl,
  status,
  agentStatus,
  sseDisconnected = false,
}: Props) {
  // Debug log
  console.log("[Preview] status:", status, "qaResult:", qaResult, "previewUrl:", previewUrl, "agentStatus:", agentStatus);

  const stage = inferBuildStage(status, qaResult, agentStatus);
  const iframeKeyRef = useRef(0);
  const [showRetry, setShowRetry] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Force iframe reload when previewUrl first becomes available (after E2B server starts)
  useEffect(() => {
    if (qaResult?.build_success && previewUrl) {
      iframeKeyRef.current += 1;
      setLoadError(false);
      // Wait 3s for E2B server startup
      retryTimerRef.current = setTimeout(() => {
        iframeKeyRef.current += 1;
        setShowRetry(false);
      }, 3000);
    }
    return () => {
      if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
    };
  }, [qaResult?.build_success, previewUrl]);

  // ── Case 1: SSE disconnected mid-pipeline ──────────────────────────────────
  if (sseDisconnected && (status === "running" || status === "awaiting_review")) {
    return (
      <section className="bg-white border border-red-300 rounded-lg p-6">
        <div className="flex items-start gap-3">
          <WifiOff className="w-5 h-5 text-red-500 mt-0.5 shrink-0" />
          <div>
            <h2 className="text-base font-semibold text-red-700">
              SSE Connection Lost
            </h2>
            <p className="text-sm text-red-600 mt-1">
              The real-time connection dropped. Backend may still be running — click Refresh to check status.
            </p>
            <button
              onClick={() => window.location.reload()}
              className="mt-3 inline-flex items-center gap-1.5 text-sm px-3 py-1.5 bg-red-100 text-red-700 rounded-md hover:bg-red-200 transition-colors"
            >
              <RefreshCw className="w-4 h-4" />
              Refresh page
            </button>
          </div>
        </div>
      </section>
    );
  }

  // ── Case 2: Pipeline failed ────────────────────────────────────────────────
  if (stage === "failed" || status === "failed" || status === "cancelled") {
    const errorMsg = qaResult?.error || "Pipeline failed. Check backend logs.";
    const buildOutput = qaResult?.build_output;

    return (
      <section className="bg-white border border-red-300 rounded-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-red-200 bg-red-50 flex items-center gap-2">
          <AlertCircle className="w-5 h-5 text-red-600" />
          <h2 className="text-base font-semibold text-red-800">Build Failed</h2>
        </div>
        <div className="p-6">
          <p className="text-sm text-red-600 font-medium">{errorMsg}</p>

          {buildOutput && (
            <details className="mt-4">
              <summary className="text-xs text-zinc-500 cursor-pointer hover:text-zinc-700">
                Show build output
              </summary>
              <pre className="mt-2 p-3 bg-red-50 border border-red-200 rounded text-xs overflow-x-auto max-h-48 text-zinc-700">
                {buildOutput}
              </pre>
            </details>
          )}

          {previewUrl && (
            <div className="mt-4 pt-4 border-t border-zinc-200">
              <p className="text-xs text-zinc-500 mb-2">Preview server may still be available:</p>
              <a
                href={previewUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-sm text-blue-600 hover:text-blue-800"
              >
                <ExternalLink className="w-4 h-4" />
                Open anyway: {previewUrl}
              </a>
            </div>
          )}

          <button
            onClick={() => window.location.reload()}
            className="mt-4 inline-flex items-center gap-1.5 text-sm px-3 py-1.5 bg-zinc-100 text-zinc-700 rounded-md hover:bg-zinc-200 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            Retry
          </button>
        </div>
      </section>
    );
  }

  // ── Case 3: Pipeline still running / generating ─────────────────────────────
  if (stage === "generating" || stage === "building" || stage === "serving" || stage === "idle") {
    return (
      <section className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-zinc-200 flex items-center justify-between">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-blue-500" />
            Generating Website
          </h2>
          {status === "awaiting_review" && (
            <span className="text-xs px-2 py-1 bg-amber-100 text-amber-700 rounded-md">
              Awaiting your approval
            </span>
          )}
        </div>
        <div className="aspect-video">
          <SkeletonScreen stage={stage} />
        </div>
      </section>
    );
  }

  // ── Case 4: Build succeeded — show iframe ──────────────────────────────────
  // Show iframe if EITHER qaResult.build_success is true OR previewUrl exists
  if ((stage === "success" || previewUrl) && previewUrl) {
    return (
      <section className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-zinc-200 flex items-center justify-between">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-green-500" />
            Preview
          </h2>
          <div className="flex items-center gap-2">
            {/* DEBUG: Show previewUrl value directly */}
            <code className="text-xs bg-yellow-100 text-yellow-800 px-2 py-1 rounded">
              previewUrl: {previewUrl}
            </code>
            <code className="text-xs bg-zinc-100 text-zinc-700 px-2 py-1 rounded">
              status: {status} | build_success: {String(qaResult?.build_success)}
            </code>
            {showRetry && (
              <button
                onClick={() => { iframeKeyRef.current += 1; setShowRetry(false); setLoadError(false); }}
                className="inline-flex items-center gap-1 text-sm text-zinc-500 hover:text-zinc-800 px-2 py-1 rounded hover:bg-zinc-100"
              >
                <RefreshCw className="w-4 h-4" />
                Reload
              </button>
            )}
            <a
              href={previewUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-sm text-blue-600 hover:text-blue-800"
            >
              <ExternalLink className="w-4 h-4" />
              Open in new tab
            </a>
          </div>
        </div>
        <div className="relative aspect-video bg-white">
          {loadError ? (
            <div className="w-full h-full flex flex-col items-center justify-center gap-3 bg-zinc-50">
              <WifiOff className="w-8 h-8 text-zinc-400" />
              <p className="text-sm text-zinc-500">Preview server not responding yet.</p>
              <p className="text-xs text-zinc-400">{previewUrl}</p>
              <button
                onClick={() => { iframeKeyRef.current += 1; setLoadError(false); }}
                className="mt-2 text-sm px-3 py-1.5 bg-blue-500 text-white rounded-md hover:bg-blue-600"
              >
                Retry loading
              </button>
            </div>
          ) : (
            <iframe
              key={iframeKeyRef.current}
              src={previewUrl}
              className="w-full h-full border-0"
              title="Website preview"
              sandbox="allow-scripts allow-same-origin allow-forms allow-popups"
              allow="cross-origin-isolated"
              onLoad={() => {
                setShowRetry(false);
                setLoadError(false);
              }}
              onError={() => setShowRetry(true)}
            />
          )}
        </div>
        {qaResult?.build_output && (
          <details className="border-t border-zinc-100">
            <summary className="px-6 py-2 text-xs text-zinc-500 cursor-pointer hover:text-zinc-700">
              Build log
            </summary>
            <pre className="px-6 pb-4 text-xs text-zinc-600 overflow-x-auto max-h-32">
              {qaResult.build_output}
            </pre>
          </details>
        )}
      </section>
    );
  }

  // ── Case 5: Completed but no preview ────────────────────────────────────────
  return (
    <section className="bg-white border border-zinc-200 rounded-lg p-6">
      <h2 className="text-base font-semibold mb-1">Preview</h2>
      <p className="text-sm text-zinc-500">
        No preview available — submit a request to generate a website.
      </p>
    </section>
  );
}
