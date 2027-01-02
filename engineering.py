#!/usr/bin/env python3
"""Bootstrap and verify a single project against the PowerThomas engineering policy."""
import argparse
import datetime
import hashlib
import os
import json
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from pathlib import Path

VERSION = "1.6.0"
REPO = "PowerThomas/engineering-standards"
PROFILES = ("typescript", "pcf", "powershell", "php", "dotnet")
NODE_FILES = ("node-tools/package.json", "node-tools/package-lock.json")
NODE_DIGESTS = {'node-tools/package.json': '527b9fcd7a0d3e77fa2919471c8b9441880fa0063bb3ba971e9ca0227fef101c', 'node-tools/package-lock.json': 'e60649fd1c2342dd61d7ccda5f543a335465028b313d63575ee937c6f08a54b5'}
PHP_FILES = ("php-tools/composer.json", "php-tools/composer.lock")
PHP_DIGESTS = {'php-tools/composer.json': 'ef252fdf04384653e6760e28c5f2bcc20afc7717f1aeb7eb75641bec56985a1c', 'php-tools/composer.lock': '2c3885d69d3754540d6b73129d97c9e752ce8efba5d07400a44172f6a97f8e3c'}
EXCEPTIONS_FILE = "exceptions.json"
EXCEPTIONS_DIGEST = "9d5f97854170bb9572d92f3f96d26e3e62d05dd3ca0d69eadeff571b2dd0e9ae"
EXCEPTION_FIELDS = {"id", "repository", "profile", "rule", "path", "rationale", "risk", "compensating_check", "approver", "approved", "expires"}
# Only rules listed here can ever be excepted; everything else stays mandatory for every project.
EXCEPTABLE_RULES = ("no-restricted-syntax", "no-restricted-properties", "npm-audit")
AUDIT_LEVELS = ("moderate", "high", "critical")
MAX_EXCEPTION_DAYS = 366
IGNORE = ["node_modules", ".git", "out", "dist", "build", "coverage", "generated", "obj", "bin", ".astro", ".engineering"]
ESLINT = """import { resolve } from 'node:path';
import js from '@eslint/js';
import { fixupConfigRules } from '@eslint/compat';
import ts from 'typescript-eslint';
import security from 'eslint-plugin-security';

export default [
  { ignores: ['**/node_modules/**', '**/out/**', '**/dist/**', '**/build/**', '**/coverage/**', '**/generated/**', '**/obj/**', '**/bin/**', '**/.astro/**', '**/.engineering/**'] },
  js.configs.recommended,
  ...ts.configs.strict,
  // Rules that need type information: deprecated code, forgotten promises and unsafe values.
  ...ts.configs.strictTypeChecked.map((config) => ({ ...config, files: ['**/*.{ts,tsx}'] })),
  {
    files: ['**/*.{ts,tsx}'],
    languageOptions: { parserOptions: { projectService: true, tsconfigRootDir: resolve(import.meta.dirname, '../..') } },
    rules: {
      // The test runner of Node waits for its own tests. Every other promise needs an answer.
      '@typescript-eslint/no-floating-promises': ['error', { allowForKnownSafeCalls: [{ from: 'package', name: ['describe', 'it', 'suite', 'test'], package: 'node:test' }] }],
      '@typescript-eslint/no-confusing-void-expression': ['error', { ignoreArrowShorthand: true }],
      '@typescript-eslint/restrict-template-expressions': ['error', { allowNumber: true }]
    }
  },
  ...fixupConfigRules(security.configs.recommended),
  {
    files: ['**/*.{js,mjs,cjs}'],
    languageOptions: {
      globals: { AbortSignal: 'readonly', Buffer: 'readonly', URL: 'readonly', clearTimeout: 'readonly', console: 'readonly', fetch: 'readonly', process: 'readonly', setTimeout: 'readonly' }
    }
  },
  {
    files: ['**/*.{js,mjs,cjs,jsx,ts,tsx}'],
    rules: {
      complexity: ['error', 10],
      'max-depth': ['error', 4],
      'no-restricted-syntax': ['error', { selector: "Identifier[name='Xrm']", message: 'Use the PCF context instead of the global Client API.' }],
      'no-restricted-properties': ['error', { object: 'window', property: 'parent' }, { object: 'window', property: 'top' }],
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
PHPSTAN = """includes:
  - php-tools/vendor/phpstan/phpstan-strict-rules/rules.neon
  - php-tools/vendor/phpstan/phpstan-deprecation-rules/rules.neon
