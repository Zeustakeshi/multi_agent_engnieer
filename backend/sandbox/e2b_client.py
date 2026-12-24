"""E2B sandbox client: đưa website Next.js lên máy ảo E2B và trả về URL xem trước.

Biến môi trường:
  E2B_API_KEY   bắt buộc
  E2B_TIMEOUT   thời gian sống của sandbox, tính bằng giây (mặc định 1800 = 30 phút;
                gói Hobby tối đa 3600)
  E2B_TEMPLATE  tên template (mặc định nckh-nextjs), tạo một lần bằng
                python -m backend.sandbox.build_template

Mỗi run dùng một sandbox riêng::

    client = get_sandbox_client(run_id)
    url, log = await client.deploy(files)
"""

import asyncio
import logging
import os
import re
import shlex

from e2b import AsyncSandbox, CommandExitException

logger = logging.getLogger("backend.sandbox.e2b_client")

_ANSI = re.compile(r"\x1b\[[0-9;]*m")

WORKSPACE = "/home/user/workspace"
DEV_LOG = "/tmp/dev.log"
PORT = 3000
INSTALL_TIMEOUT = 300
READY_TIMEOUT = 120
# Số sandbox được giữ sống cùng lúc; vượt quá thì tắt cái cũ nhất để đỡ tốn credit.
MAX_ALIVE = 3


def template_name() -> str:
    return os.environ.get("E2B_TEMPLATE") or "nckh-nextjs"


class SandboxError(RuntimeError):
    """Lỗi khi đưa website lên sandbox; nội dung kèm log để hiện cho người dùng."""


