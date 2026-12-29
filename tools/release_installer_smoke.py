"""Real release smoke, called only after a stable GitHub Release exists."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import install as m

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scheduler", action="store_true")
    args = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="Blake Release smoke ") as tmp:
        root = Path(tmp) / "skills"
        script = str(Path(__file__).resolve().parents[1] / "tools/install.py")
        def call(action):
            subprocess.run([sys.executable, script, action, "--skills-dir", str(root)], check=True)
        # The first install uses the actual public Release API and assets, not a mock.
        call("update")
        target = m.Target(root)
        initial = target.state()
        assert initial["active"]["version"] == (target.dest / "VERSION").read_text("utf-8").strip()
        expected = (m.ROOT / "skills" / m.NAME / "VERSION").read_text("utf-8").strip()
        assert initial["active"]["version"] == expected, "Latest Release version differs from checkout"
        call("update")
        assert target.state() == initial, "Repeated remote update changed state"
        assert target.state()["backups"] == []
        print("PASS public Release version, checksum, clean install and repeat update")
        if args.scheduler:
            if sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true":
                raise RuntimeError("Actual scheduler test only allowed on disposable Windows GitHub Actions runner")
            task, _, _ = m.service_names()
            cfg = m.controller() / "config.json"
            if cfg.exists():
                raise RuntimeError("Existing controller state: refusing isolated scheduler test")
            try:
                call("auto-enable")
                subprocess.run(["schtasks", "/Query", "/TN", task], check=True)
                subprocess.run(["schtasks", "/Run", "/TN", task], check=True)
                deadline = time.monotonic() + 100
                while time.monotonic() < deadline:
                    if cfg.exists() and m.read_json(cfg, {}).get("last_result") == "success":
                        break
                    time.sleep(2)
                else:
                    raise RuntimeError("Scheduled execution did not report success")
                assert target.state()["active"] == initial["active"]
                print("PASS hosted Windows Task Scheduler registration and actual scheduled execution")
                stamp = m.read_json(cfg)["last_check"]
                # Re-running auto-run within the window must not change the timestamp.
                subprocess.run([sys.executable, script, "auto-run"], check=True)
                assert m.read_json(cfg)["last_check"] == stamp
                print("PASS daily rate limit after scheduler run")
            finally:
                subprocess.run([sys.executable, script, "auto-disable"], check=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
