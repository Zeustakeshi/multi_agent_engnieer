import { useEffect, useRef } from "react";
import type { PipelineEvent } from "../App";

const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled"]);

export function useSSE(
  runId: string | null,
  onEvent: (event: PipelineEvent) => void,
) {
  const reconnectTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const retryCount = useRef(0);

  useEffect(() => {
    if (!runId) return;

    let es: EventSource | null = null;
    let closed = false;
    let receivedTerminal = false;

    function connect() {
      if (closed) return;
      es = new EventSource(`/api/runs/${runId}/stream`);

      es.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          onEvent(data);
          retryCount.current = 0;

          // Close connection on terminal status (no more events expected)
          if (data.status && TERMINAL_STATUSES.has(data.status)) {
            receivedTerminal = true;
            es?.close();
          }
        } catch {
          // Ignore parse errors
        }
      };

      es.onerror = () => {
        if (closed) return;
        es?.close();

        // If we already received a terminal event, don't reconnect
        if (receivedTerminal) return;

        // Exponential backoff (max 3 attempts, max 10s delay)
        if (retryCount.current < 3) {
          const delay = Math.min(1000 * Math.pow(2, retryCount.current), 10000);
          retryCount.current++;
          reconnectTimeout.current = setTimeout(connect, delay);
        }
      };
    }

    connect();

    return () => {
      closed = true;
      receivedTerminal = true;  // prevent reconnect on unmount
      es?.close();
      if (reconnectTimeout.current) {
        clearTimeout(reconnectTimeout.current);
      }
    };
  }, [runId, onEvent]);
}
