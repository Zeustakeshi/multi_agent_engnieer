"""Đọc nhiều file từ câu trả lời LLM dạng `=== FILE: path ===` ... `=== END ===`.

Dùng định dạng này thay cho JSON khi sinh giao diện: code không phải escape, và
thiếu dấu END nghĩa là câu trả lời bị cắt giữa chừng.
"""

import re

_MARKER = re.compile(r"^=== FILE: (.+?) ===[ \t]*$", re.MULTILINE)
_END = re.compile(r"^=== END ===", re.MULTILINE)
_FENCE = re.compile(r"\A\s*```[\w-]*\n(.*?)\n?```\s*\Z", re.DOTALL)


def parse_file_blocks(text: str) -> dict[str, str]:
    """Trả về {đường dẫn: nội dung}. Ném ValueError nếu thiếu file hoặc bị cắt."""
    text = text.replace("\r\n", "\n")
    end = _END.search(text)
    if end is None:
        raise ValueError("Câu trả lời của AI bị cắt giữa chừng")
    parts = _MARKER.split(text[: end.start()])
    files: dict[str, str] = {}
    for path, content in zip(parts[1::2], parts[2::2]):
        fenced = _FENCE.match(content)
        files[path.strip()] = (fenced.group(1) if fenced else content).strip() + "\n"
    if not files:
        raise ValueError("Câu trả lời của AI không có file nào")
    return files