parameters:
  level: 8
  treatPhpDocTypesAsCertain: false
"""
PHPCS = """<?xml version="1.0"?>
<ruleset name="Engineering standards">
  <description>PSR-12, without a line limit, and the same complexity limits as TypeScript.</description>
  <rule ref="PSR12">
    <exclude name="Generic.Files.LineLength"/>
  </rule>
  <rule ref="Generic.Metrics.CyclomaticComplexity">
    <properties>
      <property name="complexity" value="10"/>
      <property name="absoluteComplexity" value="10"/>
    </properties>
  </rule>
  <rule ref="Generic.Metrics.NestingLevel">
    <properties>
      <property name="nestingLevel" value="4"/>
      <property name="absoluteNestingLevel" value="4"/>
    </properties>
  </rule>
  <rule ref="Generic.PHP.RequireStrictTypes"/>
  <rule ref="Squiz.PHP.Eval">
    <type>error</type>
  </rule>
</ruleset>
"""
DOTNET_SDK = "10.0"
# The LTS version, .NET Framework for a host that needs it, and a library that both can use.
DOTNET_TARGETS_ALLOWED = ("net10.0", "net48", "netstandard2.0")
# Given on the command line, so a project file cannot override them. %3B is a semicolon.
# 1701 and 1702 are the defaults of the SDK, for assemblies that .NET redirects itself.
DOTNET_PROPERTIES = (
    "TreatWarningsAsErrors=true", "MSBuildTreatWarningsAsErrors=true", "WarningsNotAsErrors=", "MSBuildWarningsNotAsErrors=", "NoWarn=1701%3B1702", "MSBuildWarningsAsMessages=",
    "Nullable=enable", "EnableNETAnalyzers=true", "RunAnalyzers=true", "RunAnalyzersDuringBuild=true", "EnforceCodeStyleInBuild=true",
    "AnalysisLevel=10.0", "AnalysisMode=Recommended", "AnalysisModeSecurity=All",
    "NuGetAudit=true", "NuGetAuditMode=all", "NuGetAuditLevel=moderate",
)
DOTNET_TARGETS = """<Project>
  <ItemGroup>
    <EditorConfigFiles Include="$(MSBuildThisFileDirectory)dotnet.globalconfig" />
    <AdditionalFiles Include="$(MSBuildThisFileDirectory)CodeMetricsConfig.txt" />
  </ItemGroup>
</Project>
"""
DOTNET_RULES = """is_global = true
global_level = 1000

# The same complexity limit as for TypeScript; the number is in CodeMetricsConfig.txt.
dotnet_diagnostic.CA1502.severity = error
# Code that nothing uses.
dotnet_diagnostic.IDE0051.severity = error
dotnet_diagnostic.IDE0052.severity = error
dotnet_diagnostic.IDE0059.severity = error
dotnet_diagnostic.IDE0060.severity = error
"""
DOTNET_METRICS = "CA1502: 10\n"
# What C# and its project files can use to mute a rule, or to skip it for a whole file.
CSHARP_SUPPRESSION = r"#\s*pragma\s+warning\s+disable|#\s*nullable\s+disable|SuppressMessage(?:Attribute)?\s*\(|<auto-?generated|GeneratedCode(?:Attribute)?\s*\("
PROJECT_SUPPRESSION = r"NoWarn|WarningsNotAsErrors|WarningsAsMessages|NuGetAuditSuppress|CodeAnalysisRuleSet|CustomAfterMicrosoftCommonTargets|TreatAsLocalProperty|<Analyzer\s+Remove|(?:GlobalAnalyzerConfigFiles|EditorConfigFiles|AdditionalFiles)\s+Remove"
CONFIG_SUPPRESSION = r"^\s*(?:dotnet_diagnostic|dotnet_analyzer_diagnostic)\.|^\s*generated_code\s*=|^[^#\n]*=\s*\w+\s*:\s*(?:none|silent|suggestion|refactoring)"
GITLEAKS_PHP = GITLEAKS.replace("node_modules|", "node_modules|vendor|")
PRETTIER_IGNORE = "\n".join(f"**/{name}/**" for name in IGNORE) + "\npackage-lock.json\n"
PS = r"""$ErrorActionPreference = 'Stop'
Import-Module PSScriptAnalyzer -RequiredVersion 1.25.0 -ErrorAction Stop
Import-Module Pester -RequiredVersion 5.9.2 -ErrorAction Stop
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

