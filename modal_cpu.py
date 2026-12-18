# SPDX-License-Identifier: GPL-2.0-or-later
"""One bounded CPU batch. No persistent service, volumes or scheduled jobs."""
import json
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent
app = modal.App("desktop-receiver-bench", include_source=False)
image = (
    modal.Image.debian_slim(python_version="3.14")
    .apt_install("libgl1", "libegl1", "libglib2.0-0", "libxkbcommon0", "libdbus-1-3",
                 "libfontconfig1", "libx11-6", "libxcb1", "fonts-dejavu-core")
    .pip_install_from_requirements(
        str(ROOT / "requirements-cpu.txt"),
        extra_options="--only-binary=:all: --no-deps --require-hashes",
    )
    .add_local_file(ROOT / "tools/cpu.py", "/bench/tools/cpu.py")
    .add_local_file(ROOT / "artifacts/desktop-receiver-bench.tar",
                    "/bench/artifacts/desktop-receiver-bench.tar")
)


@app.function(image=image, cpu=(1.0, 1.0), memory=(1024, 1024), timeout=900,
              retries=0, max_containers=1, block_network=True, serialized=True)
def measure(start: int, count: int) -> dict:
    import json
    from pathlib import Path
    import subprocess
    import sys

    import modal

    root = Path(__file__).resolve().parent if modal.is_local() else Path("/bench")
    data = subprocess.check_output(
        [sys.executable, "-B", str(root / "tools/cpu.py"),
         "--start", str(start), "--count", str(count)],
        timeout=870, text=True,
    )
    return json.loads(data)


@app.local_entrypoint()
def main(start: int = 0, count: int = 2):
    if not 0 <= start < start + count <= 240:
        raise ValueError("choose a nonempty interval inside [0, 240)")
    print(json.dumps(measure.remote(start, count), sort_keys=True))
