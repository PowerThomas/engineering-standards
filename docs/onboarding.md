# Pilot onboarding (0.3.1)

This is the first executable implementation of the policy, for a single existing TypeScript/npm, PCF/npm or PowerShell project. It is not a universal scanner and does not scaffold the application itself. For a new PCF control, first run Microsoft's `pac pcf init --run-npm-install` as appropriate, then run the initializer from the clean central standards checkout.

## One setup command

Clone the private standards repository using your normal authenticated GitHub tooling. Check out the reviewed policy commit (do not use an unreviewed development branch). From the root of your new or existing project:

```sh
python ../engineering-standards/engineering.py init --install
```

The example assumes sibling directories. The initializer detects the profile, uses the central checkout's immutable commit SHA in the workflow, and preserves existing AGENTS.md content. If you have an unexpected/mixed project or an existing incompatible managed file, it stops instead of overwriting. `--profile pcf` etc can make the choice explicit; mixed projects are not yet supported. `--project PATH` targets a different directory; `--ref SHA` is available for explicitly pinned/reviewed uses. `--install` installs the isolated lint tooling only, not a new dependency into the application's package.json.

It generates:
- `.engineering/engineering.py`, configuration, pinned toolchain manifest/lockfile and exclusion configuration.
- `AGENTS.md` policy instructions, or a new managed block appended to an existing file.
- `.github/workflows/engineering.yml` referencing the central reusable workflow at the immutable commit.

The central repository's GitHub Actions Access setting already permits other private repositories owned by PowerThomas to use its workflow. Its own main branch is protected by the three self-test jobs. This cannot be called by public repositories. Protect each caller's default branch with a required **Engineering quality gate** check, no direct pushes, and review for policy, workflow, lockfile, build/test and suppression changes, if the plan permits. The initializer does not use administrator credentials or silently configure branch protection. Confirm the first actual check name in GitHub before requiring it.

## The same command everywhere

```sh
python .engineering/engineering.py verify
```

Run it during development, before review and release. Python 3.10+ and Git are required; the CI baseline is Linux with Node 24.24.0, npm and Gitleaks 8.30.1. Install the same supported toolchain locally/on agents. For PowerShell, install PSScriptAnalyzer 1.24.0 and Pester 5.7.1 using PowerShell Gallery. Gitleaks must be the pinned version and available in PATH. CI checks the verifier hash before executing it; the verifier checks its own managed configurations and node-tools lockfile against the central release. Versioned dependency setup uses npm ci (not mutable npm install on each verification).

### Formatting

```sh
python .engineering/engineering.py format
```

Use this instead of `prettier --write .`. It formats exactly the files that `verify` checks. Prettier resolves ignore patterns relative to the ignore file, which lives in `.engineering/`, so a run over the whole repository also rewrites managed files and then fails the gate.

### TypeScript and PCF

The actual project must have `package.json`, `package-lock.json`, a TypeScript compiler and configuration, and meaningful `test:ci` and `build` scripts. Do not define dummy successful tests. The verifier installs two separate locked dependency sets: the project and the engineering tools; it does not put lint dependencies into the application's production bundle. It runs strict ESLint and TypeScript rules plus the security plugin, formatting, type checking, audits for project and tooling, tests, production build and current/history secret scans. PCF also checks the production control bundle against a provisional 1 MiB pilot budget. Solution ZIP creation, Solution Checker, runtime/accessibility and Dataverse smoke tests must be added to the release pipeline before the PCF release is approved.

### PCF project setup

Lessons from the first PCF pilot:

- **Types before type checking.** `verify` runs `tsc` before the build. Add `"prepare": "pcf-scripts refreshTypes"` so the generated manifest types exist after `npm ci`.
- **Build lint.** `pcf-scripts` wants its own ESLint configuration. Set `"skipBuildLinting": true` in `pcfconfig.json`; the central gate already lints with stricter rules.
- **Several controls in one project.** `pcf-scripts` merges their generated types, so the compiler accepts a property that only another control declares. Add a test that compares each control with its own manifest and labels.
- **Solution project.** Give the `.pcfproj` and `.cdsproj` different names. NuGet rejects two referenced projects with the same name.
- **Outputs before events.** Raise a custom event only after the host has read the new outputs, and test the timing in a real app.
- **Unsupported platform access.** Requires a central exception, one adapter file, a fallback for the maker and a scheduled check for platform changes.
- **Simulated tests are not host tests.** Keep a separate list of checks for a published app and do not present a green gate as proof that the control works there.

### PowerShell

The profile requires source, PSScriptAnalyzer without warnings/errors, meaningful passing Pester tests, a repository-specific `engineering-dependency-audit.ps1` that fails on unacceptable dependency findings, and Gitleaks checks. A PowerShell project's dependency discovery, build/package step and full security scanning are technology-specific; the first pilot requires the audit hook and does not claim uniform vulnerability coverage.

### Release

The generated caller runs for pull requests, main pushes, v-prefixed tags, weekly and manual checks. This is a gate, not a release publisher. For an existing release job, put it downstream of the **same required gate** for the exact release commit, require success, verify the release artifact (for example solution ZIP), and publish only that tested artifact. Never assume a separate tag-triggered check automatically prevents another independent publish workflow.

### Exceptions and updating

Local suppressions and modified central configuration are always rejected. A deviation is approved in the central `exceptions.json`, through a reviewed pull request in this repository. Each entry names one repository, one rule and exactly one file, and records rationale, risk, compensating check, approver, approval date and expiry (at most one year).

- Only rules in `EXCEPTABLE_RULES` can be excepted, currently `no-restricted-syntax`, which guards the global Client API in PCF projects.
- The registry is copied into `.engineering/` and checked against a digest in the verifier. An entry has no effect in another repository.
- An expired entry fails the gate, including the weekly scheduled run. Renewing it is a deliberate central change.
- Renaming a repository ends its exceptions. Update `repository` here, rename the repository, then upgrade the project.
- After editing `exceptions.json`, update `EXCEPTIONS_DIGEST` in `engineering.py` and the verifier hash in `quality.yml`; the self-tests check both.

To upgrade a project, check out the reviewed standards commit and run this from a branch of the project:

```sh
python ../engineering-standards/engineering.py init --upgrade --install
```

It replaces the managed files and the agent block, and repins every workflow that calls the central gate. Without `--upgrade`, `init` refuses to overwrite different content. Pin a commit that is on `main`. After a squash merge, run it again, because the merged commit has a different SHA from the reviewed branch.

### Limits

The script does not objectively judge architecture, all vulnerabilities, unused dynamic packages, all code duplication, license compliance or runtime performance. Use review and project-specific evidence as specified in the policy. Local copies are pinned, not auto-updating. Repo writers could modify workflow callers or create misleading test scripts; reviewed workflow changes and required checks are indispensable. Cross-repository calls, branch rules and actual PCF/PowerShell projects need pilot verification before broad adoption.
