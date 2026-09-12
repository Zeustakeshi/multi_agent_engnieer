import { useState } from "react";
import { Check, X, Loader2 } from "lucide-react";
import type { Plan } from "../App";

interface Props {
  plan: Plan;
  runId: string;
  modifications: string;
  onModificationsChange: (v: string) => void;
  onApproved: () => void;
}

export default function PlanReview({
  plan,
  runId,
  modifications,
  onModificationsChange,
  onApproved,
}: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleApprove() {
    setSubmitting(true);
    setError(null);
    try {
      const body: { modifications?: string } = {};
      if (modifications.trim()) {
        body.modifications = modifications.trim();
      }
      const res = await fetch(`/api/runs/${runId}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Failed to approve plan");
      }
      onApproved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleReject() {
    setSubmitting(true);
    try {
      await fetch(`/api/runs/${runId}/reject`, { method: "POST" });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="bg-white border border-amber-300 rounded-lg p-6">
      <h2 className="text-base font-semibold mb-4 flex items-center gap-2">
        <span className="w-2 h-2 rounded-full bg-amber-500" />
        Review Plan
      </h2>

      {/* Pages */}
      {plan.pages && plan.pages.length > 0 && (
        <div className="mb-4">
          <h3 className="text-sm font-semibold text-zinc-700 mb-2">Pages</h3>
          <ul className="space-y-1">
            {plan.pages.map((page, i) => (
              <li key={i} className="text-sm text-zinc-600">
                <span className="font-medium text-zinc-900">{page.name}</span>
                {" — "}
                <span className="font-mono text-xs bg-zinc-100 px-1 rounded">
                  {page.route}
                </span>
                {page.components && page.components.length > 0 && (
                  <span className="text-zinc-400 ml-2">
                    ({page.components.join(", ")})
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Endpoints */}
      {plan.endpoints && plan.endpoints.length > 0 && (
        <div className="mb-4">
          <h3 className="text-sm font-semibold text-zinc-700 mb-2">
            API Endpoints
          </h3>
          <ul className="space-y-1">
            {plan.endpoints.map((ep, i) => (
              <li key={i} className="text-sm text-zinc-600">
                <span className="inline-block bg-blue-100 text-blue-700 text-xs px-1.5 py-0.5 rounded font-mono mr-2">
                  {ep.method}
                </span>
                <span className="font-mono text-xs">{ep.path}</span>
                {ep.purpose && (
                  <span className="text-zinc-400 ml-2">{ep.purpose}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Schema */}
      {plan.schema && plan.schema.tables && plan.schema.tables.length > 0 && (
        <div className="mb-4">
          <h3 className="text-sm font-semibold text-zinc-700 mb-2">
            Database Schema
          </h3>
          <ul className="space-y-2">
            {plan.schema.tables.map((table, i) => (
              <li key={i} className="text-sm">
                <span className="font-medium text-zinc-900">{table.name}</span>
                {table.columns && table.columns.length > 0 && (
                  <ul className="ml-4 mt-1 space-y-0.5">
                    {table.columns.map((col, j) => (
                      <li key={j} className="text-zinc-500 font-mono text-xs">
                        {col.name}:{" "}
                        <span className="text-zinc-400">{col.type}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Modifications */}
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-zinc-700 mb-2">
          Modifications
        </h3>
        <textarea
          className="w-full border border-zinc-300 rounded-md px-3 py-2 text-sm
                     focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent
                     resize-none"
          rows={3}
          placeholder="Add any modifications (e.g. 'add dark mode', 'use SQLite')…"
          value={modifications}
          onChange={(e) => onModificationsChange(e.target.value)}
        />
      </div>

      {error && <p className="text-sm text-red-600 mb-4">{error}</p>}

      {/* Actions */}
      <div className="flex gap-3">
        <button
          onClick={handleApprove}
          disabled={submitting}
          className="inline-flex items-center gap-2 bg-blue-600 text-white
                     px-4 py-2 rounded-md text-sm font-medium
                     hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {submitting ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Check className="w-4 h-4" />
          )}
          Approve & Continue
        </button>
        <button
          onClick={handleReject}
          disabled={submitting}
          className="inline-flex items-center gap-2 bg-zinc-100 text-zinc-700
                     px-4 py-2 rounded-md text-sm font-medium
                     hover:bg-zinc-200 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <X className="w-4 h-4" />
          Cancel
        </button>
      </div>
    </section>
  );
}
