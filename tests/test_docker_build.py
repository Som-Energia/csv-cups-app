"""Exercise the publication script with fake CLIs; never build or push images."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


IMAGE = "harbor.somenergia.coop/erp/csv-cups-app"
REVISION = "abcdef1234567890abcdef1234567890abcdef12"


class DockerBuildTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="image publication ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.script = self.root / "docker_build.sh"
        shutil.copyfile(Path(__file__).resolve().parents[1] / "docker_build.sh", self.script)
        (self.root / "app").mkdir()
        (self.root / "app/settings.py").write_text('app_version = os.getenv("APP_VERSION", "1.0.4")\n')
        (self.root / "README.md").write_text('| `APP_VERSION` | `1.0.4` | Version |\n')
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "docker-calls.jsonl"
        for name in ("docker", "git"):
            cli = self.bin / name
            cli.write_text(f"#!{sys.executable}\n" + '''
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
if Path(sys.argv[0]).name == "git":
    if os.environ.get("FAIL_GIT"):
        sys.exit(128)
    if "status" in args:
        print(os.environ.get("FAKE_GIT_STATUS", ""), end="")
    elif "--short=12" in args:
        print(os.environ["FAKE_REVISION"][:12])
    else:
        print(os.environ["FAKE_REVISION"])
else:
    with open(os.environ["DOCKER_LOG"], "a") as output:
        output.write(json.dumps(args) + "\\n")
    failure = os.environ.get("FAIL_DOCKER")
    if failure and failure == " ".join(args):
        sys.exit(1)
''')
            cli.chmod(0o700)
        self.env = dict(os.environ, PATH=f"{self.bin}:{Path(sys.executable).parent}:{os.environ['PATH']}",
                        DOCKER_LOG=str(self.log), FAKE_REVISION=REVISION)
        self.env.pop("FAKE_GIT_STATUS", None)
        self.env.pop("FAIL_DOCKER", None)
        self.env.pop("FAIL_GIT", None)

    def run_script(self, *args):
        return subprocess.run(["bash", str(self.script), *args], env=self.env,
                              cwd="/tmp", capture_output=True, text=True)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_testing_builds_once_and_publishes_revision_before_testing(self):
        before = (self.root / "app/settings.py").read_bytes(), (self.root / "README.md").read_bytes()
        result = self.run_script("testing", "42")
        self.assertEqual(result.returncode, 0, result.stderr)
        tag = f"{IMAGE}:pr-42-{REVISION[:12]}"
        self.assertEqual(self.calls(), [
            ["build", "--label", f"org.opencontainers.image.revision={REVISION}", "--tag", tag, str(self.root)],
            ["push", tag], ["tag", tag, f"{IMAGE}:testing"], ["push", f"{IMAGE}:testing"],
        ])
        self.assertEqual(before, ((self.root / "app/settings.py").read_bytes(),
                                  (self.root / "README.md").read_bytes()))
        self.assertIn(tag, result.stdout)

    def test_testing_rejects_modified_staged_and_untracked_files(self):
        for status in (" M app/settings.py", "M  Dockerfile", "?? new.py"):
            with self.subTest(status=status):
                self.env["FAKE_GIT_STATUS"] = status
                result = self.run_script("testing", "42")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("clean working tree", result.stderr)
                self.assertEqual(self.calls(), [])

    def test_release_updates_version_and_publishes_version_before_latest(self):
        result = self.run_script("release", "1.0.5")
        self.assertEqual(result.returncode, 0, result.stderr)
        tag = f"{IMAGE}:1.0.5"
        self.assertEqual(self.calls(), [
            ["build", "--tag", tag, str(self.root)], ["push", tag],
            ["tag", tag, f"{IMAGE}:latest"], ["push", f"{IMAGE}:latest"],
        ])
        self.assertIn('"1.0.5"', (self.root / "app/settings.py").read_text())
        self.assertIn("`1.0.5`", (self.root / "README.md").read_text())

    def test_failed_git_check_never_builds(self):
        self.env["FAIL_GIT"] = "1"
        self.assertNotEqual(self.run_script("testing", "42").returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_invalid_arguments_never_invoke_docker(self):
        for args in ((), ("testing",), ("testing", "0"), ("testing", "abc"),
                     ("testing", "42;bad"), ("release", "1.0.5-rc.1"),
                     ("unknown", "42"), ("release", "1.0.5", "extra")):
            with self.subTest(args=args):
                self.assertNotEqual(self.run_script(*args).returncode, 0)
                self.assertEqual(self.calls(), [])

    def test_help_never_invokes_docker(self):
        result = self.run_script("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("testing", result.stdout)
        self.assertEqual(self.calls(), [])

    def test_failed_revision_push_never_moves_testing(self):
        tag = f"{IMAGE}:pr-42-{REVISION[:12]}"
        self.env["FAIL_DOCKER"] = f"push {tag}"
        result = self.run_script("testing", "42")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(self.calls()[-1], ["push", tag])
        self.assertNotIn("Published", result.stdout)

    def test_failed_build_never_pushes(self):
        self.env["FAIL_DOCKER"] = f"build --tag {IMAGE}:1.0.5 {self.root}"
        self.assertNotEqual(self.run_script("release", "1.0.5").returncode, 0)
        self.assertEqual(len(self.calls()), 1)
        self.assertIn('"1.0.5"', (self.root / "app/settings.py").read_text())

    def test_failed_version_push_never_moves_latest(self):
        self.env["FAIL_DOCKER"] = f"push {IMAGE}:1.0.5"
        self.assertNotEqual(self.run_script("release", "1.0.5").returncode, 0)
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(self.calls()[-1], ["push", f"{IMAGE}:1.0.5"])

    def test_failed_alias_push_is_reported_as_failure(self):
        self.env["FAIL_DOCKER"] = f"push {IMAGE}:testing"
        result = self.run_script("testing", "42")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Published", result.stdout)


if __name__ == "__main__":
    unittest.main()
