import datetime
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import engineering as e

REF = "1" * 40


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        identity = patch.dict(e.os.environ, {"GITHUB_REPOSITORY": "PowerThomas/unrelated"})
        identity.start()
        self.addCleanup(identity.stop)
        self.addCleanup(self.temp.cleanup)
        (self.root / "package.json").write_text(json.dumps({"scripts": {"test:ci": "node --test", "build": "tsc"}}))
        (self.root / "tsconfig.json").write_text("{}")
        (self.root / "main.ts").write_text("export const value = 2;\n")

    def initialize(self):
        e.init(self.root, "typescript", REF, False)

    def test_onboard_and_idempotent(self):
        (self.root / "AGENTS.md").write_text("Existing instructions\n")
        self.initialize()
        self.initialize()
        self.assertIn("Existing instructions", (self.root / "AGENTS.md").read_text())
        self.assertEqual((self.root / "AGENTS.md").read_text().count("engineering-standards:begin"), 1)
        workflow = (self.root / ".github/workflows/engineering.yml").read_text()
        self.assertIn(REF, workflow)
        self.assertIn("branches: [main, master]", workflow)
        self.assertEqual(e.read_json(self.root / ".engineering/policy.json")["profile"], "typescript")

    def test_existing_workflow_not_overwritten(self):
        workflow = self.root / ".github/workflows/engineering.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("existing")
        with self.assertRaises(SystemExit):
            self.initialize()
        self.assertEqual(workflow.read_text(), "existing")
        self.assertFalse((self.root / ".engineering").exists())

    def test_ref_must_be_sha(self):
        with self.assertRaises(SystemExit):
            e.init(self.root, "typescript", "main", False)

    def test_policy_tampering_blocks(self):
        self.initialize()
        (self.root / ".engineering/node-tools/eslint.config.mjs").write_text("export default [];")
        with self.assertRaisesRegex(SystemExit, "Managed policy file changed"):
            e.verify(self.root)

    def test_missing_test_script_blocks_before_tools(self):
        self.initialize()
        (self.root / "package.json").write_text('{"scripts":{"build":"tsc"}}')
        with self.assertRaisesRegex(SystemExit, "test:ci"):
            e.verify(self.root)

    def test_unapproved_suppression_blocks(self):
        self.initialize()
        (self.root / "main.ts").write_text("// @ts-ignore\n")
        with self.assertRaisesRegex(SystemExit, "Unapproved suppression"):
            e.verify(self.root)

    def test_required_profile_mismatch(self):
        self.initialize()
        with self.assertRaisesRegex(SystemExit, "unexpected profile"):
            e.verify(self.root, "pcf")

    def test_workflow_orchestrator_pass_and_fail(self):
        self.initialize()
        (self.root / "package-lock.json").write_text("{}")
        with patch.object(e, "run") as mock_run, patch.object(e, "audit_packages") as mock_audit:
            e.verify(self.root)
            args = [call.args[0] for call in mock_run.call_args_list]
            self.assertIn(["npm", "run", "test:ci"], args)
            self.assertEqual([call.args[0] for call in mock_audit.call_args_list], [self.root / ".engineering/node-tools", self.root])
            self.assertEqual(args[-1][0:2], ["gitleaks", "git"])
        with patch.object(e, "run", side_effect=e.subprocess.CalledProcessError(1, ["npm", "ci"])):
            with self.assertRaises(e.subprocess.CalledProcessError):
                e.verify(self.root)

    def run_audit(self, report, approved=()):
        with patch.object(e.shutil, "which", return_value="npm"), patch.object(e.subprocess, "run") as mock_run:
            mock_run.return_value = e.subprocess.CompletedProcess([], 1, json.dumps(report), "")
            e.audit_packages(self.root, approved)

    def test_audit_blocks_from_moderate_and_accepts_only_the_approved_advisory(self):
        def report(severity):
            via = {"severity": severity, "name": "pkg", "title": "Bug", "url": "https://github.com/advisories/GHSA-aaaa-bbbb-cccc"}
            return {"vulnerabilities": {"pkg": {"via": [via]}, "parent": {"via": ["pkg"]}}}
        self.run_audit({"vulnerabilities": {}})
        self.run_audit(report("low"))
        self.run_audit(report("moderate"), ["GHSA-aaaa-bbbb-cccc"])
        for severity in e.AUDIT_LEVELS:
            with self.subTest(severity), self.assertRaisesRegex(SystemExit, "Known vulnerabilities"):
                self.run_audit(report(severity), ["GHSA-dddd-eeee-ffff"])

    def test_audit_without_a_result_blocks(self):
        with self.assertRaisesRegex(SystemExit, "no result"):
            self.run_audit({"error": {"code": "ENOTFOUND"}})

    def test_audit_exception_does_not_change_the_lint_rules(self):
        entry = {"id": "EXC-9999", "rule": "npm-audit", "path": "GHSA-aaaa-bbbb-cccc", "expires": "2027-01-01"}
        self.assertEqual(e.eslint_config("typescript", [entry]), e.eslint_config("typescript", []))

    def test_pcf_detection(self):
        (self.root / "ControlManifest.Input.xml").write_text("<manifest/>")
        self.assertEqual(e.detect(self.root), "pcf")

    def test_registry_digest_is_current(self):
        for repo in {x["repository"] for x in e.read_json(Path(e.__file__).parent / "exceptions.json")["exceptions"]}:
            self.assertTrue(e.load_exceptions(Path(e.__file__).parent / "exceptions.json", repo, "pcf", datetime.date(2026, 12, 26)))

    def test_exception_applies_only_to_named_repository(self):
        (self.root / "ControlManifest.Input.xml").write_text("<manifest/>")
        config = self.root / ".engineering/node-tools/eslint.config.mjs"
        with patch.dict(e.os.environ, {"GITHUB_REPOSITORY": "PowerThomas/model-driven-toolkit"}), patch.object(e, "datetime", wraps=datetime) as clock:
            clock.date.today.return_value = datetime.date(2026, 12, 27)
            clock.date.fromisoformat = datetime.date.fromisoformat
            e.init(self.root, "pcf", REF, False)
        self.assertIn("files: ['core/host/platform-access.ts'], rules: { 'no-restricted-syntax': 'off' }", config.read_text())
        # Copying the approved configuration into another repository must fail the gate.
        with self.assertRaisesRegex(SystemExit, "Managed policy file changed"):
            e.verify(self.root)

    def test_format_never_touches_managed_or_generated_files(self):
        self.initialize()
        (self.root / "generated").mkdir()
        (self.root / "generated/types.ts").write_text("export {}")
        (self.root / ".astro").mkdir()
        (self.root / ".astro/content.d.ts").write_text("export {}")
        with patch.object(e, "run") as mock_run:
            e.format_project(self.root)
        command = mock_run.call_args.args[0]
        self.assertIn("--write", command)
        self.assertEqual([a for a in command if a.startswith("./")], ["./main.ts", "./package.json", "./tsconfig.json"])

    def test_upgrade_replaces_managed_files_and_repins_other_callers(self):
        self.initialize()
        config = self.root / ".engineering/node-tools/eslint.config.mjs"
        config.write_text("older release")
        agent = self.root / "AGENTS.md"
        agent.write_text("Own text\n\n<!-- engineering-standards:begin -->\nold\n<!-- engineering-standards:end -->\nMore\n")
        release = self.root / ".github/workflows/release.yml"
        release.write_text(f"    uses: {e.REPO}/.github/workflows/quality.yml@{REF}\n")
        with self.assertRaises(SystemExit):
            e.init(self.root, "typescript", "2" * 40, False)
        self.assertEqual(config.read_text(), "older release")
        e.init(self.root, "typescript", "2" * 40, False, upgrade=True)
        self.assertNotEqual(config.read_text(), "older release")
        self.assertEqual(agent.read_text(), "Own text\n\n" + e.BLOCK + "More\n")
        self.assertIn("2" * 40, release.read_text())
        self.assertIn("2" * 40, (self.root / ".github/workflows/engineering.yml").read_text())

    def test_upgrade_requires_an_onboarded_project(self):
        with self.assertRaisesRegex(SystemExit, "Nothing to upgrade"):
            e.init(self.root, "typescript", REF, False, upgrade=True)

    def test_registry_tampering_blocks(self):
        self.initialize()
        (self.root / ".engineering/exceptions.json").write_text('{"exceptions": []}')
        with self.assertRaisesRegex(SystemExit, "registry does not match"):
            e.verify(self.root)

    def test_invalid_exceptions_are_rejected(self):
        valid = e.read_json(Path(e.__file__).parent / "exceptions.json")["exceptions"][0]
        today = datetime.date(2026, 12, 27)
        e.check_exception(valid, today)
        cases = {
            "expired": ({}, datetime.date(2027, 7, 1)),
            "Incomplete": ({"approver": " "}, today),
            "cannot be excepted": ({"rule": "no-eval"}, today),
            "exactly one": ({"path": "core/**/*.ts"}, today),
            "one advisory": ({"rule": "npm-audit"}, today),
            "approval period": ({"expires": "2030-01-01"}, today),
        }
        for message, (change, day) in cases.items():
            with self.subTest(message), self.assertRaisesRegex(SystemExit, message):
                e.check_exception({**valid, **change}, day)

    def test_powershell_detection_and_gate(self):
        (self.root / "package.json").unlink()
        (self.root / "tsconfig.json").unlink()
        (self.root / "main.ts").unlink()
        (self.root / "main.ps1").write_text("Write-Output 'hello'\n")
        e.init(self.root, "powershell", REF, False)
        with patch.object(e, "run") as mock_run:
            with self.assertRaisesRegex(SystemExit, "dependency audit"):
                e.verify(self.root)
            self.assertEqual(mock_run.call_args_list[0].args[0][0], "pwsh")

    def make_php(self):
        for name in ("package.json", "tsconfig.json", "main.ts"):
            (self.root / name).unlink()
        (self.root / "composer.json").write_text(json.dumps({"scripts": {"test:ci": "@php test.php"}}))
        (self.root / "composer.lock").write_text("{}")
        (self.root / "main.php").write_text("<?php\n")
        (self.root / "Start.ps1").write_text("Write-Output 'start'\n")
        e.subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / ".gitignore").write_text("/system/\n")
        (self.root / "system").mkdir()
        (self.root / "system/cms.php").write_text("<?php // @phpstan-ignore-line\n")
        (self.root / "vendor").mkdir()
        (self.root / "vendor/library.php").write_text("<?php // @phpstan-ignore-line\n")
        e.init(self.root, "php", REF, False)

    def test_php_gate_checks_own_files_only(self):
        self.make_php()
        with patch.object(e, "run") as mock_run:
            e.verify(self.root)
        commands = [call.args[0] for call in mock_run.call_args_list]
        self.assertEqual(commands[0][0:2], ["composer", "install"])
        for tool in ("phpcs", "phpstan.phar"):
            command = next(c for c in commands if any(a.endswith(tool) for a in c))
            self.assertEqual([a for a in command[2:] if a.endswith(".php") and not a.startswith("--")], ["main.php"])
        self.assertEqual(len([c for c in commands if c[0:2] == ["composer", "audit"]]), 2)
        self.assertIn("test:ci", next(c for c in commands if c[0:2] == ["composer", "run-script"]))

    def test_php_shortcuts_are_blocked(self):
        self.make_php()
        cases = {
            "test:ci": ("composer.json", "{}"),
            "audit settings": ("composer.json", json.dumps({"scripts": {"test:ci": "x"}, "config": {"audit": {"ignore": ["CVE-1"]}}})),
            "Unapproved suppression": ("main.php", "<?php // phpcs:ignore\n"),
            "Managed policy file changed": (".engineering/phpstan.neon", "parameters:\n  level: 0\n"),
            "Managed toolchain changed": (".engineering/php-tools/composer.lock", "{}"),
        }
        for message, (name, content) in cases.items():
            path = self.root / name
            original = path.read_text()
            path.write_text(content)
            with self.subTest(message), patch.object(e, "run"), self.assertRaisesRegex(SystemExit, message):
                e.verify(self.root)
            path.write_text(original)

    def test_php_without_lockfile_or_sources_blocks(self):
        self.make_php()
        (self.root / "composer.lock").unlink()
        with patch.object(e, "run"), self.assertRaisesRegex(SystemExit, "lockfile"):
            e.verify(self.root)
        (self.root / "composer.lock").write_text("{}")
        (self.root / "main.php").unlink()
        with patch.object(e, "run"), self.assertRaisesRegex(SystemExit, "No PHP source files"):
            e.verify(self.root)

    def test_php_and_typescript_in_one_project_blocks(self):
        (self.root / "composer.json").write_text("{}")
        with self.assertRaisesRegex(SystemExit, "Mixed project"):
            e.detect(self.root)

    def make_dotnet(self, profile="dotnet"):
        if profile == "dotnet":
            for name in ("package.json", "tsconfig.json", "main.ts"):
                (self.root / name).unlink()
        (self.root / "src").mkdir()
        (self.root / "All.slnx").write_text('<Solution><Project Path="src/Main.csproj" /></Solution>')
        (self.root / "src/Main.csproj").write_text("<Project />")
        (self.root / "src/packages.lock.json").write_text("{}")
        (self.root / "src/Main.cs").write_text("class Main { }\n")
        e.init(self.root, profile, REF, False)

    def verify_dotnet(self, total=2, passed=2, sdk="10.0.116"):
        def fake_run(args, cwd):
            self.commands.append(args)
            if args[1] == "test":
                report = '<TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010"><Counters total="{}" passed="{}" /></TestRun>'
                (Path(args[-1]) / "result.trx").write_text(report.format(total, passed))
        self.commands = []
        with patch.object(e, "run", side_effect=fake_run), patch.object(e.shutil, "which", return_value="dotnet"), patch.object(e.subprocess, "check_output", return_value=sdk), patch.object(e, "audit_packages"):
            e.verify(self.root)

    def test_dotnet_gate_sets_the_rules_from_outside(self):
        self.make_dotnet()
        self.verify_dotnet()
        self.assertEqual([c[1] for c in self.commands if c[0] == "dotnet"], ["restore", "format", "build", "list", "test"])
        for command in (self.commands[0], self.commands[2]):
            self.assertIn("-p:TreatWarningsAsErrors=true", command)
            self.assertIn("-p:NuGetAuditMode=all", command)
        self.assertIn("--locked-mode", self.commands[0])
        with self.assertRaisesRegex(SystemExit, "SDK 10.0 required"):
            self.verify_dotnet(sdk="8.0.134")

    def test_dotnet_tests_must_exist_and_all_pass(self):
        self.make_dotnet()
        for total, passed in ((0, 0), (2, 1)):
            with self.subTest(total), self.assertRaisesRegex(SystemExit, "missing, skipped or failed"):
                self.verify_dotnet(total, passed)

    def test_dotnet_shortcuts_are_blocked(self):
        self.make_dotnet()
        suppression = "Unapproved suppression"
        cases = (
            ("src/Main.cs", "#pragma warning disable CS0618\n", suppression),
            ("src/Main.cs", "#nullable disable\n", suppression),
            ("src/Main.cs", "// <auto-generated />\n", suppression),
            ("src/Main.cs", '[SuppressMessage("a", "b")]\n', suppression),
            ("src/Main.csproj", "<NoWarn>CS0618</NoWarn>", suppression),
            ("src/Main.csproj", '<NuGetAuditSuppress Include="x" />', suppression),
            ("Directory.Build.props", "<NoWarn>CS0618</NoWarn>", suppression),
            (".editorconfig", "[*.cs]\ndotnet_diagnostic.CA1502.severity = none\n", suppression),
            (".editorconfig", "[*.cs]\ngenerated_code = true\n", suppression),
            (".engineering/dotnet.globalconfig", "is_global = true\n", "Managed policy file changed"),
            ("All.slnx", "<Solution />", "Not in the solution"),
            ("Second.sln", "", "Exactly one solution"),
        )
        for name, content, message in cases:
            path = self.root / name
            original = path.read_text() if path.exists() else None
            path.write_text(content)
            with self.subTest(name + content), self.assertRaisesRegex(SystemExit, message):
                self.verify_dotnet()
            if original is None:
                path.unlink()
            else:
                path.write_text(original)
        (self.root / ".editorconfig").write_text("root = true\n[*.cs]\nindent_size = 4\n")
        self.verify_dotnet()
        (self.root / "src/packages.lock.json").unlink()
        with self.assertRaisesRegex(SystemExit, "NuGet lockfile"):
            self.verify_dotnet()

    def test_dotnet_targets_are_lts_or_framework_48(self):
        self.make_dotnet()
        project = self.root / "src/Main.csproj"
        for names in ("net10.0", "net48", "net48;net10.0", "netstandard2.0", "net10.0-windows"):
            project.write_text(f"<TargetFrameworks>{names}</TargetFrameworks>")
            with self.subTest(names):
                self.verify_dotnet()
        for name in ("net8.0", "net11.0", "net472", "net48;net9.0", "$(Other)"):
            project.write_text(f"<TargetFramework>{name}</TargetFramework>")
            with self.subTest(name), self.assertRaisesRegex(SystemExit, "not allowed"):
                self.verify_dotnet()

    def test_control_and_plugin_in_one_repository_get_both_checks(self):
        (self.root / "ControlManifest.Input.xml").write_text("<manifest/>")
        (self.root / "package-lock.json").write_text("{}")
        bundle = self.root / "out/controls/One/bundle.js"
        bundle.parent.mkdir(parents=True)
        bundle.write_text("")
        self.make_dotnet("pcf")
        self.verify_dotnet()
        self.assertIn(["npm", "run", "test:ci"], self.commands)
        self.assertIn("build", [c[1] for c in self.commands if c[0] == "dotnet"])
        with patch.object(e, "run") as mock_run:
            e.format_project(self.root)
        self.assertEqual([c.args[0][0] for c in mock_run.call_args_list], ["node", "dotnet"])

    def test_csharp_next_to_php_or_powershell_blocks(self):
        self.make_dotnet()
        for name in ("composer.json", "script.ps1"):
            (self.root / name).write_text("{}")
            with self.subTest(name), self.assertRaisesRegex(SystemExit, "Mixed project"):
                e.detect(self.root)
            (self.root / name).unlink()

if __name__ == "__main__":
    unittest.main()
