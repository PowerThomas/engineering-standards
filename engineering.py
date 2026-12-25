#!/usr/bin/env python3
"""Bootstrap and verify a single project against the PowerThomas engineering policy."""
import argparse
import hashlib
import os
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "0.1.0"
REPO = "PowerThomas/engineering-standards"
PROFILES = ("typescript", "pcf", "powershell")
NODE_FILES = ("node-tools/package.json", "node-tools/package-lock.json")
NODE_DIGESTS = {'node-tools/package.json': 'dbd7dc309e09bc93b49ce87b0f00ec2317da3e34d108864ba3e33ebaac562509', 'node-tools/package-lock.json': '499b3b78922ffbdb4d00b4664b0b3eb0ba8d991cf80269bc273df0d7b6644015'}
IGNORE = ["node_modules", ".git", "out", "dist", "build", "coverage", "generated", "obj", "bin", ".engineering"]
ESLINT = """import js from '@eslint/js';
import { fixupConfigRules } from '@eslint/compat';
import ts from 'typescript-eslint';
import security from 'eslint-plugin-security';

export default [
  { ignores: ['**/node_modules/**', '**/out/**', '**/dist/**', '**/build/**', '**/coverage/**', '**/generated/**', '**/obj/**', '**/bin/**', '**/.engineering/**'] },
  js.configs.recommended,
  ...ts.configs.strict,
  ...fixupConfigRules(security.configs.recommended),
  {
    files: ['**/*.{js,mjs,cjs,jsx,ts,tsx}'],
    rules: {
      complexity: ['error', 10],
      'max-depth': ['error', 4],
      'no-restricted-globals': ['error', 'Xrm'],
      'no-eval': 'error',
      'no-implied-eval': 'error'
    }
  }
];
"""
PRETTIER = '{"printWidth":100,"tabWidth":2,"semi":true,"singleQuote":true,"trailingComma":"all"}\n'
GITLEAKS = """[extend]
useDefault = true

[[allowlists]]
description = "Generated and dependency directories"
paths = ['(?:^|/)(?:node_modules|coverage|out|dist|build|obj|bin)/']
"""
PRETTIER_IGNORE = "\n".join(f"**/{name}/**" for name in IGNORE) + "\npackage-lock.json\n"
PS = r"""$ErrorActionPreference = 'Stop'
Import-Module PSScriptAnalyzer -RequiredVersion 1.24.0 -ErrorAction Stop
Import-Module Pester -RequiredVersion 5.7.1 -ErrorAction Stop
$files = @(Get-ChildItem -Path . -Recurse -File -Include '*.ps1','*.psm1','*.psd1' | Where-Object { $_.FullName -notmatch '[\\/](\.git|\.engineering|out|build|dist|coverage|node_modules)[\\/]' })
if ($files.Count -eq 0) { throw 'No PowerShell source files' }
$findings = @($files | ForEach-Object { Invoke-ScriptAnalyzer -Path $_.FullName -EnableExit:$false -Severity Error,Warning })
$findings | Format-Table -AutoSize
if ($findings.Count -ne 0) { throw 'PSScriptAnalyzer findings' }
$config = New-PesterConfiguration
$config.Run.Path = '.'
$config.Run.PassThru = $true
$config.Output.Verbosity = 'Detailed'
$result = Invoke-Pester -Configuration $config
if ($result.TotalCount -eq 0 -or $result.FailedCount -ne 0 -or $result.Result -ne 'Passed') { throw 'Pester tests missing or failed' }
"""
BLOCK = """<!-- engineering-standards:begin -->
## Engineering standards

Use the versioned profile in `.engineering/policy.json`. Run `python .engineering/engineering.py verify` before proposing a change or release. Do not edit the generated files, weaken analyzers, mute warnings, skip tests, add inline suppressions or fake passing output. Prefer simple supported APIs, minimal dependencies, small cohesive functions and meaningful failure-case tests. Review new dependencies and resource usage. Fix findings; centrally approved exceptions require a separate policy change. A successful check is not a substitute for review or host testing.
<!-- engineering-standards:end -->
"""

def die(message):
    raise SystemExit(message)

def run(args, cwd):
    exe = shutil.which(args[0])
    if not exe:
        die(f"Required tool missing: {args[0]}")
    if args[0] == "gitleaks":
        actual = subprocess.check_output([exe, "version"], text=True).strip()
        if actual != "8.30.1":
            die("Gitleaks 8.30.1 required; found " + actual)
    print("+", " ".join(args), flush=True)
    subprocess.run([exe, *args[1:]], cwd=cwd, check=True)

def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        die(f"Cannot read {path.name}: {error}")

def source_files(root):
    for folder, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name not in IGNORE and not (Path(folder) / name).is_symlink()]
        for name in names:
            path = Path(folder) / name
            if not path.is_symlink():
                yield path

