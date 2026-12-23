"""Download the on-demand components with the packaged engine and run them."""
import asyncio
import os
import subprocess
from pathlib import Path

from navin.computer.smoke import check_runtime
from navin.montage.install import _install_ffmpeg_user_local_sync, ffmpeg_user_bin
from navin.node_runtime import _install_sync
from navin.quality.downloads import ensure


def version(*argv):
    out = subprocess.run([str(a) for a in argv], capture_output=True, text=True, timeout=120)
    if out.returncode:
        raise SystemExit(f"{argv[0]} failed: {out.stderr[:400]}")
    print("ok", argv[0], (out.stdout or out.stderr).splitlines()[0], flush=True)


node = _install_sync()
version(node, "--version")
version(ensure("ruff"), "--version")
version(node, ensure("tsc"), "--version")
print(_install_ffmpeg_user_local_sync())
ffmpeg = Path(ffmpeg_user_bin())
version(ffmpeg, "-version")
version(ffmpeg.with_name(ffmpeg.name.replace("ffmpeg", "ffprobe")), "-version")
# Keep the freshly downloaded driver, but launch Chrome with the real Windows profile.
if os.name == "nt":
    if not node.is_relative_to(Path.home()):
        raise RuntimeError("Node was not installed in the clean test profile")
    os.environ["USERPROFILE"] = os.environ.pop("NAVIN_TEST_RUNNER_PROFILE")
os.environ["PLAYWRIGHT_NODEJS_PATH"] = str(node)
print("browser with downloaded Node:", asyncio.run(check_runtime())["browser"])
print("FIRST_USE_OK")