Use the versioned profile in `.engineering/policy.json`. Run `python .engineering/engineering.py verify` before proposing a change or release. For TypeScript, PCF, PHP and .NET, format only with `python .engineering/engineering.py format`; running Prettier over the whole repository also rewrites managed files. Do not edit the generated files, weaken analyzers, mute warnings, skip tests, add inline suppressions or fake passing output. Prefer simple supported APIs, minimal dependencies, small cohesive functions and meaningful failure-case tests. Review new dependencies and resource usage. Fix findings; centrally approved exceptions require a separate policy change. A successful check is not a substitute for review or host testing.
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

def csharp_projects(root):
    return sorted(p for p in source_files(root) if p.suffix.lower() == ".csproj")

def detect(root):
    npm = (root / "package.json").is_file()
    php = (root / "composer.json").is_file()
    pcf = any(p.name == "ControlManifest.Input.xml" for p in source_files(root))
    ps = any(p.suffix.lower() in {".ps1", ".psm1", ".psd1"} for p in source_files(root))
    dotnet = bool(csharp_projects(root))
    if dotnet and (php or ps):
        die("Mixed project: onboard one project directory at a time; no silent profile selection.")
    if php and (pcf or (npm and (root / "tsconfig.json").is_file())):
        die("Mixed project: onboard one project directory at a time; no silent profile selection.")
    if php:
        return "php"
    if (npm or pcf) and ps:
        die("Mixed project: onboard one project directory at a time; no silent profile selection.")
    if pcf and npm:
        return "pcf"
    if npm and (root / "tsconfig.json").is_file():
        return "typescript"
    if ps:
        return "powershell"
    if dotnet:
        return "dotnet"
    die("No supported existing project found. Scaffold PCF/TypeScript, PowerShell, PHP with Composer or .NET first.")

def repository(root):
    """The owner/name identity; CI supplies it, locally it comes from the origin remote."""
    name = os.environ.get("GITHUB_REPOSITORY")
    if name:
        return name
    result = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True, check=False)
    match = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", result.stdout.strip())
    return match.group(1) if match else ""

def check_exception(entry, today):
    if set(entry) != EXCEPTION_FIELDS or not all(isinstance(v, str) and v.strip() for v in entry.values()):
        die(f"Incomplete exception: {entry.get('id', 'unknown')}")
    if entry["profile"] not in ("typescript", "pcf") or entry["rule"] not in EXCEPTABLE_RULES:
        die(f"Exception {entry['id']} targets a rule or profile that cannot be excepted")
    if entry["rule"] == "npm-audit":
        if not re.fullmatch(r"GHSA(?:-[a-z0-9]{4}){3}", entry["path"]):
            die(f"Exception {entry['id']} must name exactly one advisory (GHSA)")
    elif not re.fullmatch(r"(?:[\w-]+/)*[\w-]+\.tsx?", entry["path"]):
        die(f"Exception {entry['id']} must name exactly one TypeScript file")
    approved = datetime.date.fromisoformat(entry["approved"])
    expires = datetime.date.fromisoformat(entry["expires"])
    if not approved <= expires <= approved + datetime.timedelta(days=MAX_EXCEPTION_DAYS):
        die(f"Exception {entry['id']} has an invalid approval period")
    if today > expires:
        die(f"Exception {entry['id']} expired on {expires}; review it centrally")

