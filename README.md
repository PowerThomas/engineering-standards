![Engineering Standards: one command, the same checks everywhere](docs/images/banner.png)

# Engineering Standards

[![Self-test](https://github.com/PowerThomas/engineering-standards/actions/workflows/self-test.yml/badge.svg?branch=main)](https://github.com/PowerThomas/engineering-standards/actions/workflows/self-test.yml)
[![Changelog](docs/images/badge-version.svg)](CHANGELOG.md)
[![License: MIT](docs/images/badge-license.svg)](LICENSE)

These are the standards I use for my own projects, whether I write the code myself or let an AI agent do it. One command checks a project. The same checks run in GitHub Actions before anything is merged.

I made them for my own repositories, so the choices are mine and they can change. You are welcome to look around, take ideas from it, or [make your own version](docs/adapting.md).

## Why

An AI agent writes code quickly, and it can also quickly switch off a warning to get a green check. These standards make that harder:

- **One standard, many projects.** The rules live here. A project gets a copy with a fixed version, not its own variation.
- **The same check everywhere.** You, an agent and CI all run the same command with the same tool versions.
- **No quiet shortcuts.** Suppression comments and changed rule files fail the check. An exception needs a reason, an approver and an end date.
- **Honest about its limits.** A green check shows that these checks passed. It does not prove that the design is good or that the product works in its host.

## What is checked

| | TypeScript | PCF | PowerShell | PHP | .NET |
| --- | --- | --- | --- | --- | --- |
| Lint | ESLint strict with type information, security rules, and no deprecated code | Same, and no global `Xrm` or access to the parent page | PSScriptAnalyzer without warnings | PHPStan level 8 with strict rules, and no deprecated code | Microsoft analyzers, all security rules, no warnings and no deprecated code |
| Formatting | Prettier | Prettier | Not checked | PHP_CodeSniffer, PSR-12 | `dotnet format`, whitespace |
| Complexity | At most 10 per function, 4 levels deep | Same | Not checked | Same | At most 10 per function |
| Types and build | `tsc` and your build | `tsc` and the production build | Not applicable | Types by PHPStan, no build | Release build with null checks |
| Tests | Your `test:ci` script | Your `test:ci` script | Pester | Your `test:ci` script in Composer | `dotnet test`, no skipped tests |
| Dependencies | `npm audit`, from moderate | `npm audit`, from moderate | A check that you write for your project | `composer audit` | NuGet audit, from moderate |
| Size | Not checked | At most 1 MiB per control | Not checked | Not checked | Not checked |
| Secrets | Gitleaks, files and full Git history | Same | Same | Same | Same |

A PCF or TypeScript project can also contain C#, such as a plug-in. It then gets both checks.

## How it works

`init` copies the rules, the verifier and the instructions for AI agents (`AGENTS.md`) into your project, and adds a GitHub workflow. From then on you run one command:

```sh
python .engineering/engineering.py verify
```

The workflow calls the [quality gate](.github/workflows/quality.yml) in this repository at a fixed commit. A new version of the standards never changes a project until you upgrade it on purpose.

See [setup](docs/setup.md) for the steps.

## Where I use it

| Project | Profile |
| --- | --- |
| [Model-Driven Toolkit](https://github.com/PowerThomas/model-driven-toolkit) | PCF |
| [Unmanaged Layers Analyser](https://github.com/PowerThomas/unmanaged-layers-analyser) | PowerShell |

## In this repository

| File | What it is |
| --- | --- |
| [docs/standards.md](docs/standards.md) | The standards themselves: how I want code to be written and reviewed |
| [docs/setup.md](docs/setup.md) | Add the checks to a project, upgrade it, and lessons from real projects |
| [docs/adapting.md](docs/adapting.md) | Make your own version |
| [engineering.py](engineering.py) | The setup and the verifier, in one Python file without dependencies |
| [exceptions.json](exceptions.json) | Every approved exception, with its reason and end date |
| [CHANGELOG.md](CHANGELOG.md) | What changed per version |

## Feedback

Questions and ideas are welcome in the [issues](https://github.com/PowerThomas/engineering-standards/issues). I only add what my own projects need, so for bigger changes your own version is the better choice.

## License

[MIT](LICENSE) © Thomas van der Waard
