import { useEffect, useState } from "react";
import { SendHorizontal, Loader2, Clock, Play } from "lucide-react";

interface Props {
  onRunStarted: (runId: string | null, request: string) => void;
  initialRequest?: string;
  /** Trạng thái run hiện tại, để mở lại nút khi run kết thúc */
  runStatus: string;
}

/** Đọc lỗi từ backend; phản hồi không phải JSON nghĩa là backend chưa chạy. */
async function readError(res: Response, fallback: string): Promise<string> {
  try {
    const data = await res.json();
    return data.detail || fallback;
  } catch {
    return "Không kết nối được backend (cổng 8000). Xem lỗi trong cửa sổ PowerShell của backend.";
  }
}

export default function RequestForm({ onRunStarted, initialRequest = "", runStatus }: Props) {
  const [request, setRequest] = useState(initialRequest);
  const [submitting, setSubmitting] = useState(false);
  const [startingDemo, setStartingDemo] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (["idle", "completed", "failed", "cancelled"].includes(runStatus)) setSubmitting(false);
  }, [runStatus]);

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
        throw new Error(await readError(res, "Failed to start run"));
      }

      const data = await res.json();
      setRunId(data.run_id);
      onRunStarted(data.run_id, request.trim());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
      setSubmitting(false);
    }
  }

  async function handleDemo() {
    setStartingDemo(true);
    setError(null);
    try {
      const res = await fetch("/api/runs/demo", { method: "POST" });
      if (!res.ok) throw new Error(await readError(res, "Không chạy được trang mẫu"));
      const data = await res.json();
      onRunStarted(data.run_id, "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setStartingDemo(false);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && canSubmit) {
      e.preventDefault();
      e.currentTarget.form?.requestSubmit();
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
          onKeyDown={handleKeyDown}
          disabled={submitting}
        />
        <p className="text-xs text-zinc-400 -mt-3">
          Press <kbd className="px-1 py-0.5 bg-zinc-100 border border-zinc-300 rounded text-[10px] font-mono">Enter</kbd> to submit, <kbd className="px-1 py-0.5 bg-zinc-100 border border-zinc-300 rounded text-[10px] font-mono">Shift+Enter</kbd> for new line
        </p>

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
        <button
          type="button"
          onClick={handleDemo}
          disabled={startingDemo || submitting}
          title="Mở một trang mẫu cố định để kiểm tra E2B, không tạo web theo yêu cầu"
          className="ml-2 inline-flex items-center gap-2 border border-zinc-300 text-zinc-700
                     px-4 py-2 rounded-md text-sm font-medium
                     hover:bg-zinc-50 disabled:opacity-50 disabled:cursor-not-allowed
                     transition-colors"
        >
          <Play className="w-4 h-4" />
          Kiểm tra E2B
        </button>
      </form>
    </section>
  );
}
