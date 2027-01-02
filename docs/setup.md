# Setup

This adds the checks to an existing project with TypeScript and npm, PCF and npm, PowerShell, PHP and Composer, or .NET. It does not create the project itself. For a new control, run `pac pcf init` first. A repository that mixes npm and PowerShell is not supported. C# next to npm is: a control and its plug-in get both checks. A PHP project can contain scripts in another language, but the PHP profile does not lint those.

The setup points to my repository and my rules. If you want to use this for your own projects, start with [your own version](adapting.md).

## What you need

- Git and Python 3.10 or later
- [Gitleaks](https://github.com/gitleaks/gitleaks) 8.30.1 in your `PATH`
- For TypeScript and PCF: Node.js 24 with npm
- For PowerShell: PowerShell 7, PSScriptAnalyzer 1.25.0 and Pester 5.9.2
- For PHP: PHP 8.4 with Composer 2
- For .NET: the .NET 10 SDK, also when your code runs on .NET Framework

The versions matter: CI uses the same ones.

## Add the checks

Clone this repository next to your project and run this from the root of your project:

```sh
python ../engineering-standards/engineering.py init --install
```

It recognizes the kind of project and adds:

- `.engineering/`: the verifier, the rules and the pinned lint tools
- `AGENTS.md`: instructions for AI agents. Your own text in that file is kept.
- `.github/workflows/engineering.yml`: the check for pull requests, `main` or `master`, version tags, and every week

It stops instead of overwriting files that it did not create. The lint tools stay in `.engineering/`, so they don't end up in your own dependencies.

Useful options are `--profile typescript|pcf|powershell|php|dotnet` to choose yourself, and `--project PATH` for another folder.

## Run the checks

```sh
python .engineering/engineering.py verify
```

For TypeScript, PCF, PHP and .NET, format with this command and not with Prettier itself. Prettier would also rewrite the managed files, and then the check fails:

```sh
python .engineering/engineering.py format
```

## What your project must provide

**TypeScript and PCF:** a `package-lock.json`, a `tsconfig.json` that includes every TypeScript file, and the npm scripts `test:ci` and `build`.

**PowerShell:** Pester tests, and a script `engineering-dependency-audit.ps1` in the root that fails when a dependency is not acceptable. If your project has no dependencies, let it fail as soon as one is added. There is a small [example](../fixtures/powershell/engineering-dependency-audit.ps1) in this repository.

**PHP:** a `composer.json` and `composer.lock` in the root, the PHP versions you support under `require`, and the Composer script `test:ci`. Every PHP file in Git is checked, and every new one that Git does not ignore. A framework or CMS in the same folder is not your code, so keep it in `.gitignore`. PHPStan only knows classes that Composer can load, so add the framework that runs your code under `require-dev`.

**.NET:** one solution file that holds every project, tests that `dotnet test` can run, and a `packages.lock.json` for every project. For that last one, add `<RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>` to your project and run `dotnet restore`. Add a [`global.json`](../fixtures/dotnet/global.json) in the root, so that a newer SDK on your computer or in CI does not take over. Projects target `net10.0`. `net48` is allowed for a host that needs .NET Framework, and `netstandard2.0` for a library that both use. The check gives the rules to the build itself, so you don't add analyzers to your project. Your `.editorconfig` can set the layout, but not the severity of a rule.

## Make it mandatory

A check that you can skip is only advice. In GitHub, go to **Settings** > **Rules** > **Rulesets** and add a ruleset for the default branch:

- Restrict deletions and block force pushes.
- Require a pull request. Working alone? Set the number of approvals to 0, because you cannot approve your own pull request.
- Require the status check `quality / Engineering quality gate`, and branches that are up to date.
- Leave the bypass list empty.

## Dependabot

Copy [`.github/dependabot.yml`](https://github.com/PowerThomas/model-driven-toolkit/blob/main/.github/dependabot.yml) from the Model-Driven Toolkit, and remove the npm part if you don't use it. For .NET, use the [block below](#dependabot-for-net). It asks for updates once a month and leaves out two things on purpose:

- **New major versions.** You choose those yourself.
- **These standards.** Dependabot can change the commit in your workflow, but not the managed files in your project. The check then fails. Use the [upgrade](#upgrade-a-project) command instead.

Also turn these on in the repository settings: Dependabot alerts, Dependabot security updates, grouped security updates, and for a public repository Secret Protection with push protection. A security update for `.engineering/node-tools` or `.engineering/php-tools` belongs in this repository, because the files in your project are a protected copy.

### Dependabot for .NET

```yaml
  - package-ecosystem: nuget
    directory: /
    schedule:
      interval: monthly
    cooldown:
      default-days: 7
    groups:
      nuget:
        patterns: ['*']
    ignore:
      - dependency-name: '*'
        update-types: ['version-update:semver-major']
```

It waits a week before it proposes a new version. If a pull request does not update `packages.lock.json`, the check fails: run `dotnet restore --force-evaluate` in that branch.

## Release

The gate does not publish anything. Let your release job depend on it, so that it only runs for a commit that passed:

```yaml
jobs:
  quality:
    uses: PowerThomas/engineering-standards/.github/workflows/quality.yml@<commit SHA>
    with:
      profile: powershell
  publish:
    needs: quality
```

## Upgrade a project

Check out the new version of this repository, create a branch in your project and run:

```sh
python ../engineering-standards/engineering.py init --upgrade --install
```

It replaces the managed files and points every workflow to the new commit. Use a commit that is on `main`.

## Exceptions

An exception is approved in [`exceptions.json`](../exceptions.json), through a pull request in this repository. Each one is for one repository, one rule, and one file or advisory, and lasts at most a year.

- Only the rules in `EXCEPTABLE_RULES` can have one. At the moment those are `no-restricted-syntax`, which guards the global Client API in PCF projects, `no-restricted-properties`, which guards the window around a control, and `npm-audit`, for a vulnerability without a fix. For that last one, `path` is the advisory, such as `GHSA-xxxx-xxxx-xxxx`.
- The PHP and .NET profiles have no exceptions yet.
- An expired exception fails the check, also in the weekly run.
- Renaming a repository ends its exceptions. Change the name here first, then rename and upgrade the project.
- After a change to `exceptions.json`, update `EXCEPTIONS_DIGEST` in `engineering.py` and the hash of `engineering.py` in `quality.yml`. The tests check both.

## Lessons from real projects

### PCF

- **Generate types first.** The check runs `tsc` before the build. Add `"prepare": "pcf-scripts refreshTypes"` to your scripts, so the manifest types exist after `npm ci`.
- **Skip the second lint.** Set `"skipBuildLinting": true` in `pcfconfig.json`. This gate already uses stricter rules than the build.
- **Test every control against its own manifest.** With several controls in one project, `pcf-scripts` merges their types. The compiler then accepts a property that only another control has.
- **Use different names** for the `.pcfproj` and the `.cdsproj`. NuGet rejects two projects with the same name.
- **Outputs before events.** Raise a custom event only after the host has read the new outputs, and test the timing in a real app.

- **Check which version the app loads.** The lint tools read the newest types of Fluent, but the app can load an older version. Look there before you replace deprecated code with the advised new way.
- **An unnecessary check can be needed.** TypeScript does not know that the first item of a list can be missing. Correct the type, and keep the check.
- **A vulnerability in a build tool.** When the maker of the tool has no update, try a safe version of only that package with `overrides` in `package.json`. Run the build and the tests, and remove it after the next update of the tool.

### .NET

- **A plug-in for Dataverse runs on .NET Framework.** Put the logic in a library for both `net48` and `net10.0`, and keep the plug-in itself thin. The tests then run on .NET 10, also on Linux.
- **Set `LangVersion` for .NET Framework.** The default there is C# 7.3, which has no null checks.
- **A vulnerability behind your package.** Add the vulnerable package to your project yourself, with the newest safe version in the same major version. Remove it when the package that brought it is updated.
- **Generated code belongs in a folder `generated`.** A file with an `<auto-generated>` comment anywhere else stops the check, because the analyzers skip it.

### Astro

- **Use the TypeScript profile.** Add `"prepare": "astro sync"` to your scripts, so the content types exist when `tsc` runs.
- **Check the components yourself.** ESLint, Prettier and `tsc` do not read `.astro` files. Start `test:ci` with `astro check`.

### PowerShell

- **Test the request, not only the mock.** All tests passed while Dataverse refused a request without a content type. A small local web server in the test now catches that.
- **Test the module as a user gets it.** Import it through the manifest and replace only the network and external programs.
- **Try both sign-ins.** A script that works with your own account still has to prove itself as a service principal in a pipeline.

### PHP

- **Cover the other files yourself.** PHPStan and PHP_CodeSniffer do not read Twig, YAML or JavaScript. The check names the types of files that it skipped. Test those in `test:ci`.
- **Test every PHP version you support.** The gate runs on one version. Use a matrix in your own workflow for the others.

## Limits

The verifier does not judge architecture, licenses, performance or accessibility, and it does not find every vulnerability. Someone with write access can still write an empty test. That is why reviews and protected branches stay necessary.
