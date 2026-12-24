"""Tạo template E2B cho website Next.js. Chỉ cần chạy một lần, từ thư mục gốc dự án:

    python -m backend.sandbox.build_template

Lý do: sandbox E2B mặc định chỉ có 512 MB RAM, không đủ cho `next dev`. Template
này có 2 GB RAM và cài sẵn thư viện nên mở website nhanh hơn. Chạy lại khi
PACKAGE_JSON trong nextjs_template.py thay đổi.
"""

import base64

from dotenv import load_dotenv
from e2b import Template, default_build_logger

from backend.sandbox.e2b_client import WORKSPACE, template_name
from backend.sandbox.nextjs_template import PACKAGE_JSON


def main() -> None:
    load_dotenv()
    encoded = base64.b64encode(PACKAGE_JSON.encode()).decode()
    template = (
        Template()
        .from_base_image()
        .run_cmd(
            f"mkdir -p {WORKSPACE} && cd {WORKSPACE} "
            f"&& echo {encoded} | base64 -d > package.json "
            "&& npm install --no-audit --no-fund",
            user="user",
        )
    )
    Template.build(
        template,
        alias=template_name(),
        cpu_count=2,
        memory_mb=2048,
        on_build_logs=default_build_logger(),
    )
    print(f"Done. Template: {template_name()}")


if __name__ == "__main__":
    main()
