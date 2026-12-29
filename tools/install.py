#!/usr/bin/env python3
"""Install Blake UI Motion from an immutable release; standard library, Python 3.9+."""
import argparse
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

NAME = "blake-ui-motion"
REPO = "HZ-hezh/Blake-Skills"
ARCHIVE = NAME + ".zip"
CHECKSUMS = "SHA256SUMS"
API = "https://api.github.com/repos/" + REPO + "/releases/latest"
ROOT = Path(__file__).resolve().parents[1]
LEGACY = {
    "1B6BA63D2A2051D2C4D22A352BA17DA71825A47D43AF08D9B5C01E560DDC78AF": "legacy-ab6e84e",
    "FE47396523DD2CD6ECE019ECB1BE3CF9AB977B706AA285D1D1B126C882D7CE7A": "legacy-86dcfc2",
}
MAX_BYTES = 32 * 1024 * 1024
SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
SHA = re.compile(r"[a-f0-9]{64}$")
KNOWN_DIRS = {"agents", "assets", "references", "examples", "scripts"}
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{x}" for x in range(1, 10)), *(f"LPT{x}" for x in range(1, 10))}

class InstallError(RuntimeError):
    pass

def sha(data):
    return hashlib.sha256(data).hexdigest()

def checked_version(version):
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise InstallError(f"Invalid stable version: {version!r}")
    return tuple(map(int, version.split(".")))

def linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024))

def safe_dir(path):
    if linked(path):
        raise InstallError(f"Link/reparse point refused: {path}")
    if path.exists() and not path.is_dir():
        raise InstallError(f"Not a directory: {path}")

def exists(path):
    return path.exists() or linked(path)

def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)

def read_json(path, default=None):
    if linked(path):
        raise InstallError(f"State link refused: {path}")
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as exc:
        raise InstallError(f"Unreadable state: {path}") from exc

@contextlib.contextmanager
def lock(directory):
    safe_dir(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "lock"
    if linked(path):
        raise InstallError(f"Lock link refused: {path}")
    with path.open("a+b") as f:
        f.seek(0)
        if not f.read(1):
            f.write(b"\0")
            f.flush()
        f.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise InstallError(f"Another installer is running: {directory}") from exc
        try:
            yield
        finally:
            f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_UN)

def tree_digest(path, legacy=False):
    safe_dir(path)
    if not path.is_dir():
        raise InstallError(f"Missing skill: {path}")
    lines = []
    for member in path.rglob("*"):
        if linked(member):
            raise InstallError(f"Local link/refused: {member}")
        if member.is_file():
            data = member.read_bytes()
            if legacy:
                data = data.replace(b"\r\n", b"\n")
            content_hash = sha(data).upper() if legacy else sha(data)
            lines.append(member.relative_to(path).as_posix() + "=" + content_hash)
        elif not member.is_dir():
            raise InstallError(f"Unexpected local entry: {member}")
        elif not legacy:
            lines.append(member.relative_to(path).as_posix() + "/")
    digest = sha("\n".join(sorted(lines, key=str.lower)).encode("utf-8"))
    return digest.upper() if legacy else digest

def verify_checksum(data, sums):
    try:
        entries = [line.split() for line in sums.decode("utf-8").splitlines() if line.strip()]
    except UnicodeDecodeError as exc:
        raise InstallError("Invalid SHA256SUMS") from exc
    found = [parts[0].lower() for parts in entries if len(parts) == 2 and parts[1].lstrip("*") == ARCHIVE]
    if len(found) != 1 or not SHA.fullmatch(found[0]) or sha(data) != found[0]:
        raise InstallError("Release archive checksum mismatch; nothing changed.")