def detect(root):
    npm = (root / "package.json").is_file()
    pcf = any(p.name == "ControlManifest.Input.xml" for p in source_files(root))
    ps = any(p.suffix.lower() in {".ps1", ".psm1", ".psd1"} for p in source_files(root))
    if (npm or pcf) and ps:
        die("Mixed project: onboard one project directory at a time; no silent profile selection.")
    if pcf and npm:
        return "pcf"
    if npm and (root / "tsconfig.json").is_file():
        return "typescript"
    if ps:
        return "powershell"
    die("No supported existing project found. Scaffold PCF/TypeScript or PowerShell first.")

def policy(profile):
    return {"version": VERSION, "profile": profile, "pcf_bundle_max_bytes": 1048576 if profile == "pcf" else None}

def expected_files(profile):
    files = {"policy.json": json.dumps(policy(profile), indent=2) + "\n", "gitleaks.toml": GITLEAKS, ".gitleaksignore": "", ".gitignore": "node-tools/node_modules/\n__pycache__/\n"}
    if profile in ("typescript", "pcf"):
        cfg = ESLINT
        if profile != "pcf":
            cfg = cfg.replace("      'no-restricted-globals': ['error', 'Xrm'],\n", "")
        files.update({"node-tools/eslint.config.mjs": cfg, "prettier.json": PRETTIER, "prettier.ignore": PRETTIER_IGNORE})
    else:
        files["verify-powershell.ps1"] = PS
    return files

def caller(ref, profile):
    # ref and profile have already been validated; no untrusted expression interpolation.
    return f"""name: Engineering
on:
  pull_request:
  push:
    branches: [main]
    tags: ['v*']
  schedule:
    - cron: '0 7 * * 1'
  workflow_dispatch:
permissions:
  contents: read
jobs:
  quality:
    uses: {REPO}/.github/workflows/quality.yml@{ref}
    with:
      profile: {profile}
"""

def init(root, profile, ref, install):
    if not re.fullmatch(r"[a-f0-9]{40}", ref):
        die("--ref must be the full reviewed standards commit SHA")
    if detect(root) != profile:
        die("Selected profile does not match detected project.")
    managed = root / ".engineering"
    files = {managed / name: content for name, content in expected_files(profile).items()}
    if profile in ("typescript", "pcf"):
        for name in NODE_FILES:
            path = Path(__file__).parent / name
            text = path.read_text(encoding="utf-8")
            if hashlib.sha256(text.encode()).hexdigest() != NODE_DIGESTS[name]:
                die(f"Toolchain hash mismatch: {name}")
            files[managed / name] = text
    files[managed / "engineering.py"] = Path(__file__).read_text(encoding="utf-8")
    files[root / ".github/workflows/engineering.yml"] = caller(ref, profile)
    agent = root / "AGENTS.md"
    old = agent.read_text(encoding="utf-8") if agent.exists() else ""
    if "<!-- engineering-standards:begin -->" in old:
        if BLOCK.strip() not in old:
            die("Existing agent standards block differs; review before changing.")
    else:
        files[agent] = old.rstrip() + ("\n\n" if old else "") + BLOCK
    # Preflight all managed destinations before writing any file.
    for path, content in files.items():
        if not path.resolve().is_relative_to(root) or any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
            die(f"Unsafe destination: {path}")
        if path.exists() and path != agent and path.read_text(encoding="utf-8") != content:
            die(f"Refusing to overwrite {path.relative_to(root)}; review the migration first.")
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    if install and profile in ("typescript", "pcf"):
        run(["npm", "ci", "--ignore-scripts"], managed / "node-tools")
    print(f"Initialized {profile}, policy {VERSION}. Check .engineering/policy.json and AGENTS.md.")
    if profile in ("typescript", "pcf"):
        print("Lint tools are isolated in .engineering/node-tools; project dependencies are unchanged.")
        print("Provide meaningful npm test:ci and build scripts, TypeScript, and a lockfile.")
    else:
        print("Install PSScriptAnalyzer 1.24.0, Pester 5.7.1; provide a project-specific dependency audit.")
    print("Run python .engineering/engineering.py verify")

