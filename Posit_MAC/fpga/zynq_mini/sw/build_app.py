#!/usr/bin/env python3
"""Build Vitis Unified 2026.1 platform and bare-metal mo4_app ELF from .xsa."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import vitis


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: vitis -s build_app.py <xsa_path> [workspace_dir]", file=sys.stderr)
        return 2

    xsa_path = str(Path(sys.argv[1]).resolve())
    ws_dir = str(Path(sys.argv[2]).resolve()) if len(sys.argv) >= 3 else r"C:\zynq\mo4_vitis_ws"

    sw_dir = Path(__file__).resolve().parent
    repo_root = sw_dir.parents[2]
    main_c = sw_dir / "main.c"
    vec_h = repo_root / "fpga" / "zynq_mini" / "sim" / "build" / "test_vectors.h"

    if not Path(xsa_path).is_file():
        raise FileNotFoundError(f"XSA not found: {xsa_path}")
    if not vec_h.is_file():
        raise FileNotFoundError(f"test_vectors.h not found: {vec_h}")

    if os.path.isdir(ws_dir):
        shutil.rmtree(ws_dir)

    client = vitis.create_client()
    try:
        client.set_workspace(path=ws_dir)
        platform = client.create_platform_component(
            name="mo4_platform",
            hw_design=xsa_path,
            os="standalone",
            cpu="ps7_cortexa9_0",
            domain_name="standalone_ps7_cortexa9_0",
        )
        platform.build()

        platform_xpfm = client.find_platform_in_repos("mo4_platform")
        app = client.create_app_component(
            name="mo4_app",
            platform=platform_xpfm,
            domain="standalone_ps7_cortexa9_0",
            template="hello_world",
        )

        app_src = Path(ws_dir) / "mo4_app" / "src"
        shutil.copyfile(main_c, app_src / "helloworld.c")
        shutil.copyfile(vec_h, app_src / "test_vectors.h")

        app.build()

        elf_path = Path(ws_dir) / "mo4_app" / "build" / "mo4_app.elf"
        ps7_init = Path(ws_dir) / "mo4_app" / "_ide" / "psinit" / "ps7_init.tcl"
        print(f"APP_ELF={elf_path}")
        print(f"PS7_INIT={ps7_init}")
    finally:
        vitis.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
