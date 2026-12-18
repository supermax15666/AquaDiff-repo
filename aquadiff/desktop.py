"""Standalone native desktop application launcher for AquaDiff-Bench v1.1.

Starts the local zero-LLM deterministic workbench server on a free loopback port
and opens it in a dedicated frameless native app window (Microsoft Edge / Chrome
App Mode with an isolated portable profile), eliminating .NET/CLR DLL issues across
Windows 10/11 machines while preserving persistent localStorage preferences, native
CSV/JSON/SVG downloads, and clean automatic server shutdown when the window closes.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path
from urllib import request as urlreq

from aquadiff import __version__
from aquadiff.web.server import create_server


def _profile_dir() -> Path | None:
    """Pick a writable directory for persistent app profile/localStorage."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "user_data")
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        candidates.append(Path(local_app) / "AquaDiff-Bench" / "profile")
    candidates.append(Path(tempfile.gettempdir()) / "AquaDiff-Bench-profile")

    for path in candidates:
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return path
        except OSError:
            continue
    return None


def _find_app_browser() -> str | None:
    """Locate Microsoft Edge or Google Chrome for standalone frameless --app mode."""
    candidates: list[str] = []
    if sys.platform == "win32":
        pf86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
        pf = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        lad = os.environ.get("LOCALAPPDATA", "")
        candidates.extend(
            [
                str(Path(pf86) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
                str(Path(pf) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
                str(Path(pf) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(pf86) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(lad) / "Google" / "Chrome" / "Application" / "chrome.exe"),
            ]
        )
    for name in ("msedge", "microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    for path in candidates:
        if path and Path(path).is_file():
            return path
    return None


def _run_self_test(port: int) -> int:
    """Verify embedded frozen assets, HTTP endpoints, and desktop browser availability."""
    base = f"http://127.0.0.1:{port}"
    with urlreq.urlopen(f"{base}/api/health", timeout=10) as resp:
        health = json.loads(resp.read().decode("utf-8"))
    assert health.get("status") == "ok", f"Unexpected health payload: {health}"

    with urlreq.urlopen(f"{base}/api/meta", timeout=10) as resp:
        meta = json.loads(resp.read().decode("utf-8"))
    assert meta.get("total_records") == 785, f"Expected 785 records, got {meta.get('total_records')}"

    q_req = urlreq.Request(
        f"{base}/api/query",
        data=json.dumps(
            {
                "system": "NaCl-H2O",
                "temperature": 25.0,
                "temperature_unit": "C",
                "concentration": 1.0,
                "concentration_unit": "mol/L",
            }
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlreq.urlopen(q_req, timeout=10) as resp:
        q_out = json.loads(resp.read().decode("utf-8"))
    assert q_out["route_result"]["route"] == "db_hit"
    assert abs(q_out["final"]["diffusion_1e9_m2_s"] - 1.483) < 1e-3

    # Verify ML unpickling & prediction for ALL FOUR electrolyte systems
    for sys_id, t_k, c_m in [
        ("NaCl-H2O", 323.15, 1.5),
        ("KCl-H2O", 310.0, 1.5),
        ("LiCl-H2O", 305.0, 2.5),
        ("CaCl2-H2O", 305.11, 3.317),
    ]:
        ml_req = urlreq.Request(
            f"{base}/api/query",
            data=json.dumps(
                {
                    "system": sys_id,
                    "temperature": t_k,
                    "temperature_unit": "K",
                    "concentration": c_m,
                    "concentration_unit": "mol/L",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlreq.urlopen(ml_req, timeout=15) as resp:
            ml_out = json.loads(resp.read().decode("utf-8"))
        assert ml_out["route_result"]["route"] == "ml", f"{sys_id} expected ml, got {ml_out}"
        assert ml_out["final"]["diffusion_1e9_m2_s"] > 0

    b_req = urlreq.Request(
        f"{base}/api/batch",
        data=json.dumps({"preset": "fo_57"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlreq.urlopen(b_req, timeout=15) as resp:
        b_out = json.loads(resp.read().decode("utf-8"))
    assert b_out["summary"]["total"] == 57
    assert b_out["summary"]["db_hit"] == 19
    assert b_out["summary"]["ml"] == 38

    browser = _find_app_browser() or "default-webbrowser"
    print(
        f"SELF-TEST PASS: AquaDiff-Bench v{__version__} | "
        f"records={meta['total_records']} | NaCl(25C,1M)={q_out['final']['diffusion_1e9_m2_s']} | "
        f"ALL-4-ML=OK | FO-57=57/57 | app_shell={Path(browser).name}"
    )
    return 0


def _clean_env_for_browser() -> dict[str, str]:
    """Strip PyInstaller _MEIPASS / _internal entries from PATH so Edge loads its own DLLs."""
    env = dict(os.environ)
    meipass = str(getattr(sys, "_MEIPASS", "") or "").rstrip("\\/").lower()
    exe_dir = (
        str(Path(sys.executable).resolve().parent).rstrip("\\/").lower()
        if getattr(sys, "frozen", False)
        else ""
    )
    if "PATH" in env:
        cleaned = []
        for entry in env["PATH"].split(os.pathsep):
            norm = entry.strip().rstrip("\\/").lower()
            if not norm:
                continue
            if meipass and (norm == meipass or norm.startswith(meipass + os.sep)):
                continue
            if exe_dir and (norm == exe_dir or norm.startswith(exe_dir + os.sep)):
                continue
            cleaned.append(entry)
        env["PATH"] = os.pathsep.join(cleaned)
    for k in list(env):
        if k.startswith("_PYI_") or k in ("_MEIPASS2", "PYTHONHOME", "PYTHONPATH"):
            env.pop(k, None)
    return env


DESKTOP_DEFAULT_PORT = 18317


def launch_desktop(
    base_url: str = "http://127.0.0.1:1234/v1",
    model: str = "qwen3-4b-instruct-2507",
    api_key: str | None = None,
    self_test: bool = False,
) -> int:
    # In PyInstaller console=False builds, stdout/stderr can be None; guard against library writes
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    profile = None if self_test else _profile_dir()
    config_path = (profile / "config.json") if profile is not None else None

    # Use a fixed loopback port so browser localStorage (chat history, theme, language,
    # layout prefs) always shares the exact same origin across restarts; fall back to an
    # ephemeral port only if DESKTOP_DEFAULT_PORT is already occupied by another instance.
    bind_port = 0 if self_test else DESKTOP_DEFAULT_PORT
    try:
        server, state = create_server(
            host="127.0.0.1",
            port=bind_port,
            base_url=base_url,
            model=model,
            api_key=api_key,
            config_path=config_path,
            use_saved_config=not self_test,
        )
    except OSError:
        server, state = create_server(
            host="127.0.0.1",
            port=0,
            base_url=base_url,
            model=model,
            api_key=api_key,
            config_path=config_path,
            use_saved_config=not self_test,
        )
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    try:
        if self_test:
            return _run_self_test(port)

        browser = _find_app_browser()
        if browser:
            cmd = [
                browser,
                f"--app={url}",
                "--window-size=1360,860",
                "--no-first-run",
                "--no-default-browser-check",
                "--no-proxy-server",
            ]
            dbg_port = os.environ.get("AQUADIFF_DEBUG_PORT", "").strip()
            if dbg_port:
                cmd.append(f"--remote-debugging-port={dbg_port}")
            if profile is not None:
                cmd.append(f"--user-data-dir={profile}")
            popen_kwargs: dict[str, object] = {
                "env": _clean_env_for_browser(),
                "cwd": str(Path(browser).resolve().parent),
                "stdin": subprocess.DEVNULL,
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
                "close_fds": True,
            }
            if sys.platform == "win32":
                # Launch via signed Windows cmd.exe (hidden) using explicit cmd /c ""exe" args"
                # quoting so paths with spaces are preserved and Edge does not inherit
                # PyInstaller's unsigned bootloader context or invalid GUI std handles.
                inner = subprocess.list2cmdline(cmd)
                cmdline = f'cmd.exe /c "{inner}"'
                popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
                proc = subprocess.Popen(cmdline, **popen_kwargs)  # type: ignore[arg-type]
            else:
                proc = subprocess.Popen(cmd, **popen_kwargs)  # type: ignore[arg-type]
            proc.wait()
            return 0

        # Fallback if neither Edge nor Chrome is installed
        webbrowser.open(url)
        srv_thread.join()
        return 0
    finally:
        server.shutdown()
        server.server_close()
        state.tools.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AquaDiff-Bench Desktop Application")
    parser.add_argument("--base-url", default=os.environ.get("AQUADIFF_BASE_URL", "http://127.0.0.1:1234/v1"))
    parser.add_argument("--model", default=os.environ.get("AQUADIFF_MODEL", "qwen3-4b-instruct-2507"))
    parser.add_argument("--api-key", default=os.environ.get("AQUADIFF_API_KEY"))
    parser.add_argument("--self-test", action="store_true", help="Run headless verification and exit")
    args = parser.parse_args(argv)
    return launch_desktop(
        base_url=args.base_url,
        model=args.model,
        api_key=args.api_key,
        self_test=args.self_test,
    )


if __name__ == "__main__":
    raise SystemExit(main())
