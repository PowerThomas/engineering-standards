# Changelog

The version is the one in `engineering.py`. Projects stay on their version until you [upgrade](docs/setup.md#upgrade-a-project) them.

## 1.6.0 - 2027-01-02

- Added a profile for .NET: the analyzers of Microsoft with every warning as an error, `dotnet format`, your own tests, and a check for vulnerable NuGet packages, also the packages behind your packages.
- Deprecated code, unused code and a possible null value stop the check. The limit for complexity is the same as for TypeScript.
- Projects use .NET 10. .NET Framework 4.8 is allowed for a host that needs it, such as Dataverse for plug-ins. Older versions stop the check.
- A PCF or TypeScript project can contain C#, such as a plug-in next to a control. One command then checks both. Until now, the C# was skipped without a message.
- Muted warnings stop the check in C# code, project files and `.editorconfig`.
- No rule changed for TypeScript, PowerShell and PHP. Without C#, a project does not need to upgrade.

## 1.5.0 - 2027-01-01

- Added a profile for PHP with Composer: PHPStan with the strict and deprecation rules, PHP_CodeSniffer with PSR-12, `composer audit` and your own tests.
- The limits for complexity and depth are the same as for TypeScript.
- Comments that mute PHPStan or PHP_CodeSniffer stop the check, and so do audit settings in `composer.json`.
- The `format` command also works for PHP.
- No rule changed for the other profiles, so those projects do not need to upgrade.

## 1.4.0 - 2026-12-31

- Deprecated code stops the check. TypeScript now uses the strictest rules of typescript-eslint, which also find forgotten promises, unsafe values and conditions that never change.
- Three settings keep these rules useful. The test functions of Node may stand alone, because Node waits for them. A number in a text is fine, and so is a short arrow function without a result.
- A moderate vulnerability stops the check too. Until now, only high and critical did.
- When a vulnerability has no fix yet, one advisory can have an exception with an end date.
- Every TypeScript file must be part of `tsconfig.json`, because the rules need its types.

To upgrade a TypeScript or PCF project, expect new findings. For PowerShell, no rule changed.

## 1.3.0 - 2026-12-29

- `no-restricted-properties`, which guards `window.parent` in PCF projects, can now have an exception too. An HTML web resource on a form has no other supported way to reach that form.
- Added EXC-0002 for Form Blocks in `model-driven-toolkit`. No other rule changed, so other projects do not need to upgrade.

## 1.2.0 - 2026-12-28

- The checks skip `.astro`, the folder with files that Astro generates. No other rule changed, so other projects do not need to upgrade.
- Added lessons for an Astro site.
- Added how to use Dependabot next to these standards.

## 1.1.0 - 2026-12-28

- Added how to choose versions: LTS first, then the newest stable version within a major version.
- Updated PSScriptAnalyzer to 1.25.0, Pester to 5.9.2 and eslint-plugin-security to 4.2.1. The last one adds a rule that finds invisible characters in code.
- Updated the GitHub Actions `checkout` and `setup-node` within version 6.
- TypeScript for the linter stays on 5.9.3, because typescript-eslint does not support version 7 yet.

To upgrade a PowerShell project, install the new versions of PSScriptAnalyzer and Pester on your computer too.

## 1.0.0 - 2026-12-27

The standards are in use in several projects, so this is no longer a pilot.

- Rewrote the documentation: what is checked today, how to set it up, and how to make your own version.
- The generated workflow also runs on pushes to `master`. Until now, projects with that default branch were not checked after a merge.
- Added lessons from the first PowerShell project.
- No rule was added or changed.

## 0.3.1 - 2026-12-27

- Moved exception EXC-0001 to the new name of the Model-Driven Toolkit repository.
- The repository is public, with the MIT license.

## 0.3.0 - 2026-12-26

- Added the `format` command and `init --upgrade`.
- Applied the lessons from the first PCF project.

## 0.2.0 - 2026-12-26

- Added exceptions that are approved centrally, for one file, with an end date.

## 0.1.0 - 2026-12-26

- First version, with profiles for TypeScript, PCF and PowerShell.