class E2BClient:
    """Quản lý một sandbox E2B cho một run."""

    def __init__(self) -> None:
        self._sandbox: AsyncSandbox | None = None
        self._lock = asyncio.Lock()
        # Vị trí trong log lúc file thay đổi lần cuối; lỗi trước đó đã cũ.
        self._log_mark = 0

    async def deploy(self, files: dict[str, str], on_progress=None) -> tuple[str, str]:
        """Tạo sandbox mới, ghi file, cài thư viện, chạy dev server.

        Trả về (url_xem_trước, log_cài_đặt). Ném SandboxError nếu một bước thất bại.
        """
        async def progress(message: str) -> None:
            logger.info("[E2B] %s", message)
            if on_progress:
                await on_progress(message)

        async with self._lock:
            await self.kill()
            try:
                await progress("Đang tạo sandbox...")
                await self._create()
                await progress(f"Đang tải {len(files)} file lên sandbox...")
                await self._write_files(files)
                await progress("Đang cài thư viện (npm install)...")
                log = await self._install()
                await progress("Đang khởi động website...")
                url = await self._serve()
            except BaseException:
                await self.kill()
                raise
            logger.info("[E2B] Preview ready: %s", url)
            return url, log

    async def _create(self) -> None:
        api_key = os.environ.get("E2B_API_KEY", "")
        if not api_key:
            raise SandboxError("Chưa có E2B_API_KEY trong file .env")
        try:
            self._sandbox = await AsyncSandbox.create(
                template_name(),
                api_key=api_key,
                timeout=int(os.environ.get("E2B_TIMEOUT", "1800")),
                metadata={"purpose": "website-preview"},
                allow_internet_access=True,
            )
        except Exception as e:
            if "template" not in str(e).lower():
                raise
            raise SandboxError(
                f"Chưa có template E2B '{template_name()}'. Chạy một lần lệnh: "
                f"python -m backend.sandbox.build_template\n({e})"
            ) from e

    async def _run(self, cmd: str, timeout: float = 30) -> tuple[int, str]:
        """Chạy lệnh, trả (exit_code, output). SDK ném lỗi khi exit khác 0, nên bắt ở đây."""
        try:
            result = await self._sandbox.commands.run(cmd, timeout=timeout)
        except CommandExitException as e:
            result = e
        return result.exit_code, f"{result.stdout}{result.stderr}"

    async def _write_files(self, files: dict[str, str]) -> None:
        # Luôn ghi vào cùng một sandbox. files.write tự tạo thư mục cha và ghi
        # nguyên văn, không đi qua shell nên không cần escape dấu nháy.
        for path, content in files.items():
            await self._sandbox.files.write(f"{WORKSPACE}/{path}", content)

        code, listing = await self._run(f"cd {WORKSPACE} && find . -path ./node_modules -prune -o -type f -print")
        present = {line.strip().removeprefix("./") for line in listing.splitlines()}
        missing = sorted(set(files) - present)
        if code != 0 or missing:
            raise SandboxError(f"Tải file lên sandbox bị thiếu: {', '.join(missing) or listing}")

    async def _install(self) -> str:
        code, output = await self._run(
            f"cd {WORKSPACE} && npm install --no-audit --no-fund", timeout=INSTALL_TIMEOUT
        )
        if code != 0:
            raise SandboxError(f"npm install thất bại (exit {code}):\n{output[-2000:]}")
        return output

    async def _serve(self) -> str:
        self._log_mark = 0
        # timeout=0: không giới hạn, nếu không SDK sẽ ngắt dev server khi hết giờ.
        await self._sandbox.commands.run(
            f"cd {WORKSPACE} && npm run dev > {DEV_LOG} 2>&1",
            background=True,
            timeout=0,
        )
        # Lần gọi đầu tiên cũng là lúc Next.js biên dịch trang chủ.
        status = "000"
        loop = asyncio.get_running_loop()
        deadline = loop.time() + READY_TIMEOUT
        while loop.time() < deadline:
            await asyncio.sleep(1)
            try:
                _, output = await self._run(
                    f"curl -s -m 60 -o /dev/null -w '%{{http_code}}' http://localhost:{PORT}/ || true",
                    timeout=70,
                )
            except Exception as e:  # lỗi mạng tạm thời khi hỏi trạng thái, thử lại
                logger.debug("[E2B] poll failed: %s", e)
                continue
            status = output.strip()[-3:]
            if status != "000":
                break
        if status == "000":
            _, log = await self._run(f"tail -c 2000 {DEV_LOG}")
            raise SandboxError(f"Website không khởi động được:\n{log}")
        # get_host trả về dạng 3000-<sandbox_id>.e2b.app (bắt buộc có số cổng).
        return f"https://{self._sandbox.get_host(PORT)}"

    async def write_files(self, files: dict[str, str]) -> None:
        """Ghi đè file trên website đang chạy; Next.js tự cập nhật trang."""
        self._log_mark = await self._log_size()
        for path, content in files.items():
            await self._sandbox.files.write(f"{WORKSPACE}/{path}", content)

    async def _log_size(self) -> int:
        _, size = await self._run(f"wc -c < {DEV_LOG}")
        return int(size)

    async def _log_since(self, position: int) -> str:
        _, log = await self._run(f"tail -c +{position + 1} {DEV_LOG} | tail -c 4000")
        return _ANSI.sub("", log)

    async def check(self, paths: list[str]) -> dict[str, str]:
        """Mở từng đường dẫn, trả về {đường dẫn: log lỗi} cho những cái bị lỗi máy chủ."""
        errors: dict[str, str] = {}
        for path in paths:
            size = await self._log_size()
            _, output = await self._run(
                f"curl -s -m 60 -o /dev/null -w '%{{http_code}}' "
                f"{shlex.quote(f'http://localhost:{PORT}{path}')} || true",
                timeout=70,
            )
            status = output.strip()[-3:]
            if status == "000" or status.startswith("5"):
                log = await self._log_since(size)
                # Next.js chỉ in lỗi biên dịch một lần, các lần mở sau chỉ còn "500".
                if "Error" not in log:
                    log = await self._log_since(self._log_mark)
                errors[path] = f"HTTP {status}\n{log}"
        return errors

    async def kill(self) -> None:
        """Tắt sandbox nếu có. Gọi nhiều lần vẫn an toàn."""
        sandbox, self._sandbox = self._sandbox, None
        if sandbox is None:
            return
        try:
            await sandbox.kill()
        except Exception as e:
            logger.warning("[E2B] Error killing sandbox: %s", e)


_clients: dict[str, E2BClient] = {}


def get_sandbox_client(run_id: str) -> E2BClient:
    """Lấy client của một run, tạo mới nếu chưa có."""
    if run_id not in _clients:
        _clients[run_id] = E2BClient()
    return _clients[run_id]


async def trim_sandboxes(keep_run_id: str) -> None:
    """Tắt các sandbox cũ nhất khi vượt MAX_ALIVE, trừ run hiện tại."""
    for old_id in [r for r in _clients if r != keep_run_id][: max(0, len(_clients) - MAX_ALIVE)]:
        await _clients.pop(old_id).kill()


async def shutdown_sandboxes() -> None:
    """Tắt mọi sandbox, gọi khi backend dừng."""
    while _clients:
        _, client = _clients.popitem()
        await client.kill()