def load_exceptions(path, repo, profile, today=None):
    text = path.read_text(encoding="utf-8")
    if hashlib.sha256(text.encode()).hexdigest() != EXCEPTIONS_DIGEST:
        die("Exception registry does not match this policy version")
    entries = [e for e in json.loads(text)["exceptions"] if e.get("repository", "").lower() == repo.lower() and e.get("profile") == profile]
    for entry in entries:
        check_exception(entry, today or datetime.date.today())
    return entries

def eslint_config(profile, exceptions):
    cfg = ESLINT
    if profile != "pcf":
        cfg = re.sub(r"      'no-restricted-(?:syntax|properties)': .*\n", "", cfg)
    blocks = "".join(f",\n  // {e['id']}, expires {e['expires']}\n  {{ files: ['{e['path']}'], rules: {{ '{e['rule']}': 'off' }} }}" for e in exceptions if e["rule"] != "npm-audit")
    return cfg.removesuffix("\n];\n") + blocks + "\n];\n"

def policy(profile):
    return {"version": VERSION, "profile": profile, "pcf_bundle_max_bytes": 1048576 if profile == "pcf" else None}

def expected_files(profile, exceptions=()):
    files = {"policy.json": json.dumps(policy(profile), indent=2) + "\n", "gitleaks.toml": GITLEAKS, ".gitleaksignore": "", ".gitignore": "node-tools/node_modules/\n__pycache__/\n"}
    if profile in ("typescript", "pcf"):
        files.update({"node-tools/eslint.config.mjs": eslint_config(profile, exceptions), "prettier.json": PRETTIER, "prettier.ignore": PRETTIER_IGNORE})
    if profile in ("typescript", "pcf", "dotnet"):
        # A control and its plug-in can live in one repository, so npm projects get the C# rules too.
        files.update({"dotnet.targets": DOTNET_TARGETS, "dotnet.globalconfig": DOTNET_RULES, "CodeMetricsConfig.txt": DOTNET_METRICS})
    if profile == "php":
        files.update({"gitleaks.toml": GITLEAKS_PHP, ".gitignore": "php-tools/vendor/\n__pycache__/\n", "phpstan.neon": PHPSTAN, "phpcs.xml": PHPCS})
    if profile == "powershell":
        files["verify-powershell.ps1"] = PS
    return files

def toolchain(profile):
    """The pinned tool manifests of a profile, with their reviewed hashes."""
    if profile in ("typescript", "pcf"):
        return NODE_DIGESTS
    return PHP_DIGESTS if profile == "php" else {}

