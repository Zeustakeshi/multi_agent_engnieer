"""Khung Next.js (App Router + TypeScript + Tailwind) dùng cho mọi website sinh ra.

- DEMO_FILES: trang mẫu không cần AI, dùng để kiểm tra E2B + iframe.
- with_nextjs_base(files): ghép file do agent sinh vào khung, bảo đảm luôn đủ
  package.json và cấu hình để `npm install` + `next dev` chạy được.
"""

import posixpath
import re

# Next 15 chạy được trên Node 20 của sandbox E2B mặc định (Next 16 cần Node >= 20.9).
PACKAGE_JSON = """{
  "name": "generated-site",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev -H 0.0.0.0 -p 3000",
    "build": "next build",
    "start": "next start -H 0.0.0.0 -p 3000"
  },
  "dependencies": {
    "next": "15.5.31",
    "react": "^19.0.0",
    "react-dom": "^19.0.0"
  },
  "devDependencies": {
    "@types/node": "^20.0.0",
    "@types/react": "^19.0.0",
    "@types/react-dom": "^19.0.0",
    "autoprefixer": "^10.4.0",
    "postcss": "^8.4.0",
    "tailwindcss": "^3.4.0",
    "typescript": "^5.0.0"
  }
}
"""

# allowedDevOrigins: cho phép trang được mở qua tên miền của E2B khi chạy `next dev`.
NEXT_CONFIG = """/** @type {import('next').NextConfig} */
const nextConfig = {
  allowedDevOrigins: ['*.e2b.app', '*.e2b.dev'],
};

export default nextConfig;
"""

TSCONFIG = """{
  "compilerOptions": {
    "target": "ES2017",
    "lib": ["dom", "dom.iterable", "esnext"],
    "allowJs": true,
    "skipLibCheck": true,
    "strict": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "preserve",
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "paths": { "@/*": ["./*"] }
  },
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts"],
  "exclude": ["node_modules"]
}
"""

TAILWIND_CONFIG = """/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./app/**/*.{js,ts,jsx,tsx}', './components/**/*.{js,ts,jsx,tsx}'],
  theme: { extend: {} },
  plugins: [],
};
"""

POSTCSS_CONFIG = """module.exports = {
  plugins: { tailwindcss: {}, autoprefixer: {} },
};
"""

GLOBALS_CSS = "@tailwind base;\n@tailwind components;\n@tailwind utilities;\n"

LAYOUT_TSX = """import './globals.css';
import type { ReactNode } from 'react';

export const metadata = { title: 'Generated Website' };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
"""

PAGE_TSX = """'use client';

import { useState } from 'react';

export default function Home() {
  const [reply, setReply] = useState('');

  async function callApi() {
    const res = await fetch('/api/hello');
    const data = await res.json();
    setReply(data.message);
  }

  return (
    <main className="min-h-screen bg-zinc-50 flex items-center justify-center p-6">
      <div className="max-w-md w-full bg-white border border-zinc-200 rounded-xl p-8">
        <h1 className="text-2xl font-semibold text-zinc-900">Trang mẫu Next.js</h1>
        <p className="mt-2 text-zinc-600">
          E2B và khung xem trước hoạt động tốt. Đây là trang kiểm tra cố định, không phải web do AI
          tạo. Để tạo web, nhập yêu cầu rồi bấm Generate Website và duyệt kế hoạch.
        </p>
        <button
          onClick={callApi}
          className="mt-6 rounded-md bg-blue-600 px-4 py-2 text-white hover:bg-blue-700"
        >
          Gọi thử API
        </button>
        {reply && <p className="mt-4 text-green-700">{reply}</p>}
      </div>
    </main>
  );
}
"""

HELLO_ROUTE = """export async function GET() {
  return Response.json({ message: 'API trong sandbox đã trả lời.' });
}
"""

# Cấu hình do hệ thống quản lý: luôn ghi đè bản của LLM.
_CONFIG_FILES = {
    "package.json": PACKAGE_JSON,
    "next.config.mjs": NEXT_CONFIG,
    "tsconfig.json": TSCONFIG,
    "tailwind.config.js": TAILWIND_CONFIG,
    "postcss.config.js": POSTCSS_CONFIG,
}
_CONFIG_STEMS = ("next.config.", "tailwind.config.", "postcss.config.", "vite.config.")
_LOCK_FILES = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml")

DEMO_FILES: dict[str, str] = {
    **_CONFIG_FILES,
    "app/globals.css": GLOBALS_CSS,
    "app/layout.tsx": LAYOUT_TSX,
    "app/page.tsx": PAGE_TSX,
    "app/api/hello/route.ts": HELLO_ROUTE,
}


def _normalize_path(path: str) -> str | None:
    """Đưa về đường dẫn tương đối trong dự án; trả None nếu trỏ ra ngoài."""
    clean = posixpath.normpath(path.replace("\\", "/").lstrip("/"))
    if clean in ("", ".", "..") or clean.startswith("../"):
        return None
    # Agent khác nhau có thể lẫn src/app và app; Next.js chỉ đọc một trong hai.
    return clean.removeprefix("src/")


_USE_CLIENT = re.compile(r"""^\s*['"]use client['"];?[ \t]*$\n?""", re.MULTILINE)
_CLIENT_CODE = re.compile(
    r"\buse(?:State|Effect|LayoutEffect|Ref|Memo|Callback|Reducer|Context|Transition|Id"
    r"|Router|Params|Pathname|SearchParams)\s*[(<]"
    r"|\son[A-Z]\w*=\{"
)
_SERVER_ONLY = re.compile(r"export const metadata\b|export default async function")


def _ensure_use_client(path: str, content: str) -> str:
    """Thêm 'use client' vào đầu file dùng hook hoặc sự kiện mà AI quên khai báo.

    Next.js bắt buộc dòng này đứng đầu; chỉ một file thiếu là cả website lỗi 500.
    """
    if not path.endswith((".tsx", ".jsx")) or _SERVER_ONLY.search(content):
        return content
    if not (_CLIENT_CODE.search(content) or _USE_CLIENT.search(content)):
        return content
    return "'use client';\n\n" + _USE_CLIENT.sub("", content).lstrip()


def has_home_page(files: dict[str, str]) -> bool:
    return any(f"app/page.{ext}" in files for ext in ("tsx", "jsx", "js"))


def with_nextjs_base(files: dict[str, str]) -> dict[str, str]:
    """Bù package.json, cấu hình và layout còn thiếu cho các file agent đã sinh.

    Không bù trang chủ: thiếu trang chủ là lỗi của agent, phải báo ra.
    """
    result: dict[str, str] = {}
    for path, content in files.items():
        clean = _normalize_path(path)
        if clean is None or clean in _LOCK_FILES or clean.startswith(_CONFIG_STEMS):
            continue
        result[clean] = _ensure_use_client(clean, content)

    result.update(_CONFIG_FILES)
    result.setdefault("app/globals.css", GLOBALS_CSS)
    if not any(f"app/layout.{ext}" in result for ext in ("tsx", "jsx", "js")):
        result["app/layout.tsx"] = LAYOUT_TSX
    return result