def read_package(data, sums, expected_version=None):
    verify_checksum(data, sums)
    if len(data) > MAX_BYTES:
        raise InstallError("Archive too large.")
    result, lower = {}, set()
    total = 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            if not infos or len(infos) > 512:
                raise InstallError("Unexpected ZIP file count.")
            for info in infos:
                name = info.filename
                p = PurePosixPath(name)
                parts = p.parts
                if (not name or "\\" in name or p.is_absolute() or not parts or parts[0] != NAME
                    or any(c in name for c in ':<>|"*?\0') or any(ord(c) < 32 for c in name)
                    or str(p) != name.rstrip("/") or any(x in ("..", ".") or x.endswith((" ", "."))
                    or x.split(".")[0].upper() in WINDOWS_RESERVED for x in parts)):
                    raise InstallError(f"Unsafe ZIP path: {name}")
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise InstallError(f"Unexpected ZIP special entry: {name}")
                if info.is_dir():
                    if len(parts) == 1 or parts[1] in KNOWN_DIRS:
                        continue
                    raise InstallError(f"Unexpected ZIP directory: {name}")
                if len(parts) < 2 or (len(parts) == 2 and parts[1] not in {"SKILL.md", "VERSION"}) or (len(parts) > 2 and parts[1] not in KNOWN_DIRS):
                    raise InstallError(f"Unexpected ZIP entry: {name}")
                if any(item.startswith(".") for item in parts[1:]):
                    raise InstallError(f"Hidden ZIP entry: {name}")
                relative = "/".join(parts[1:])
                if relative.casefold() in lower:
                    raise InstallError(f"Duplicate ZIP entry: {name}")
                lower.add(relative.casefold())
                total += info.file_size
                if total > MAX_BYTES or info.file_size > 8 * 1024 * 1024:
                    raise InstallError("ZIP exceeds safe limits.")
                result[relative] = z.read(info)
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        if isinstance(exc, InstallError):
            raise
        raise InstallError("Invalid ZIP archive.") from exc
    if not {"SKILL.md", "VERSION"}.issubset(result):
        raise InstallError("ZIP must include SKILL.md and VERSION.")
    try:
        skill_text = result["SKILL.md"].decode("utf-8")
        front = skill_text.split("---", 2)
        if len(front) != 3 or front[0].strip() or not re.search(r"(?m)^name:\s*" + NAME + r"\s*$", front[1]) or not re.search(r"(?m)^description:\s*\S", front[1]):
            raise InstallError("Invalid skill frontmatter.")
        version = result["VERSION"].decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise InstallError("Invalid skill encoding.") from exc
    checked_version(version)
    if expected_version and version != expected_version:
        raise InstallError("Embedded version does not match Release tag.")
    # Detect file/directory collisions including case-insensitive filesystem collisions.
    directories = {}
    for p in result:
        for parent in PurePosixPath(p).parents:
            previous = directories.setdefault(parent.as_posix().casefold(), parent.as_posix())
            if previous != parent.as_posix():
                raise InstallError(f"ZIP directory case collision: {p}")
            if parent.as_posix().casefold() in lower:
                raise InstallError(f"ZIP file/directory collision: {p}")
    return version, result

class SecureRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlparse(newurl)
        if p.scheme != "https" or p.username or p.password or not p.hostname or not (p.hostname == "github.com" or p.hostname == "api.github.com" or p.hostname.endswith(".githubusercontent.com") or p.hostname.endswith(".github.com")):
            raise InstallError("Unexpected release redirect refused.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def download(url, cap):
    req = urllib.request.Request(url, headers={"User-Agent": "Blake-Skills-Installer/1.0", "Accept": "application/vnd.github+json" if url == API else "application/octet-stream"})
    try:
        with urllib.request.build_opener(SecureRedirect()).open(req, timeout=25) as response:
            data = response.read(cap + 1)
    except (OSError, urllib.error.URLError) as exc:
        raise InstallError(f"Release download unavailable ({exc}); existing skill is unchanged.") from exc
    if len(data) > cap:
        raise InstallError("Release asset exceeded safe size.")
    return data

def latest_package():
    try:
        info = json.loads(download(API, 1024 * 1024))
        tag = info["tag_name"]
        if not tag.startswith("v") or info.get("draft") or info.get("prerelease"):
            raise InstallError("No stable published version found.")
        version = tag[1:]
        checked_version(version)
        names = {asset["name"] for asset in info["assets"]}
        if not {ARCHIVE, CHECKSUMS}.issubset(names):
            raise InstallError("Release ZIP/checksum assets missing.")
    except (ValueError, KeyError, TypeError) as exc:
        raise InstallError("Invalid GitHub Release metadata.") from exc
    base = f"https://github.com/{REPO}/releases/download/{tag}/"
    return read_package(download(base + ARCHIVE, MAX_BYTES), download(base + CHECKSUMS, 4096), version)

def local_package(bundle):
    bundle = Path(bundle)
    try:
        return read_package((bundle / ARCHIVE).read_bytes(), (bundle / CHECKSUMS).read_bytes())
    except FileNotFoundError as exc:
        raise InstallError("Local ZIP/checksum missing; use update for the latest GitHub Release, or download a complete release bundle.") from exc

def detection(home):
    return {
        "codex": bool(shutil.which("codex") or (home / ".codex").is_dir()),
        "antigravity": bool(shutil.which("antigravity") or shutil.which("agy") or (home / ".gemini/antigravity").is_dir() or (home / ".gemini/config/skills").is_dir()),
        "claude": bool(shutil.which("claude") or (home / ".claude").is_dir()),
        "cursor": bool(shutil.which("cursor") or shutil.which("grok") or (home / ".cursor").is_dir()),
    }

def root_paths(args, home=None):
    home = home or Path.home()
    if args.skills_dir:
        if args.project or args.target:
            raise InstallError("--skills-dir cannot be combined with --project or --target.")
        return [Path(args.skills_dir).expanduser().absolute()]
    directory = Path(args.project).expanduser().absolute() if args.project else home
    if not directory.is_dir():
        raise InstallError(f"Project directory not found: {directory}")
    detected = detection(home)
    targets = set(args.target or ["auto"])
    if "auto" in targets:
        if len(targets) > 1:
            raise InstallError("Use auto alone or specify explicit targets.")
        targets = {name for name, yes in detected.items() if yes}
        # Existing installation can be recognized when executable is not on PATH.
        if (directory / ".agents/skills" / NAME).is_dir():
            targets.add("shared")
        if (directory / ".claude/skills" / NAME).is_dir():
            targets.add("claude")
        if not targets:
            raise InstallError("No AI client indicators found. Specify --target shared, claude, cursor-legacy or --skills-dir explicitly.")
    paths = set()
    if targets & {"shared", "codex", "antigravity", "cursor"}:
        paths.add(directory / ".agents/skills")
    if "claude" in targets:
        paths.add(directory / ".claude/skills")
    if "cursor-legacy" in targets:
        if directory / ".agents/skills" in paths:
            raise InstallError("Do not combine cursor-legacy with a shared target. Modern Cursor supports the shared directory.")
        paths.add(directory / ".cursor/skills")
    # Known legacy/alternate discovery locations. Never silently remove or duplicate.
    known = [home / ".codex/skills", home / ".gemini/config/skills", home / ".gemini/antigravity/skills",
             home / ".cursor/skills", home / ".agents/skills", home / ".claude/skills",
             home / ".claude/skills/synced"]
    if args.project:
        known += [directory / ".agents/skills", directory / ".claude/skills", directory / ".cursor/skills",
                  directory / ".codex/skills", directory / ".gemini/skills"]
    # Claude uses a separate official path, so its global managed copy is expected
    # when targeting only shared, and vice versa.
    eligible_shared = bool(paths & {directory / ".agents/skills", directory / ".cursor/skills"})
    eligible_claude = directory / ".claude/skills" in paths
    for path in known:
        if path in paths or not exists(path / NAME):
            continue
        if path == home / ".claude/skills" and not eligible_claude:
            continue
        if path in {home / ".agents/skills", home / ".cursor/skills", home / ".codex/skills", home / ".gemini/config/skills", home / ".gemini/antigravity/skills"} and not eligible_shared:
            continue
        if path == home / ".claude/skills/synced" and not eligible_claude:
            continue
        raise InstallError(f"Another discoverable copy exists: {path / NAME}. Resolve duplicates manually or select its exact --skills-dir.")
    return sorted(paths, key=str)

class Target:
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.dest = self.root / NAME
        # Same filesystem as skills root; do not place backup inside discovery path.
        self.store = self.root.parent / ".blake-skills" / ("managed-" + sha(str(self.root).encode())[:16])
        self.statefile = self.store / "state.json"
        self.journal = self.store / "journal.json"
        self.backups = self.store / "backups"

    def prepare(self):
        safe_dir(self.root.parent)
        safe_dir(self.root)
        safe_dir(self.root.parent / ".blake-skills")
        safe_dir(self.store)
        self.root.mkdir(parents=True, exist_ok=True)
        self.store.mkdir(parents=True, exist_ok=True)

    def state(self):
        return read_json(self.statefile, {"active": None, "backups": [], "hold": False})

    def current(self):
        if not exists(self.dest):
            return None
        safe_dir(self.dest)
        dig = tree_digest(self.dest)
        current = self.state().get("active")
        if current and current.get("digest") == dig:
            return dict(current)
        old = tree_digest(self.dest, legacy=True)
        if old in LEGACY:
            return {"version": LEGACY[old], "digest": dig}
        prior = self.root.parent / ".blake-skills" / (NAME + ".sha256")
        if prior.is_file() and not linked(prior) and prior.read_text("utf-8").strip().upper() == old:
            return {"version": "legacy-managed", "digest": dig}
        return {"version": "unknown/local-modified", "digest": dig}

    def snapshot_dir(self, path):
        if not exists(path):
            return None
        return tree_digest(path)

    def recover(self, allow_unexpected=False):
        pending = read_json(self.journal)
        if not pending:
            return
        # Only paths created in this store; do not trust arbitrary path strings.
        backup_id = pending.get("backup")
        if backup_id and not re.fullmatch(r"[a-f0-9]{32}", backup_id):
            raise InstallError("Invalid recovery journal; inspect manually.")
        saved = self.backups / backup_id if backup_id else None
        old = pending.get("old")
        new = pending.get("new")
        current = self.snapshot_dir(self.dest)
        old_digest = old["digest"] if old else None
        new_digest = new["digest"] if new else None
        if current == new_digest and self.state() == pending["next_state"]:
            self.journal.unlink()
            return
        # Roll back a partially completed transaction, preserving unexpected edits.
        if current not in {old_digest, new_digest, None} and not allow_unexpected:
            raise InstallError(f"Pending recovery found unexpected changes at {self.dest}; manual review required.")
        if current != old_digest:
            if old and (not saved or self.snapshot_dir(saved) != old_digest):
                raise InstallError(f"Recovery backup unavailable: {saved}")
            if current is not None:
                shutil.move(str(self.dest), str(self.store / ("recovery-" + uuid.uuid4().hex)))
            if old:
                saved.rename(self.dest)
        atomic_json(self.statefile, pending["prior_state"])
        self.journal.unlink()

    def stage(self, payload):
        directory = Path(tempfile.mkdtemp(prefix="stage-", dir=self.store))
        for name, data in payload.items():
            dst = directory.joinpath(*PurePosixPath(name).parts)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        return directory

    def verify_clean(self):
        current = self.current()
        if current and current["version"] == "unknown/local-modified":
            raise InstallError(f"Local changes or unknown copy. Kept intact: {self.dest}. Export/compare changes before retrying.")
        return current

    def swap(self, old, new, staged, hold=False, remove_backup=None):
        prior = self.state()
        backup_id = uuid.uuid4().hex if old else None
        backup = self.backups / backup_id if backup_id else None
        backups = list(prior.get("backups", []))
        if remove_backup:
            backups = [item for item in backups if item["id"] != remove_backup]
        if old:
            backups.append(dict(old, id=backup_id))
        next_state = {"active": new, "backups": backups, "hold": hold}
        if self.snapshot_dir(self.dest) != (old["digest"] if old else None):
            raise InstallError("Skill changed during update; nothing changed.")
        if old:
            safe_dir(self.backups)
            self.backups.mkdir(exist_ok=True)
        pending = {"old": old, "new": new, "backup": backup_id, "prior_state": prior, "next_state": next_state}
        atomic_json(self.journal, pending)
        try:
            if old:
                self.dest.rename(backup)
            if new:
                staged.rename(self.dest)
                if tree_digest(self.dest) != new["digest"]:
                    raise InstallError("Post-install verification failed.")
            atomic_json(self.statefile, next_state)
            self.journal.unlink()
        except Exception:
            # Our attempted swap failed: preserve unexpected replacement in a
            # recovery folder before restoring the verified previous snapshot.
            self.recover(allow_unexpected=True)
            raise
        return pending

    def reverse(self, pending):
        # Roll back earlier target if a later target fails in this multi-target run.
        atomic_json(self.journal, pending)
        atomic_json(self.statefile, pending["prior_state"])
        self.recover()

def perform(roots, action, package=None, automatic=False):
    """Lock all selected roots, verify all preconditions, then apply swaps."""
    targets = [Target(p) for p in sorted(set(roots), key=str)]
    stages, completed, plans = [], [], []
    with contextlib.ExitStack() as context:
        for target in targets:
            target.prepare()
            context.enter_context(lock(target.store))
            target.recover()
        try:
            for target in targets:
                state = target.state()
                current = target.current()
                if automatic and (state.get("hold") or current is None):
                    print(f"Skipped held or uninstalled skill: {target.dest}")
                    continue
                if action in ("install", "update"):
                    version, payload = package
                    stage = target.stage(payload)
                    stages.append(stage)
                    new = {"version": version, "digest": tree_digest(stage)}
                    if current and current["digest"] == new["digest"]:
                        if state.get("active") != new or state.get("hold"):
                            atomic_json(target.statefile, dict(state, active=new, hold=False))
                        print(f"Already current v{version}: {target.dest}")
                        continue
                    current = target.verify_clean()
                    if current and SEMVER.fullmatch(current["version"]):
                        old_version = checked_version(current["version"])
                        if checked_version(version) <= old_version:
                            raise InstallError(f"Refusing downgrade or changed same-version release at {target.dest}; use rollback for older versions.")
                    plans.append((target, current, new, stage, False, None))
                elif action == "uninstall":
                    current = target.verify_clean()
                    if current:
                        plans.append((target, current, None, None, True, None))
                    else:
                        print(f"Not installed: {target.dest}")
                elif action == "rollback":
                    current = target.verify_clean()
                    if not state.get("backups"):
                        raise InstallError(f"No managed backup for {target.dest}")
                    item = state["backups"][-1]
                    backup_id = item["id"]
                    if not re.fullmatch(r"[a-f0-9]{32}", backup_id):
                        raise InstallError("Invalid backup ID.")
                    backup = target.backups / backup_id
                    if target.snapshot_dir(backup) != item["digest"]:
                        raise InstallError("Backup was modified; rollback cancelled.")
                    stage = Path(tempfile.mkdtemp(prefix="stage-", dir=target.store))
                    stages.append(stage)
                    shutil.copytree(backup, stage, dirs_exist_ok=True)
                    restored = {"version": item["version"], "digest": item["digest"]}
                    plans.append((target, current, restored, stage, True, backup_id))
            for target, old, new, staged, hold, remove in plans:
                completed.append((target, target.swap(old, new, staged, hold, remove)))
                print(f"{action}: {target.dest} -> {new['version'] if new else 'not installed'}")
                if old:
                    print(f"Backup: {target.backups/completed[-1][1]['backup']}")
        except Exception:
            for target, pending in reversed(completed):
                target.reverse(pending)
            raise
        finally:
            for stage in stages:
                if stage.is_dir():
                    shutil.rmtree(stage)

def controller(home=None):
    return (home or Path.home()) / ".blake-skills" / (NAME + "-auto")

def service_names(home=None):
    suffix = sha(str(home or Path.home()).encode())[:8]
    return "BlakeSkills-UI-Motion-" + suffix, "com.blake.skills.ui-motion", "blake-ui-motion-update"

def checked_run(command):
    try:
        return subprocess.run(command, check=True, text=True, capture_output=True, timeout=30)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise InstallError(f"User scheduler unavailable: {command[0]} ({exc}). Use manual update; no elevation attempted.") from exc

def systemd_quote(value):
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'

def configure_schedule(enable, directory, home=None, platform=None, managed=False):
    home = home or Path.home()
    platform = platform or sys.platform
    task, label, service = service_names(home)
    runner = directory / "install.py"
    python = str(Path(sys.executable).absolute())
    if any(c in str(value) for value in (runner, python) for c in "\r\n"):
        raise InstallError("Scheduler path contains a line break.")
    if platform == "win32":
        query = subprocess.run(["schtasks", "/Query", "/TN", task], capture_output=True, check=False, timeout=30)
        if enable:
            if query.returncode == 0 and not managed:
                raise InstallError("A same-named scheduler task already exists; inspect it first.")
            command = subprocess.list2cmdline([python, str(runner), "auto-run"])
            args = ["schtasks", "/Create", "/SC", "DAILY", "/ST", "09:00", "/TN", task, "/TR", command, "/RL", "LIMITED", "/IT"]
            checked_run(args + (["/F"] if managed else []))
        elif query.returncode == 0:
            if not managed:
                raise InstallError("Refusing to delete an unowned scheduler task.")
            checked_run(["schtasks", "/Delete", "/TN", task, "/F"])
    elif platform == "darwin":
        plist = home / "Library/LaunchAgents" / (label + ".plist")
        domain = f"gui/{os.getuid()}"
        if enable:
            if exists(plist) and not managed:
                raise InstallError(f"Existing scheduler file not owned: {plist}")
            if managed and plist.exists():
                subprocess.run(["launchctl", "bootout", domain, str(plist)], check=False, capture_output=True, timeout=30)
            plist.parent.mkdir(parents=True, exist_ok=True)
            plist.write_bytes(plistlib.dumps({"Label": label, "ProgramArguments": [python, str(runner), "auto-run"],
                "StartCalendarInterval": {"Hour": 9, "Minute": 0}, "StandardOutPath": str(directory / "auto.log"),
                "StandardErrorPath": str(directory / "auto.log")}))
            try:
                checked_run(["launchctl", "bootstrap", domain, str(plist)])
            except Exception:
                plist.unlink(missing_ok=True)
                raise
        elif plist.exists():
            if not managed:
                raise InstallError("Refusing to remove an unowned LaunchAgent.")
            checked_run(["launchctl", "bootout", domain, str(plist)])
            plist.unlink()
    elif platform.startswith("linux"):
        unit_dir = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "systemd/user"
        svc, timer = unit_dir / (service + ".service"), unit_dir / (service + ".timer")
        if enable:
            if (exists(svc) or exists(timer)) and not managed:
                raise InstallError("Existing scheduler unit not owned; inspect it first.")
            checked_run(["systemctl", "--user", "show-environment"])
            unit_dir.mkdir(parents=True, exist_ok=True)
            svc.write_text("[Unit]\nDescription=Blake skill release update\n[Service]\nType=oneshot\nExecStart=" + " ".join(map(systemd_quote, [python, runner, "auto-run"])) + "\n", "utf-8")
            timer.write_text("[Unit]\nDescription=Daily Blake skill update\n[Timer]\nOnCalendar=daily\nPersistent=true\n[Install]\nWantedBy=timers.target\n", "utf-8")
            try:
                checked_run(["systemctl", "--user", "daemon-reload"])
                checked_run(["systemctl", "--user", "enable", "--now", timer.name])
            except Exception:
                svc.unlink(missing_ok=True)
                timer.unlink(missing_ok=True)
                raise
        elif svc.exists() or timer.exists():
            if not managed:
                raise InstallError("Refusing to remove an unowned systemd timer.")
            checked_run(["systemctl", "--user", "disable", "--now", timer.name])
            svc.unlink(missing_ok=True)
            timer.unlink(missing_ok=True)
            checked_run(["systemctl", "--user", "daemon-reload"])
    else:
        raise InstallError("No automatic scheduler adapter for this OS. Use manual update.")

def auto_enable(roots, home=None):
    directory = controller(home)
    directory.mkdir(parents=True, exist_ok=True)
    with lock(directory):
        config_path = directory / "config.json"
        existing = read_json(config_path, {})
        for root in roots:
            t = Target(root)
            if not t.state().get("active") or not exists(t.dest):
                raise InstallError(f"Install a managed release before enabling automatic update: {t.dest}")
            t.verify_clean()
        # Stable runner survives deletion/movement of unpacked installer bundle.
        source = Path(__file__).resolve()
        runner = directory / "install.py"
        if source != runner:
            shutil.copy2(source, runner)
        all_roots = sorted(set(existing.get("roots", []) if existing.get("enabled") else []) | {str(p) for p in roots})
        # Schedule only when explicitly enabled; if already owned, refresh adapter.
        configure_schedule(True, directory, home=home, managed=bool(existing.get("owned")))
        atomic_json(config_path, dict(existing, roots=all_roots, enabled=True, owned=True))
        print("Automatic updates enabled (at most once per 24 hours, user scheduler).")

def auto_disable(home=None):
    directory = controller(home)
    if not directory.exists():
        print("Automatic updates are off.")
        return
    with lock(directory):
        path = directory / "config.json"
        existing = read_json(path, {})
        if not existing:
            print("Automatic updates are off.")
            return
        # Turn off network activity first, even if OS scheduler removal fails.
        atomic_json(path, dict(existing, enabled=False))
        if existing.get("owned"):
            configure_schedule(False, directory, home=home, managed=True)
            atomic_json(path, dict(existing, enabled=False, owned=False))
        print("Automatic updates disabled.")

def auto_run(home=None, now=None):
    directory = controller(home)
    if not directory.exists():
        print("Automatic updates are off.")
        return
    with lock(directory):
        path = directory / "config.json"
        cfg = read_json(path, {})
        if not cfg.get("enabled"):
            print("Automatic updates are off.")
            return
        now = time.time() if now is None else now
        if now - float(cfg.get("last_check", 0)) < 86400:
            print("Already checked within 24 hours.")
            return
        # Stamp BEFORE request, even on network error: no retry storm.
        cfg["last_check"] = now
        atomic_json(path, cfg)
        roots = [Path(p) for p in cfg.get("roots", []) if (Path(p) / NAME).is_dir() and not Target(Path(p)).state().get("hold")]
        if not roots:
            print("No installed automatic update targets (uninstalled or held).")
            cfg["last_result"] = "no active targets"
            atomic_json(path, cfg)
            return
        try:
            perform(roots, "update", latest_package(), automatic=True)
            result = "success"
        except (InstallError, OSError) as exc:
            result = str(exc)
            print(result, file=sys.stderr)
        cfg["last_result"] = result
        atomic_json(path, cfg)

def status(roots):
    for root in roots:
        target = Target(root)
        current = target.current()
        state = target.state()
        print(str(target.dest) + ": " + (current["version"] if current else "not installed")
              + (" (automatic update held)" if state.get("hold") else "")
              + f"; backups={len(state.get('backups', []))}")
    cfg = read_json(controller() / "config.json", {})
    print("Automatic updates: " + ("enabled" if cfg.get("enabled") else "disabled"))
    if cfg.get("last_check"):
        print("Last check:", dt.datetime.fromtimestamp(cfg["last_check"], dt.timezone.utc).isoformat(), cfg.get("last_result", ""))

def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="install", choices=["install", "update", "status", "rollback", "uninstall", "auto-enable", "auto-disable", "auto-run"])
    parser.add_argument("--target", choices=["auto", "shared", "codex", "antigravity", "claude", "cursor", "cursor-legacy"], action="append", help="Default: detect installed-client indicators; shared is an explicit common skill location.")
    parser.add_argument("--project", help="Install in this existing project directory, not globally.")
    parser.add_argument("--skills-dir", help="Exact skill root; bypass client detection (not combined with target/project).")
    parser.add_argument("--bundle", type=Path, default=ROOT, help="Offline source directory containing ZIP and checksum (install only).")
    return parser

def main(argv=None):
    args = make_parser().parse_args(argv)
    if args.action == "auto-disable":
        auto_disable()
    elif args.action == "auto-run":
        auto_run()
    else:
        roots = root_paths(args)
        if args.action == "auto-enable":
            auto_enable(roots)
        elif args.action == "status":
            detected = detection(Path.home())
            print("Client indicators:", ", ".join(name for name, yes in detected.items() if yes) or "none", "(not runtime verification)")
            status(roots)
        else:
            package = local_package(args.bundle) if args.action == "install" else latest_package() if args.action == "update" else None
            perform(roots, args.action, package)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (InstallError, OSError) as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(1)
