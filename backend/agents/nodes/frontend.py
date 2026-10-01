"""Frontend agent node — generates Next.js pages and React components."""

import json
import logging
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.agents.parse_utils import parse_llm_response
from backend.api.sse import broadcast
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.frontend")


async def frontend_node(state: PipelineState) -> dict:
    """Generate Next.js pages and React components.

    CORE-02: Frontend generates real pages/components using real LLM.
    """
    node_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[FRONTEND NODE] Starting execution - run_id=%s", run_id)

    request = state.get("request", "")
    plan = state.get("plan")
    existing_files = state.get("files", {})

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "frontend.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[FRONTEND NODE] Loaded prompt from: %s", prompt_path)

    user_prompt = (
        f"Generate Next.js pages and React components based on:\n\n"
        f"Request: {request}\n\n"
        f"Plan: {plan.model_dump_json() if plan else '{}'}\n\n"
        f"Existing files:\n{json.dumps(existing_files, indent=2)}\n\n"
        "Return a JSON object with a 'files' field mapping file paths to their content.\n"
        "Include app/layout.tsx, app/page.tsx, app/globals.css, and component files."
    )
    logger.info("[FRONTEND NODE] User prompt prepared, length: %d chars", len(user_prompt))
    logger.info("[FRONTEND NODE] Existing files count: %d", len(existing_files))

    try:
        result = await call_llm(system_prompt, user_prompt)
        logger.info("[FRONTEND NODE] LLM response received, length: %d chars", len(result))

        data = parse_llm_response(result, json_key="files")
        if data is None:
            raise ValueError(f"Failed to parse frontend response: {result[:300]}")

        files: dict[str, str] = data.get("files", {}) if isinstance(data, dict) else data
        logger.info("[FRONTEND NODE] Generated %d files:", len(files))
        for path in files.keys():
            logger.info("    - %s", path)

        # Ensure critical build files exist — LLM sometimes omits or truncates them
        files = _ensure_build_files(files)

        # Stream each file_created event via SSE for incremental sync
        for path, content in files.items():
            await broadcast(run_id, {
                "event": "file_created",
                "path": path,
                "content": content,
                "agent": "frontend",
            })
            logger.debug("[FRONTEND NODE] Streamed file: %s", path)

        elapsed_ms = (time.time() - node_start) * 1000
        logger.info("[FRONTEND NODE] Completed in %.0fms", elapsed_ms)
        logger.info("=" * 70)

        return {
            "files": {**existing_files, **files},
            "plan": plan,
            "current_agent": "frontend",
            "agent_status": {**state.get("agent_status", {}), "frontend": "passed"},
        }

    except Exception as e:
        elapsed_ms = (time.time() - node_start) * 1000
        logger.error("[FRONTEND NODE] FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise


PACKAGE_JSON_TEMPLATE = '''{
  "name": "generated-site",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite --host 0.0.0.0 --port 3000",
    "build": "vite build",
    "preview": "vite preview --host 0.0.0.0 --port 3000"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0"
  },
  "devDependencies": {
    "@types/react": "^18.2.0",
    "@types/react-dom": "^18.2.0",
    "@vitejs/plugin-react": "^4.2.0",
    "autoprefixer": "^10.4.0",
    "postcss": "^8.4.0",
    "tailwindcss": "^3.4.0",
    "typescript": "^5.0.0",
    "vite": "^5.0.0"
  }
}
'''

TSCONFIG_JSON_TEMPLATE = '''{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": false,
    "noUnusedParameters": false,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"]
}
'''

VITE_CONFIG_TEMPLATE = '''import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 3000,
    // Allow all host headers (needed for local dev server access)
    allowedHosts: true,
  },
  build: { outDir: 'dist', emptyOutDir: true }
});
'''

TAILWIND_CONFIG_TEMPLATE = '''/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: { extend: {} },
  plugins: []
};
'''

POSTCSS_CONFIG_TEMPLATE = '''export default {
  plugins: { tailwindcss: {}, autoprefixer: {} }
};
'''

INDEX_HTML_TEMPLATE = '''<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Generated Website</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
'''

MAIN_TSX_TEMPLATE = '''import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
'''

INDEX_CSS_TEMPLATE = '''@tailwind base;
@tailwind components;
@tailwind utilities;
'''

APP_TSX_TEMPLATE = '''export default function App() {
  return (
    <div className="min-h-screen bg-white text-zinc-900">
      <header className="border-b border-zinc-200 px-6 py-4 flex items-center justify-between">
        <h1 className="text-xl font-semibold">Generated Website</h1>
        <nav className="flex gap-4 text-sm text-zinc-600">
          <a href="#home" className="hover:text-zinc-900">Home</a>
          <a href="#about" className="hover:text-zinc-900">About</a>
          <a href="#contact" className="hover:text-zinc-900">Contact</a>
        </nav>
      </header>
      <main className="max-w-5xl mx-auto p-6">
        <section className="py-12">
          <h2 className="text-3xl font-bold mb-4">Welcome</h2>
          <p className="text-zinc-600">This site was generated by the multi-agent pipeline.</p>
        </section>
      </main>
    </div>
  );
}
'''


def _ensure_build_files(files: dict[str, str]) -> dict[str, str]:
    """Inject missing critical build files. LLM sometimes omits or truncates them.

    Always overwrite package.json, tsconfig.json, vite.config.ts, tailwind.config.ts,
    postcss.config.js, index.html, src/main.tsx, src/index.css, src/App.tsx
    with our validated templates to guarantee a buildable site.
    """
    # ALWAYS overwrite package.json — LLM-generated JSON often has escape issues
    files["package.json"] = PACKAGE_JSON_TEMPLATE.strip()
    if "tsconfig.json" not in files:
        logger.warning("[FRONTEND NODE] tsconfig.json missing — injecting template")
        files["tsconfig.json"] = TSCONFIG_JSON_TEMPLATE.strip()
    if "vite.config.ts" not in files and "vite.config.js" not in files:
        logger.warning("[FRONTEND NODE] vite.config.ts missing — injecting template")
        files["vite.config.ts"] = VITE_CONFIG_TEMPLATE.strip()
    if "tailwind.config.ts" not in files and "tailwind.config.js" not in files:
        logger.warning("[FRONTEND NODE] tailwind config missing — injecting template")
        files["tailwind.config.ts"] = TAILWIND_CONFIG_TEMPLATE.strip()
    if "postcss.config.js" not in files and "postcss.config.mjs" not in files:
        logger.warning("[FRONTEND NODE] postcss config missing — injecting template")
        files["postcss.config.js"] = POSTCSS_CONFIG_TEMPLATE.strip()
    if "index.html" not in files:
        logger.warning("[FRONTEND NODE] index.html missing — injecting template")
        files["index.html"] = INDEX_HTML_TEMPLATE.strip()
    if "src/main.tsx" not in files:
        logger.warning("[FRONTEND NODE] src/main.tsx missing — injecting template")
        files["src/main.tsx"] = MAIN_TSX_TEMPLATE.strip()
    if "src/index.css" not in files and "src/App.css" not in files:
        logger.warning("[FRONTEND NODE] src/index.css missing — injecting template")
        files["src/index.css"] = INDEX_CSS_TEMPLATE.strip()
    if "src/App.tsx" not in files:
        logger.warning("[FRONTEND NODE] src/App.tsx missing — injecting template")
        files["src/App.tsx"] = APP_TSX_TEMPLATE.strip()
    return files