def caller(ref, profile):
    # ref and profile have already been validated; no untrusted expression interpolation.
    return f"""name: Engineering
on:
  pull_request:
  push:
    branches: [main, master]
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

def upgraded_files(root, files, ref):
    """Moves the agent block and every other caller of the central workflow to the new release."""
    agent = root / "AGENTS.md"
    pattern = r"<!-- engineering-standards:begin -->.*?<!-- engineering-standards:end -->\n?"
    if agent.exists():
        files[agent] = re.sub(pattern, lambda _: BLOCK, files.get(agent, agent.read_text(encoding="utf-8")), flags=re.S)
    pinned = re.escape(REPO) + r"(/\.github/workflows/quality\.yml@)[a-f0-9]{40}"
    for path in sorted((root / ".github/workflows").glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        if path not in files and re.search(pinned, text):
            files[path] = re.sub(pinned, lambda m: REPO + m.group(1) + ref, text)

def init(root, profile, ref, install, upgrade=False):
    if not re.fullmatch(r"[a-f0-9]{40}", ref):
        die("--ref must be the full reviewed standards commit SHA")
    if detect(root) != profile:
        die("Selected profile does not match detected project.")
    managed = root / ".engineering"
    registry = Path(__file__).parent / EXCEPTIONS_FILE
    exceptions = load_exceptions(registry, repository(root), profile)
    files = {managed / name: content for name, content in expected_files(profile, exceptions).items()}
    files[managed / EXCEPTIONS_FILE] = registry.read_text(encoding="utf-8")
    for name, digest in toolchain(profile).items():
        text = (Path(__file__).parent / name).read_text(encoding="utf-8")
        if hashlib.sha256(text.encode()).hexdigest() != digest:
            die(f"Toolchain hash mismatch: {name}")
        files[managed / name] = text
    files[managed / "engineering.py"] = Path(__file__).read_text(encoding="utf-8")
    files[root / ".github/workflows/engineering.yml"] = caller(ref, profile)
    agent = root / "AGENTS.md"
    old = agent.read_text(encoding="utf-8") if agent.exists() else ""
    if upgrade and not (managed / "policy.json").is_file():
        die("Nothing to upgrade; run init without --upgrade first.")
    if "<!-- engineering-standards:begin -->" in old:
        if not upgrade and BLOCK.strip() not in old:
            die("Existing agent standards block differs; review before changing.")
    else:
        files[agent] = old.rstrip() + ("\n\n" if old else "") + BLOCK
    if upgrade:
        upgraded_files(root, files, ref)
    # Preflight all managed destinations before writing any file.
    for path, content in files.items():
        if not path.resolve().is_relative_to(root) or any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
            die(f"Unsafe destination: {path}")
        if not upgrade and path.exists() and path != agent and path.read_text(encoding="utf-8") != content:
            die(f"Refusing to overwrite {path.relative_to(root)}; review the migration first.")
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    if install and profile in ("typescript", "pcf"):
        run(["npm", "ci", "--ignore-scripts"], managed / "node-tools")
    elif install and profile == "php":
        install_php_tools(managed)
    print(f"Initialized {profile}, policy {VERSION}. Check .engineering/policy.json and AGENTS.md.")
    if profile in ("typescript", "pcf"):
        print("Lint tools are isolated in .engineering/node-tools; project dependencies are unchanged.")
        print("Provide meaningful npm test:ci and build scripts, TypeScript, and a lockfile.")
    elif profile == "php":
        print("Lint tools are isolated in .engineering/php-tools; project dependencies are unchanged.")
        print("Provide composer.lock and a meaningful Composer script test:ci.")
    elif profile == "dotnet":
        print("Provide one solution with every project, packages.lock.json files and tests.")
    else:
        print("Install PSScriptAnalyzer 1.25.0, Pester 5.9.2; provide a project-specific dependency audit.")
    print("Run python .engineering/engineering.py verify")

def prettier(root, mode):
    """Checks or formats project files only; managed and generated files are never touched."""
    suffixes = {".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".css", ".html", ".json"}
    paths = sorted("./" + p.relative_to(root).as_posix() for p in source_files(root) if p.suffix.lower() in suffixes and p.name not in {"package-lock.json", "packages.lock.json"})
    if not paths:
        die("No files to format-check")
    for offset in range(0, len(paths), 100):
        run(["node", ".engineering/node-tools/node_modules/prettier/bin/prettier.cjs", "--config", ".engineering/prettier.json", "--ignore-path", ".engineering/prettier.ignore", mode, *paths[offset:offset+100]], root)

def install_php_tools(managed):
    run(["composer", "install", "--no-interaction", "--no-progress", "--no-plugins", "--no-scripts"], managed / "php-tools")

def own_files(root):
    """Files that belong to the project. A framework or CMS in the same folder is not ours, so Git must ignore it."""
    listed = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], text=True, encoding="utf-8")
    for name in sorted(set(filter(None, listed.split("\0")))):
        path = root / name
        if not {"vendor", *IGNORE} & set(Path(name).parts[:-1]) and path.is_file() and not path.is_symlink():
            yield path

def php_sources(root):
    paths = [p.relative_to(root).as_posix() for p in own_files(root) if p.suffix.lower() == ".php"]
    if not paths:
        die("No PHP source files")
    return paths

def php_style(root, tool, *options):
    """Runs phpcs (check) or phpcbf (fix) on project files only, and ignores comments that mute a rule."""
    paths = php_sources(root)
    for offset in range(0, len(paths), 100):
        run(["php", f".engineering/php-tools/vendor/squizlabs/php_codesniffer/bin/{tool}", "--standard=.engineering/phpcs.xml", "--ignore-annotations", "-n", *options, *paths[offset:offset+100]], root)

def format_project(root):
    profile = read_json(root / ".engineering/policy.json").get("profile")
    if profile == "php":
        install_php_tools(root / ".engineering")
        php_style(root, "phpcbf", "--runtime-set", "ignore_non_auto_fixable_on_exit", "1")
    elif profile in ("typescript", "pcf"):
        prettier(root, "--write")
    elif profile != "dotnet":
        die("The format command supports TypeScript, PCF, PHP and .NET projects")
    if csharp_projects(root):
        run(["dotnet", "format", "whitespace", solution(root)], root)

def solution(root):
    """The one solution that holds every C# project, so no project can be skipped by accident."""
    found = [p for p in source_files(root) if p.suffix.lower() in {".sln", ".slnx"}]
    if len(found) != 1:
        die(f"Exactly one solution file required for C#; found {len(found)}")
    text = found[0].read_text(encoding="utf-8-sig").replace("\\", "/")
    for project in csharp_projects(root):
        if f'"{Path(os.path.relpath(project, found[0].parent)).as_posix()}"' not in text:
            die(f"Not in the solution: {project.relative_to(root)}")
    return found[0].relative_to(root).as_posix()

