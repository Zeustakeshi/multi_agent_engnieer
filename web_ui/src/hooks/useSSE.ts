import { useEffect, useRef } from "react";
import type { PipelineEvent } from "../App";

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

    function connect() {
      if (closed) return;
      es = new EventSource(`/api/runs/${runId}/stream`);

      es.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          onEvent(data);
          retryCount.current = 0;

          // Auto-reconnect on completion/failure
          if (
            data.status === "completed" ||
            data.status === "failed" ||
            data.status === "cancelled"
          ) {
            es?.close();
          }
        } catch {
          // Ignore parse errors
        }
      };

      es.onerror = () => {
        if (closed) return;
        es?.close();

        // Retry with backoff (max 3 attempts)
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
      es?.close();
      if (reconnectTimeout.current) {
        clearTimeout(reconnectTimeout.current);
      }
    };
  }, [runId, onEvent]);
}
