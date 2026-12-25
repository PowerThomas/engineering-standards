# Engineering Standards

A central, language-independent engineering quality baseline for PowerThomas projects, including work produced by AI coding agents.

## Principles

- One versioned standard, with small technology-specific profiles. Reuse trusted ecosystem tools rather than maintaining custom linters.
- Agents follow the project's `AGENTS.md` and documented validation commands in any local or cloud environment. CI independently enforces the same checks.
- A green pipeline is evidence of the checks performed, not a guarantee of correct or secure software. Review sensitive changes and test real behavior.

## Required quality gates

| Gate | Expected outcome |
| --- | --- |
| Formatting and linting | Consistent style; no unapproved lint violations. |
| Static analysis and type checking | No new blocking diagnostics; type checks pass where applicable. |
| Build and package validation | A clean, reproducible build succeeds; generated artifacts are validated where applicable. |
| Automated tests | All tests pass; changed behavior has meaningful tests, including relevant failure cases. Coverage thresholds are defined per project. |
| Security and secrets | Scan source code and commits for relevant vulnerabilities and exposed credentials. Block actionable high/critical findings and any confirmed exposed secret. |
| Dependency and supply-chain checks | Inspect dependencies and lockfiles for known vulnerabilities and license risk. Review new dependencies and pin trusted CI tooling. |

Document and review any risk exception with an owner, reason and expiry. Never silence failures, weaken checks, alter expected test results or bypass the gate merely to obtain a green build.

## Initial technology profiles (planned)

| Profile | Suggested toolchain |
| --- | --- |
| TypeScript / React / PCF | ESLint, Prettier, TypeScript checks, relevant unit tests, PCF build; validate package/manifest and test the control in its host. |
| PowerShell | PSScriptAnalyzer, Pester, module import and packaging checks. Start with Managed Layer Analyzer. |
| .NET / C# | .NET analyzers, formatting, build and test, dependency auditing. |
| Web projects | Detect the project's languages and framework, use relevant linting/build/test checks; include accessibility and browser smoke tests where appropriate. |

MegaLinter is a candidate for bundling multiple lint tools; code and dependency scanners must be checked for language coverage. GitHub CodeQL can be used where supported and licensed; choose suitable alternatives for private or unsupported repositories. Do not equate formatting with security.

## Implementation plan

1. Establish versioned policy and profile definitions.
2. Implement one reusable GitHub Actions workflow with a stable required quality-gate result. Fail closed when mandatory checks fail or a required profile is missing; make non-applicable checks explicit.
3. Provide a minimal repository onboarding pattern (profile/configuration, agent instructions and workflow caller). The same documented validation commands should work on developer machines and cloud coding agents.
4. Pilot with TypeScript/PCF and PowerShell. Prove a deliberately failing lint/test/security check blocks the gate, and a valid change passes. Add merge protection where the repository plan supports it.
5. Set up scheduled dependency/security checks and review changes to central rules separately. Pin workflow/tool versions; update intentionally with a test and changelog.
6. Expand to additional profiles, including PowerThomas.com, once the baseline is proven.

## GitHub visibility and access

This repository is private initially. Private callers owned by PowerThomas can use shared reusable workflows after Actions access is configured. A public caller cannot directly use a private reusable workflow. Before making any part public, review contents, history, and access; no credentials, client data or internal system details belong here. Public and private security feature availability depends on the GitHub plan.

## References

- [GitHub reusable workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
- [GitHub rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [MegaLinter supported linters](https://megalinter.io/latest/supported-linters/)
- [GitHub code scanning](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-code-scanning)
- [GitHub Copilot custom instructions](https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions)

**Status:** initial design only. Workflows, language profiles, access, mandatory status checks and integration with individual repositories have not yet been implemented or verified.