def check_target_frameworks(root):
    """.NET 10 is the default. .NET Framework is for a host that supports nothing else, such as a Dataverse plug-in."""
    for path in source_files(root):
        if path.suffix.lower() not in {".csproj", ".props", ".targets"}:
            continue
        for value in re.findall(r"<TargetFrameworks?\b[^>]*>([^<]*)<", path.read_text(encoding="utf-8-sig")):
            for name in filter(None, (part.strip() for part in value.split(";"))):
                if name.split("-")[0] not in DOTNET_TARGETS_ALLOWED:
                    die(f"Target framework {name} in {path.relative_to(root)} is not allowed. Use net10.0, or net48 when the host needs .NET Framework.")

def check_csharp_shortcuts(root):
    """Blocks what can mute a rule in C#, in a project file or in an analyzer configuration."""
    patterns = {".cs": CSHARP_SUPPRESSION, ".editorconfig": CONFIG_SUPPRESSION, ".globalconfig": CONFIG_SUPPRESSION}
    patterns.update(dict.fromkeys((".csproj", ".props", ".targets", ".rsp"), PROJECT_SUPPRESSION))
    for path in source_files(root):
        pattern = patterns.get(path.suffix.lower() or path.name.lower())
        if pattern and re.search(pattern, path.read_text(encoding="utf-8", errors="replace"), re.I | re.M):
            die(f"Unapproved suppression in {path.relative_to(root)}")

def check_test_results(folder):
    """A run without tests, or with skipped ones, also ends with exit code 0."""
    counters = [node for report in folder.rglob("*.trx") for node in ElementTree.parse(report).iter() if node.tag.endswith("}Counters")]
    total, passed = (sum(int(node.get(name, 0)) for node in counters) for name in ("total", "passed"))
    print(f"{passed} of {total} .NET tests passed")
    if not total or passed != total:
        die("C# tests missing, skipped or failed")