def verify(root, required_profile=None):
    managed = root / ".engineering"
    cfg = read_json(managed / "policy.json")
    profile = cfg.get("profile")
    if profile not in PROFILES or (required_profile and required_profile != profile):
        die("Unknown or unexpected profile")
    if detect(root) != profile:
        die("Project no longer matches profile")
    for name, expected in expected_files(profile).items():
        if (managed / name).read_text(encoding="utf-8") != expected:
            die(f"Managed policy file changed: {name}")
    if profile in ("typescript", "pcf"):
        for name in NODE_FILES:
            text = (managed / name).read_text(encoding="utf-8")
            if hashlib.sha256(text.encode()).hexdigest() != NODE_DIGESTS[name]:
                die(f"Managed toolchain changed: {name}")
    for path in source_files(root):
        if path.suffix.lower() not in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".ps1", ".psm1", ".psd1"}:
            continue
        if re.search(r"eslint-disable|prettier-ignore|@ts-(?:ignore|nocheck)|SuppressMessage\s*\(", path.read_text(encoding="utf-8", errors="replace"), re.I):
            die(f"Unapproved suppression in {path.relative_to(root)}")
    if profile in ("typescript", "pcf"):
        manifest = read_json(root / "package.json")
        for script in ("test:ci", "build"):
            if not manifest.get("scripts", {}).get(script):
                die(f"Missing required npm script: {script}")
        if not (root / "package-lock.json").is_file():
            die("Missing npm lockfile")
        run(["npm", "ci", "--ignore-scripts"], managed / "node-tools")
        run(["npm", "audit", "--audit-level=high"], managed / "node-tools")
        run(["npm", "ci"], root)
        run(["node", ".engineering/node-tools/node_modules/eslint/bin/eslint.js", "--config", ".engineering/node-tools/eslint.config.mjs", "--max-warnings", "0", "--no-inline-config", "."], root)
        paths = sorted("./" + p.relative_to(root).as_posix() for p in source_files(root) if p.suffix.lower() in {".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".css", ".html", ".json"} and p.name != "package-lock.json")
        if not paths:
            die("No files to format-check")
        for offset in range(0, len(paths), 100):
            run(["node", ".engineering/node-tools/node_modules/prettier/bin/prettier.cjs", "--config", ".engineering/prettier.json", "--ignore-path", ".engineering/prettier.ignore", "--check", *paths[offset:offset+100]], root)
        run(["node", "node_modules/typescript/bin/tsc", "--noEmit"], root)
        run(["npm", "audit", "--audit-level=high"], root)
        run(["npm", "run", "test:ci"], root)
        run(["npm", "run", "build", *(["--", "--buildMode", "production"] if profile == "pcf" else [])], root)
        if profile == "pcf":
            bundles = list((root / "out" / "controls").rglob("bundle.js"))
            if not bundles:
                die("PCF production bundle missing")
            for bundle in bundles:
                size = bundle.stat().st_size
                print(f"{bundle.relative_to(root)}: {size} bytes")
                if size > policy(profile)["pcf_bundle_max_bytes"]:
                    die("PCF bundle exceeds pilot 1 MiB budget")
    else:
        run(["pwsh", "-NoProfile", "-File", ".engineering/verify-powershell.ps1"], root)
        audit = root / "engineering-dependency-audit.ps1"
        if not audit.is_file():
            die("Missing PowerShell project-specific dependency audit; no silent skip")
        run(["pwsh", "-NoProfile", "-File", str(audit)], root)
    # Same secret scanner locally and in CI. The runner must provide the pinned version.
    run(["gitleaks", "dir", "--config", ".engineering/gitleaks.toml", "--gitleaks-ignore-path", ".engineering/.gitleaksignore", "--ignore-gitleaks-allow", "--redact", "--exit-code", "1", "."], root)
    run(["gitleaks", "git", "--config", ".engineering/gitleaks.toml", "--gitleaks-ignore-path", ".engineering/.gitleaksignore", "--ignore-gitleaks-allow", "--redact", "--exit-code", "1", "."], root)
    print("Engineering checks passed. Review architecture, security and host behavior separately.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    start = sub.add_parser("init")
    start.add_argument("--project", type=Path, default=Path.cwd())
    start.add_argument("--profile", choices=PROFILES)
    start.add_argument("--ref", help="Reviewed standards commit (defaults to the clean standards checkout's HEAD)")
    start.add_argument("--install", action="store_true")
    check = sub.add_parser("verify")
    check.add_argument("--project", type=Path, default=Path.cwd())
    check.add_argument("--required-profile", choices=PROFILES)
    args = parser.parse_args()
    root = args.project.resolve(strict=True)
    if args.action == "init":
        ref = args.ref
        if not ref:
            standards = Path(__file__).parent
            paths = ["engineering.py", *NODE_FILES, ".github/workflows/quality.yml"]
            status = subprocess.check_output(["git", "-C", str(standards), "status", "--porcelain", "--", *paths], text=True)
            if status.strip():
                die("Standards checkout has uncommitted policy files; use a reviewed clean commit.")
            ref = subprocess.check_output(["git", "-C", str(standards), "rev-parse", "HEAD"], text=True).strip()
        init(root, args.profile or detect(root), ref, args.install)
    else:
        verify(root, args.required_profile)

if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
    except (OSError, ValueError) as e:
        die(str(e))
