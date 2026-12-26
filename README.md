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

## Consistent verification from development to release

- Define one versioned validation contract per profile (for example `npm run verify`, `dotnet` build/test with centrally configured analyzers, or a shared PowerShell verification entry point).
- Run the same required checks, rule configurations, severity thresholds, locked dependency versions and compatible tool versions locally, in cloud coding agents, in pull-request CI and before release. Local hooks can provide early feedback but are not the enforcement boundary.
- A release must be built and verified from the exact release commit, including production bundling, package contents, and project-specific smoke tests. Publish only verified artifacts; record the source commit, policy/tool versions and artifact digest. Never rebuild a different unverified artifact for publication.
- Prefer centrally maintained, versioned packages when useful: npm shared ESLint/Prettier configuration for JavaScript, TypeScript, React and PCF; NuGet/MSBuild shared analyzers and rules for C#; a versioned PowerShell module or settings package for analyzer rules. GitHub Packages is a candidate for npm/NuGet distribution; support for private packages must be tested with authorized cloud agents and CI. Never embed credentials or rely on a local Docker environment.

## Maintainability, simplicity and resource efficiency

Use the simplest implementation that meets requirements, not the shortest code at any cost. Prefer supported platform and language APIs, cohesive functions, clear names, explicit errors and type safety over unnecessary abstraction, large frameworks or speculative features. A more complex approach requires evidence (correctness, reliability, accessibility, performance or platform constraints).

Add enforceable, profile-specific checks for:
- Unused imports, variables, unreachable/dead code, duplicate code, excessive nesting and complexity. Start with strict, documented recommended rule sets; calibrate explicit complexity and duplication thresholds using pilot projects, not arbitrary line counts.
- Unused direct dependencies, unnecessary transitive dependencies, duplicated libraries, version drift and lockfile consistency. Prefer native capabilities when suitable; review new dependencies for need, licensing, security and maintenance. Dynamic/build-time dependencies require validation rather than blind deletion.
- Production artifact size, bundle composition and regression budgets where relevant. Measure actual build output instead of assuming import style alone reduces size. Profile runtime behavior for important paths (latency, allocation, rendering, network requests); keep performance checks meaningful for the project.
- Architecture and supported API usage: lint/structural rules where feasible, broader security checks guided by OWASP ASVS for web-facing applications, and human or AI-assisted code review for design choices that cannot be measured mechanically.

A successful static analysis does not prove a design is optimal. A reviewer should look for needless code and dependencies, repeated work, poor error handling and misuse of platform APIs.

## Strict rules and centralized exceptions

Enable strict applicable lint/analyzer rules and fail on blocking diagnostics. Aim for zero warnings from required rule sets after the initial baseline is established. Do not blanket-enable mutually conflicting or irrelevant rules. A project may not silently weaken the shared policy, add suppression comments, lower thresholds or skip gates. Store approved exceptions in a centrally versioned registry with repository/profile, rule ID, exact scope, rationale, risk, compensating check, approver, approval date and expiry or review date. CI should validate the registry and reject unapproved or expired deviations. A central policy change requires review and a passing test in the affected profiles.

## PCF-specific standards

- Prefer documented PCF `context` APIs (including `context.webAPI` where supported) over global Xrm objects or access to the host application DOM. Verify target host limitations; Dataverse-dependent Web API is not supported in Canvas PCF.
- Prefer React controls with supported Power Apps platform libraries when they meet the requirements. Declare only the necessary platform libraries/resources and feature usage in the manifest. Remove unused Fluent declarations if Fluent is not used. Supported shared React and Fluent libraries need not be bundled again; bundle other required code safely and avoid external script loading.
- Verify lifecycle behavior: do not call `notifyOutputChanged` unnecessarily, perform only necessary updates in `updateView`, avoid repeated or redundant API calls, and clean up timers, observers and event listeners in `destroy`. Include host-aware tests for responsiveness, accessibility, and error handling.
- Validate the manifest and production build; review bundle size and dependencies; package the control in a solution with the correct version and run applicable solution-quality checks. For releases, verify the actual package and test in a non-production host before publishing.

References: [Microsoft PCF best practices](https://learn.microsoft.com/en-us/power-apps/developer/component-framework/code-components-best-practices), [React platform libraries](https://learn.microsoft.com/en-us/power-apps/developer/component-framework/react-controls-platform-libraries), [PCF limitations](https://learn.microsoft.com/en-us/power-apps/developer/component-framework/limitations), [OWASP ASVS](https://asvs.owasp.org/).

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

## Pilot implementation (0.1.0)

The first initializer and reusable workflow are implemented on `main`. See [onboarding](docs/onboarding.md) for setup, requirements, the exact verification command, and limitations. The TypeScript fixture passed a real local lint, formatting, typecheck, audits, tests, build and Gitleaks run; a deliberately unused variable failed the same gate. Ten initializer/orchestrator tests pass. [GitHub Actions self-test #1](https://github.com/PowerThomas/engineering-standards/actions/runs/51864207174) also verified both clean synthetic TypeScript and PowerShell projects pass, while deliberate lint violations fail. The [main-branch self-test](https://github.com/PowerThomas/engineering-standards/actions/runs/51864324935) passed after merge. The central repository is private; its reusable workflow is accessible only to private repositories owned by PowerThomas. An active ruleset requires pull requests, up-to-date branches, and all three CI checks on `main`, and blocks deletion/force-push. An actual PowerShell project still needs validation. Granular central exceptions are available since 0.2.0 (`exceptions.json`). The PCF profile and a cross-repository call were verified with a real project in [pcf-navigation-manager](https://github.com/PowerThomas/pcf-navigation-manager/actions/runs/52017621918). Actual publish orchestration, comprehensive language-specific security/performance coverage and .NET profile are subsequent increments.
