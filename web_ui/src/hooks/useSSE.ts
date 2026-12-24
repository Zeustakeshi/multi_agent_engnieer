import { useEffect, useRef } from "react";
import type { PipelineEvent } from "../App";

const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled"]);

export function useSSE(
  runId: string | null,
  onEvent: (event: PipelineEvent) => void,
  watchKey = 0,
) {
  const reconnectTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const retryCount = useRef(0);
  const esRef = useRef<EventSource | null>(null);
  const closedRef = useRef(false);
  const receivedTerminal = useRef(false);

  useEffect(() => {
    if (!runId) return;

    // Reset state on new runId
    retryCount.current = 0;
    receivedTerminal.current = false;
    closedRef.current = false;

    let currentEs: EventSource | null = null;

    function connect() {
      if (closedRef.current) return;
      currentEs = new EventSource(`/api/runs/${runId}/stream`);
      esRef.current = currentEs;

      currentEs.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          onEvent(data);
          retryCount.current = 0;

          // Only close on terminal statuses — NOT awaiting_review
          // Backend sends awaiting_review = true during HITL pause, then
          // continues broadcasting after approval. We must keep reconnecting.
          if (data.status && TERMINAL_STATUSES.has(data.status)) {
            receivedTerminal.current = true;
            currentEs?.close();
          }
        } catch {
          // Ignore parse errors
        }
      };

      currentEs.onerror = () => {
        if (closedRef.current) return;
        currentEs?.close();

        if (receivedTerminal.current) return;

        if (retryCount.current < 3) {
          const delay = Math.min(1000 * Math.pow(2, retryCount.current), 10000);
          retryCount.current++;
          reconnectTimeout.current = setTimeout(connect, delay);
        }
      };
    }

    connect();

    return () => {
      closedRef.current = true;
      receivedTerminal.current = true;
      currentEs?.close();
      if (reconnectTimeout.current) {
        clearTimeout(reconnectTimeout.current);
      }
    };
  }, [runId, onEvent, watchKey]);
}
