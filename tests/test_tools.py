from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"


def run_tool(name: str, *args: object, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *map(str, args)],
        cwd=cwd or REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


class DocumentationCommandTests(unittest.TestCase):
    def test_detects_broken_continuation_and_venv_path(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text(
                """# Demo

```bash
python scripts/run.py +  --input data
```

```powershell
..venvScriptsActivate.ps1
```
""",
                encoding="utf-8",
            )
            completed = run_tool("check_doc_commands.py", root)
            self.assertEqual(completed.returncode, 1)
            self.assertIn("broken '+ --arg'", completed.stdout)
            self.assertIn("missing separators", completed.stdout)

    def test_accepts_valid_command_and_tagged_help(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "scripts").mkdir()
            (root / "scripts" / "run.py").write_text(
                "import argparse\nargparse.ArgumentParser().parse_args()\n",
                encoding="utf-8",
            )
            (root / "README.md").write_text(
                """# Demo

<!-- delivery-check: run -->
```bash
python scripts/run.py --help
```
""",
                encoding="utf-8",
            )
            completed = run_tool("check_doc_commands.py", root, "--execute-tagged")
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertIn("PASS", completed.stdout)

    def test_ignores_third_party_markdown_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            third_party = root / "data" / "source" / "upstream"
            third_party.mkdir(parents=True)
            (third_party / "README.md").write_text(
                "```bash\npython missing.py\n```\n",
                encoding="utf-8",
            )
            default = run_tool("check_doc_commands.py", root)
            self.assertEqual(default.returncode, 0, default.stdout + default.stderr)
            exhaustive = run_tool("check_doc_commands.py", root, "--all-markdown")
            self.assertEqual(exhaustive.returncode, 1)
            self.assertIn("missing.py", exhaustive.stdout)

    def test_refuses_tagged_training_command(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "train.py").write_text("print('must not run')\n", encoding="utf-8")
            (root / "README.md").write_text(
                "<!-- delivery-check: run -->\n```bash\npython train.py\n```\n",
                encoding="utf-8",
            )
            completed = run_tool("check_doc_commands.py", root, "--execute-tagged")
            self.assertEqual(completed.returncode, 1)
            self.assertIn("safe execution allowlist", completed.stdout)


class AuditTests(unittest.TestCase):
    def test_reports_secret_path_wording_and_machine_path_without_echoing_secret(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            machine_path = "C:" + "\\Users\\alice\\project\\data.csv"
            token = "ghp_" + "A" * 30
            (root / "README.md").write_text(
                f"请在客户电脑运行。\n路径：{machine_path}\n",
                encoding="utf-8",
            )
            (root / "script.py").write_text(f"TOKEN = '{token}'\n", encoding="utf-8")
            output = root / "audit.json"
            completed = run_tool("audit_repo.py", root, "--json-output", output)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            categories = {item["category"] for item in report["findings"]}
            self.assertTrue({"internal-wording", "personal-path", "secret-content"} <= categories)
            self.assertNotIn(token, output.read_text(encoding="utf-8"))
            self.assertEqual(report["repository_root_name"], root.name)

    def test_skill_bundle_does_not_require_empty_dependency_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: Demo.\n---\n",
                encoding="utf-8",
            )
            output = root / "audit.json"
            completed = run_tool("audit_repo.py", root, "--json-output", output)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertNotIn("environment", {item["category"] for item in report["findings"]})


class ManifestTests(unittest.TestCase):
    def test_build_verify_and_detect_change(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "scripts").mkdir()
            source = root / "scripts" / "run.py"
            source.write_text("print('ok')\n", encoding="utf-8")
            (root / "README.md").write_text("# Demo\n", encoding="utf-8")
            (root / "delivery-audit.json").write_text("{}\n", encoding="utf-8")
            manifest = root / "delivery-manifest.json"
            built = run_tool(
                "build_delivery_manifest.py",
                root,
                "--scope",
                "delivery",
                "--output",
                manifest,
                cwd=root,
            )
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            records = json.loads(manifest.read_text(encoding="utf-8"))["files"]
            self.assertNotIn("delivery-audit.json", {item["path"] for item in records})
            verified = run_tool("verify_delivery_manifest.py", root, manifest)
            self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)
            source.write_text("print('changed')\n", encoding="utf-8")
            changed = run_tool("verify_delivery_manifest.py", root, manifest)
            self.assertEqual(changed.returncode, 1)
            self.assertIn("mismatch", changed.stdout)


if __name__ == "__main__":
    unittest.main()
