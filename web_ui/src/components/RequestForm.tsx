import { useState } from "react";
import { SendHorizontal, Loader2, Clock } from "lucide-react";

interface Props {
  onRunStarted: (runId: string) => void;
}

export default function RequestForm({ onRunStarted }: Props) {
  const [request, setRequest] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const canSubmit = request.trim().length >= 10 && !submitting;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;

    setSubmitting(true);
    setError(null);

    try {
      const res = await fetch("/api/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request: request.trim() }),
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Failed to start run");
      }

      const data = await res.json();
      setRunId(data.run_id);
      onRunStarted(data.run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
      setSubmitting(false);
    }
  }

  return (
    <section className="bg-white border border-zinc-200 rounded-lg p-6">
      <h2 className="text-base font-semibold mb-1">Create Website</h2>
      <p className="text-sm text-zinc-500 mb-4">
        Describe the website you want to build
      </p>

      <form onSubmit={handleSubmit} className="space-y-4">
        <textarea
          className="w-full border border-zinc-300 rounded-md px-3 py-2 text-sm
                     focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent
                     resize-none"
          rows={5}
          placeholder="Describe the website you want (e.g. pages, purpose, key features)…"
          value={request}
          onChange={(e) => setRequest(e.target.value)}
          disabled={submitting}
        />

        {runId && submitting && (
          <div className="p-3 bg-blue-50 border border-blue-200 rounded-md">
            <div className="flex items-center gap-2 mb-1">
              <Clock className="w-4 h-4 text-blue-600" />
              <span className="text-sm font-medium text-blue-900">Pipeline is running</span>
            </div>
            <p className="text-xs text-blue-700">
              Planner is analyzing your request...
            </p>
            <p className="text-xs text-blue-600 mt-1">
              The plan will appear here for your review before code generation starts.
            </p>
          </div>
        )}

        {error && <p className="text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={!canSubmit}
          className="inline-flex items-center gap-2 bg-blue-600 text-white
                     px-4 py-2 rounded-md text-sm font-medium
                     hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed
                     transition-colors"
        >
          {submitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Starting pipeline…
            </>
          ) : (
            <>
              <SendHorizontal className="w-4 h-4" />
              Generate Website
            </>
          )}
        </button>
      </form>
    </section>
  );
}