def verify_dotnet(root):
    target = solution(root)
    check_target_frameworks(root)
    check_csharp_shortcuts(root)
    for project in csharp_projects(root):
        if not (project.parent / "packages.lock.json").is_file():
            die(f"Missing NuGet lockfile for {project.relative_to(root)}: set RestorePackagesWithLockFile and run dotnet restore")
    exe = shutil.which("dotnet") or die("Required tool missing: dotnet")
    found = subprocess.check_output([exe, "--version"], cwd=root, text=True).strip()
    if not found.startswith(DOTNET_SDK + "."):
        die(f".NET SDK {DOTNET_SDK} required; found {found}. Choose it in global.json in the root.")
    targets = root / ".engineering/dotnet.targets"
    properties = [f"-p:{value}" for value in (*DOTNET_PROPERTIES, f"CustomAfterMicrosoftCommonTargets={targets}")]
    # Restore also looks for known vulnerabilities, in the packages of packages too.
    run(["dotnet", "restore", target, "--locked-mode", "--force", *properties], root)
    run(["dotnet", "format", "whitespace", target, "--verify-no-changes", "--no-restore"], root)
    run(["dotnet", "build", target, "--configuration", "Release", "--no-restore", "--no-incremental", *properties], root)
    run(["dotnet", "list", target, "package", "--deprecated"], root)
    with tempfile.TemporaryDirectory() as results:
        run(["dotnet", "test", target, "--configuration", "Release", "--no-build", "--logger", "trx", "--results-directory", results], root)
        check_test_results(Path(results))

def verify_php(root):
    manifest = read_json(root / "composer.json")
    if not manifest.get("scripts", {}).get("test:ci"):
        die("Missing required Composer script: test:ci")
    if not (root / "composer.lock").is_file():
        die("Missing Composer lockfile")
    # Composer can hide advisories from its own audit. That would be a quiet shortcut.
    if {"audit", "policy"} & set(manifest.get("config", {})):
        die("Composer audit settings are not allowed in composer.json")
    other = sorted({p.suffix.lower() for p in own_files(root)} & {".js", ".mjs", ".ts", ".ps1", ".psm1", ".twig"})
    if other:
        print(f"Not linted by the PHP profile: {', '.join(other)}. Cover these files in test:ci.")
    install_php_tools(root / ".engineering")
    run(["composer", "audit", "--locked", "--abandoned=report", "--no-interaction"], root / ".engineering/php-tools")
    run(["composer", "validate", "--strict", "--no-check-publish", "--no-interaction"], root)
    run(["composer", "install", "--no-interaction", "--no-progress"], root)
    php_style(root, "phpcs")
    run(["php", ".engineering/php-tools/vendor/phpstan/phpstan/phpstan.phar", "analyse", "--configuration=.engineering/phpstan.neon", "--autoload-file=vendor/autoload.php", "--memory-limit=1G", "--no-progress", *php_sources(root)], root)
    run(["composer", "audit", "--locked", "--abandoned=report", "--no-interaction"], root)
    run(["composer", "run-script", "--timeout=0", "--no-interaction", "test:ci"], root)

def audit_packages(root, approved=()):
    """Fails on every known vulnerability from moderate up, except an advisory with an approved exception."""
    exe = shutil.which("npm")
    if not exe:
        die("Required tool missing: npm")
    print("+ npm audit --json", flush=True)
    result = subprocess.run([exe, "audit", "--json"], cwd=root, capture_output=True, text=True, check=False)
    try:
        packages = json.loads(result.stdout)["vulnerabilities"].values()
    except (ValueError, KeyError, TypeError):
        die("npm audit gave no result: " + (result.stderr.strip() or result.stdout.strip())[:500])
    advisories = [via for package in packages for via in package["via"] if isinstance(via, dict) and via["severity"] in AUDIT_LEVELS]
    found = {via["url"].rsplit("/", 1)[-1]: f"{via['severity']}, {via['name']}: {via['title']}" for via in advisories}
    for advisory, text in sorted(found.items()):
        print(f"{'Approved' if advisory in approved else 'Vulnerable'}: {advisory}, {text}")
    if set(found) - set(approved):
        die("Known vulnerabilities found. Update the package, or request an exception with an end date.")

