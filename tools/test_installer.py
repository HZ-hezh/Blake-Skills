import argparse
import io
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import install as m

def packed(version="1.0.0", title="first", extra=()):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(m.NAME + "/SKILL.md", "---\nname: blake-ui-motion\ndescription: Test skill\n---\n" + title)
        z.writestr(m.NAME + "/VERSION", version + "\n")
        z.writestr(m.NAME + "/references/motion.md", "motion reference\n")
        for name, data in extra:
            z.writestr(name, data)
    data = buffer.getvalue()
    return data, (m.sha(data) + "  " + m.ARCHIVE + "\n").encode()

def package(*args, **kwargs):
    return m.read_package(*packed(*args, **kwargs))

def loaded(target):
    return m.Target(target).current()["version"]

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="Blake Skills QA ")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "first/skills"
        self.other = self.base / "second/skills"
        self.v1, self.v2 = package(), package("1.1.0", "second")
        self.target = m.Target(self.root)

    def install(self, root=None, p=None):
        m.perform([root or self.root], "install", p or self.v1)

    def test_real_shell_fresh_install_and_repeat(self):
        bundle = self.base / "bundle"
        bundle.mkdir()
        archive, checksums = packed()
        (bundle / m.ARCHIVE).write_bytes(archive)
        (bundle / m.CHECKSUMS).write_bytes(checksums)
        cmd = [sys.executable, str(m.ROOT / "tools/install.py"), "install", "--skills-dir", str(self.root), "--bundle", str(bundle)]
        subprocess.run(cmd, check=True, capture_output=True)
        st = self.target.state()
        subprocess.run(cmd, check=True, capture_output=True)
        self.assertEqual(st, self.target.state())
        self.assertEqual(loaded(self.root), "1.0.0")
        self.assertEqual(st["backups"], [])

    def test_actual_packaged_skill_when_available(self):
        if not (m.ROOT / m.CHECKSUMS).exists():
            self.skipTest("Release bundle not yet built")
        version, payload = m.local_package(m.ROOT)
        m.perform([self.root], "install", (version, payload))
        self.assertEqual({p.relative_to(self.target.dest).as_posix() for p in self.target.dest.rglob("*") if p.is_file()}, set(payload))
        for relative, data in payload.items():
            self.assertEqual((self.target.dest / relative).read_bytes(), data)

    def test_legacy_both_known_commits(self):
        for ref, root in zip(("ab6e84e", "86dcfc2"), (self.root, self.other)):
            dest = m.Target(root).dest
            dest.mkdir(parents=True)
            before = {}
            prefix = "skills/" + m.NAME + "/"
            try:
                paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", ref, prefix], cwd=m.ROOT).decode().splitlines()
            except (OSError, subprocess.CalledProcessError):
                self.skipTest("Repository history unavailable")
            for source in paths:
                rel = source[len(prefix):]
                file = dest / rel
                file.parent.mkdir(parents=True, exist_ok=True)
                before[rel] = subprocess.check_output(["git", "show", ref + ":" + source], cwd=m.ROOT)
                file.write_bytes(before[rel])
            self.assertEqual(loaded(root), "legacy-" + ref)
            m.perform([root], "update", self.v1)
            target = m.Target(root)
            self.assertEqual(loaded(root), "1.0.0")
            backup = target.backups / target.state()["backups"][-1]["id"]
            self.assertEqual({rel: (backup / rel).read_bytes() for rel in before}, before)

    def test_upgrade_rollback_uninstall_and_automatic_hold(self):
        self.install()
        exact = m.tree_digest(self.target.dest)
        m.perform([self.root], "update", self.v2)
        self.assertEqual(loaded(self.root), "1.1.0")
        self.assertEqual(len(self.target.state()["backups"]), 1)
        m.perform([self.root], "rollback")
        self.assertEqual(loaded(self.root), "1.0.0")
        self.assertEqual(exact, m.tree_digest(self.target.dest))
        self.assertTrue(self.target.state()["hold"])
        m.perform([self.root], "update", self.v2, automatic=True)
        self.assertEqual(loaded(self.root), "1.0.0")
        m.perform([self.root], "update", self.v2)
        self.assertFalse(self.target.state()["hold"])
        m.perform([self.root], "uninstall")
        self.assertFalse(self.target.dest.exists())
        m.perform([self.root], "update", self.v2, automatic=True)
        self.assertFalse(self.target.dest.exists())
        m.perform([self.root], "rollback")
        self.assertEqual(loaded(self.root), "1.1.0")

    def test_local_edit_and_untracked_copy_are_preserved(self):
        self.install()
        local = self.target.dest / "SKILL.md"
        local.write_text("customized", encoding="utf-8")
        before = local.read_bytes()
        for action in ("install", "update", "rollback", "uninstall"):
            with self.assertRaisesRegex(m.InstallError, "Local changes|unknown copy"):
                m.perform([self.root], action, self.v2)
            self.assertEqual(local.read_bytes(), before)
        second = m.Target(self.other)
        second.dest.mkdir(parents=True)
        (second.dest / "SKILL.md").write_text("manual file", encoding="utf-8")
        with self.assertRaises(m.InstallError):
            m.perform([self.other], "install", self.v1)
        self.assertEqual((second.dest / "SKILL.md").read_text("utf-8"), "manual file")

    def test_modified_backup_is_refused(self):
        self.install()
        m.perform([self.root], "update", self.v2)
        backup = self.target.backups / self.target.state()["backups"][-1]["id"]
        (backup / "SKILL.md").write_text("custom", encoding="utf-8")
        with self.assertRaisesRegex(m.InstallError, "Backup was modified"):
            m.perform([self.root], "rollback")
        self.assertEqual(loaded(self.root), "1.1.0")

    def test_same_version_content_change_and_downgrade_refused(self):
        self.install(p=self.v2)
        for content in (self.v1, package("1.1.0", "modified release")):
            with self.assertRaisesRegex(m.InstallError, "downgrade|same-version"):
                m.perform([self.root], "update", content)
            self.assertEqual(loaded(self.root), "1.1.0")

    def test_wrong_checksum_and_archive_traversal(self):
        data, sums = packed()
        with self.assertRaisesRegex(m.InstallError, "checksum"):
            m.read_package(data + b"tampered", sums)
        for path in (m.NAME + "/references/../../evil", "/absolute", m.NAME + "/assets/CON.txt", m.NAME + "/assets/.git/config", m.NAME + "/references/MOTION.md"):
            with self.subTest(path=path), self.assertRaises(m.InstallError):
                m.read_package(*packed(extra=[(path, "bad")]))
        info = zipfile.ZipInfo(m.NAME + "/assets/symlink")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaises(m.InstallError):
            m.read_package(*packed(extra=[(info, "bad")]))

    def test_tag_version_must_match_release_and_stable(self):
        data, sums = packed()
        with self.assertRaisesRegex(m.InstallError, "Release tag"):
            m.read_package(data, sums, expected_version="1.2.3")
        for v in ("x", "1.0.0-beta", "01.0.0"):
            with self.assertRaises(m.InstallError):
                m.read_package(*packed(v))

    def test_fixed_release_fetch_identity_and_offline_preservation(self):
        self.install()
        data, sums = packed("1.1.0", "second")
        metadata = json.dumps({"tag_name": "v1.1.0", "draft": False, "prerelease": False, "assets": [{"name": m.ARCHIVE}, {"name": m.CHECKSUMS}]}).encode()
        with mock.patch.object(m, "download", side_effect=[metadata, data, sums]) as get:
            m.perform([self.root], "update", m.latest_package())
            self.assertEqual(get.call_args_list[0].args[0], m.API)
            self.assertEqual(get.call_args_list[1].args[0], "https://github.com/HZ-hezh/Blake-Skills/releases/download/v1.1.0/" + m.ARCHIVE)
            self.assertEqual(get.call_args_list[2].args[0], "https://github.com/HZ-hezh/Blake-Skills/releases/download/v1.1.0/" + m.CHECKSUMS)
        before = m.tree_digest(self.target.dest)
        with mock.patch.object(m, "download", side_effect=m.InstallError("offline")):
            with self.assertRaises(m.InstallError):
                m.perform([self.root], "update", m.latest_package())
        self.assertEqual(m.tree_digest(self.target.dest), before)

    def test_failure_write_state_rolls_back(self):
        self.install()
        before = self.target.state()
        old = m.tree_digest(self.target.dest)
        actual = m.atomic_json
        failed = False
        def write(path, value):
            nonlocal failed
            if path == self.target.statefile and value.get("active", {}).get("version") == "1.1.0" and not failed:
                failed = True
                raise OSError("Injected state write failure")
            return actual(path, value)
        with mock.patch.object(m, "atomic_json", side_effect=write), self.assertRaisesRegex(OSError, "Injected"):
            m.perform([self.root], "update", self.v2)
        self.assertEqual(m.tree_digest(self.target.dest), old)
        self.assertEqual(self.target.state(), before)
        self.assertFalse(self.target.journal.exists())

    def test_failure_second_target_rolls_back_first(self):
        m.perform([self.root, self.other], "install", self.v1)
        before = self.target.state()
        actual = m.Target.swap
        def swap(target, *args, **kwargs):
            if target.root == self.other:
                raise OSError("second failed")
            return actual(target, *args, **kwargs)
        with mock.patch.object(m.Target, "swap", swap), self.assertRaises(OSError):
            m.perform([self.root, self.other], "update", self.v2)
        self.assertEqual(loaded(self.root), "1.0.0")
        self.assertEqual(loaded(self.other), "1.0.0")
        self.assertEqual(self.target.state(), before)

    def test_interrupted_rename_journal_recovers(self):
        self.install()
        before = self.target.state()
        backup_id = "1" * 32
        backup = self.target.backups / backup_id
        backup.parent.mkdir()
        new = {"version": "1.1.0", "digest": "new"}
        pending = {"old": before["active"], "new": new, "backup": backup_id, "prior_state": before, "next_state": {"active": new, "backups": [], "hold": False}}
        m.atomic_json(self.target.journal, pending)
        self.target.dest.rename(backup)
        m.perform([self.root], "install", self.v1)
        self.assertEqual(self.target.state(), before)
        self.assertEqual(loaded(self.root), "1.0.0")
        self.assertFalse(self.target.journal.exists())

    def test_detection_single_shared_root_and_conflicts(self):
        home = self.base / "home"
        home.mkdir()
        with mock.patch.object(m, "detection", return_value={"codex": True, "antigravity": True, "cursor": True, "claude": True}):
            args = m.make_parser().parse_args(["status"])
            self.assertEqual(set(m.root_paths(args, home)), {home / ".agents/skills", home / ".claude/skills"})
            (home / ".gemini/config/skills" / m.NAME).mkdir(parents=True)
            with self.assertRaisesRegex(m.InstallError, "Another discoverable copy"):
                m.root_paths(args, home)

    def test_project_scope_and_explicit_path(self):
        project = self.base / "project"
        project.mkdir()
        args = m.make_parser().parse_args(["install", "--project", str(project), "--target", "shared"])
        self.assertEqual(m.root_paths(args, self.base), [project / ".agents/skills"])
        args = m.make_parser().parse_args(["install", "--skills-dir", str(self.root)])
        self.assertEqual(m.root_paths(args, self.base), [self.root])

    def test_auto_scheduler_opt_in_and_rate_limit(self):
        self.install()
        home = self.base / "home"
        home.mkdir()
        with mock.patch.object(m, "configure_schedule") as schedule:
            m.auto_run(home=home, now=100000)
            schedule.assert_not_called()
            m.auto_enable([self.root], home=home)
            self.assertTrue(schedule.call_args.args[0])
            cfg_path = m.controller(home) / "config.json"
            self.assertTrue(cfg_path.exists())
            with mock.patch.object(m, "latest_package", return_value=self.v2) as fetch:
                m.auto_run(home=home, now=100000)
                m.auto_run(home=home, now=100000 + 86399)
                fetch.assert_called_once()
                self.assertEqual(loaded(self.root), "1.1.0")
            with mock.patch.object(m, "latest_package", side_effect=m.InstallError("offline")) as fetch:
                m.auto_run(home=home, now=100000 + 86400)
                m.auto_run(home=home, now=100000 + 86401)
                fetch.assert_called_once()
                self.assertEqual(loaded(self.root), "1.1.0")
                self.assertEqual(m.read_json(cfg_path)["last_result"], "offline")
            m.auto_disable(home)
            self.assertFalse(schedule.call_args.args[0])
            self.assertFalse(m.read_json(cfg_path)["enabled"])
            with mock.patch.object(m, "latest_package") as fetch:
                m.auto_run(home=home, now=999999)
                fetch.assert_not_called()

    def test_scheduler_permission_failure_does_not_enable_config(self):
        self.install()
        home = self.base / "home"
        home.mkdir()
        with mock.patch.object(m, "configure_schedule", side_effect=m.InstallError("denied")):
            with self.assertRaises(m.InstallError):
                m.auto_enable([self.root], home=home)
        self.assertFalse(m.read_json(m.controller(home) / "config.json", {}).get("enabled", False))

if __name__ == "__main__":
    unittest.main(verbosity=2)
