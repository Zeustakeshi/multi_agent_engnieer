import { ExternalLink, Loader2, AlertCircle } from "lucide-react";
import type { QAResult } from "../App";

interface Props {
  qaResult?: QAResult;
}

export default function Preview({ qaResult }: Props) {
  if (!qaResult) {
    return (
      <section className="bg-white border border-zinc-200 rounded-lg p-6">
        <h2 className="text-base font-semibold mb-1">Preview</h2>
        <p className="text-sm text-zinc-500">
          No preview yet — submit a request to generate a website
        </p>
      </section>
    );
  }

  if (qaResult.error && !qaResult.build_success) {
    return (
      <section className="bg-white border border-red-200 rounded-lg p-6">
        <h2 className="text-base font-semibold mb-2 flex items-center gap-2 text-red-700">
          <AlertCircle className="w-4 h-4" />
          Build Failed
        </h2>
        <p className="text-sm text-red-600">{qaResult.error}</p>
        {qaResult.build_output && (
          <pre className="mt-3 p-3 bg-red-50 border border-red-200 rounded text-xs overflow-x-auto">
            {qaResult.build_output}
          </pre>
        )}
      </section>
    );
  }

  if (qaResult.build_success) {
    return (
      <section className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-zinc-200 flex items-center justify-between">
          <h2 className="text-base font-semibold">Preview</h2>
          <a
            href="http://localhost:3000"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-sm text-blue-600 hover:text-blue-800"
          >
            <ExternalLink className="w-4 h-4" />
            Open in new tab
          </a>
        </div>
        <div className="aspect-video bg-zinc-50">
          <iframe
            src="http://localhost:3000"
            className="w-full h-full border-0"
            title="Website preview"
          />
        </div>
      </section>
    );
  }

  return (
    <section className="bg-white border border-zinc-200 rounded-lg p-6">
      <div className="flex items-center gap-2 text-zinc-500">
        <Loader2 className="w-4 h-4 animate-spin" />
        <span className="text-sm">Building your website…</span>
      </div>
    </section>
  );
}