def verify(root, required_profile=None):
    managed = root / ".engineering"
    cfg = read_json(managed / "policy.json")
    profile = cfg.get("profile")
    if profile not in PROFILES or (required_profile and required_profile != profile):
        die("Unknown or unexpected profile")
    if detect(root) != profile:
        die("Project no longer matches profile")
    exceptions = load_exceptions(managed / EXCEPTIONS_FILE, repository(root), profile)
    for entry in exceptions:
        print(f"Approved exception {entry['id']}: {entry['rule']} in {entry['path']} until {entry['expires']}")
    for name, expected in expected_files(profile, exceptions).items():
        if (managed / name).read_text(encoding="utf-8") != expected:
            die(f"Managed policy file changed: {name}")
    for name, digest in toolchain(profile).items():
        if hashlib.sha256((managed / name).read_text(encoding="utf-8").encode()).hexdigest() != digest:
            die(f"Managed toolchain changed: {name}")
    for path in (own_files(root) if profile == "php" else source_files(root)):
        if path.suffix.lower() not in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".ps1", ".psm1", ".psd1"} | ({".php"} if profile == "php" else set()):
            continue
        if re.search(r"eslint-disable|prettier-ignore|@ts-(?:ignore|nocheck)|SuppressMessage\s*\(|@phpstan-ignore|phpcs:\s*(?:ignore|disable)|@codingStandardsIgnore", path.read_text(encoding="utf-8", errors="replace"), re.I):
            die(f"Unapproved suppression in {path.relative_to(root)}")
    if profile in ("typescript", "pcf"):
        manifest = read_json(root / "package.json")
        for script in ("test:ci", "build"):
            if not manifest.get("scripts", {}).get(script):
                die(f"Missing required npm script: {script}")
        if not (root / "package-lock.json").is_file():
            die("Missing npm lockfile")
        run(["npm", "ci", "--ignore-scripts"], managed / "node-tools")
        audit_packages(managed / "node-tools")
        run(["npm", "ci"], root)
        run(["node", ".engineering/node-tools/node_modules/eslint/bin/eslint.js", "--config", ".engineering/node-tools/eslint.config.mjs", "--max-warnings", "0", "--no-inline-config", "."], root)
        prettier(root, "--check")
        run(["node", "node_modules/typescript/bin/tsc", "--noEmit"], root)
        audit_packages(root, [e["path"] for e in exceptions if e["rule"] == "npm-audit"])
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
                    die("PCF bundle exceeds the 1 MiB budget")
    elif profile == "php":
        verify_php(root)
    elif profile == "powershell":
        run(["pwsh", "-NoProfile", "-File", ".engineering/verify-powershell.ps1"], root)
        audit = root / "engineering-dependency-audit.ps1"
        if not audit.is_file():
            die("Missing PowerShell project-specific dependency audit; no silent skip")
        run(["pwsh", "-NoProfile", "-File", str(audit)], root)
    if csharp_projects(root):
        verify_dotnet(root)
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
    start.add_argument("--upgrade", action="store_true", help="Replace the managed files of an earlier release")
    style = sub.add_parser("format")
    style.add_argument("--project", type=Path, default=Path.cwd())
    check = sub.add_parser("verify")
    check.add_argument("--project", type=Path, default=Path.cwd())
    check.add_argument("--required-profile", choices=PROFILES)
    args = parser.parse_args()
    root = args.project.resolve(strict=True)
    if args.action == "init":
        ref = args.ref
        if not ref:
            standards = Path(__file__).parent
            paths = ["engineering.py", EXCEPTIONS_FILE, *NODE_FILES, *PHP_FILES, ".github/workflows/quality.yml"]
            status = subprocess.check_output(["git", "-C", str(standards), "status", "--porcelain", "--", *paths], text=True)
            if status.strip():
                die("Standards checkout has uncommitted policy files; use a reviewed clean commit.")
            ref = subprocess.check_output(["git", "-C", str(standards), "rev-parse", "HEAD"], text=True).strip()
        init(root, args.profile or detect(root), ref, args.install, args.upgrade)
    elif args.action == "format":
        format_project(root)
    else:
        verify(root, args.required_profile)

if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
    except (OSError, ValueError) as e:
        die(str(e))
