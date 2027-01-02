# The standards

The verifier checks what a tool can measure. This page describes the rest: what I expect from code, and what to look for in a review.

## Keep it simple

- Use the simplest solution that meets the requirement. That is not the same as the shortest code.
- Prefer what the platform or language already offers over a new dependency or your own version of it.
- Write small functions with clear names and explicit errors.
- Don't build for a future that nobody asked for. More complexity needs a reason you can show.

## Dependencies

- Add a dependency only when it earns its place. Look at its need, license, security and maintenance.
- Commit the lockfile. Pin GitHub Actions to a full commit SHA.
- Don't use deprecated code. Replace it while the old way still works.
- Fix every known vulnerability, also a moderate one and also in a build tool. No fix yet? Request an exception with an end date.
- Remove what is no longer used, after checking that the build and dynamic imports don't need it.

## Versions

Predictable is better than new. For tools, runtimes and dependencies:

1. **Use the LTS version** (Long Term Support) when there is one, for example for Node.js, PowerShell and .NET.
2. **No LTS?** Use the newest stable version within the current major version.
3. **Move to a new major version later**, when it has been out for a few months and the tools around it support it.
4. **Install security fixes right away**, separate from other updates.

Dependabot does the routine: once a month, in one pull request, within the current major version. See the [setup](setup.md#dependabot).

Pin the exact version, so that everybody and CI use the same one. Try an update of these standards on a real project before you merge it.

## Tests

- Changed behavior gets a test, including the case where it fails.
- Never change an expected result only to make a test pass.
- A mock proves your assumption, not the platform. Test against the real host before a release, and write down what you tested.

## Exceptions

Don't silence a rule. Fix the finding, or request an [exception](setup.md#exceptions) with a reason, a risk, a check that compensates for it, and an end date.

## Releases

- Release only from a commit that passed the gate.
- Publish the artifact that you verified. Don't rebuild it afterwards.
- Keep the changelog and the version number in step with the release.

## Secrets and customer data

No credentials, customer names, tenant details or exports from a real environment in a repository, also not in a test file or in the history. Gitleaks finds keys and tokens. It does not recognize a customer name, so look at your changes before you commit.

## PCF

- Power Fx first. If a maker can do it with a formula, it doesn't belong in a control.
- Use the documented [`context` APIs](https://learn.microsoft.com/en-us/power-apps/developer/component-framework/reference/), not the global `Xrm` object or the page around the control.
- Use the [platform libraries](https://learn.microsoft.com/en-us/power-apps/developer/component-framework/react-controls-platform-libraries) for React and Fluent, and declare only what you use.
- Call `notifyOutputChanged` only when an output changed. Clean up timers and listeners in `destroy`.
- Check keyboard use, screen readers and small screens in the app itself.

Microsoft's [best practices for code components](https://learn.microsoft.com/en-us/power-apps/developer/component-framework/code-components-best-practices) are the starting point.

## PHP

- Start every file with `declare(strict_types=1)`.
- Give every parameter, property and return value a type. Describe what is in an array.
- Check input from outside once, at the edge, and turn it into a type that the rest of the code can trust.
- Keep the framework at the edge too. A small class without the framework is easy to test.
- Escape output where you print it.

## .NET

- Use .NET 10, the LTS version. Use .NET Framework 4.8 only when the host supports nothing else, such as a plug-in in Dataverse.
- Keep the host at the edge. A plug-in reads its input, calls a class that knows nothing about Dataverse, and writes the result.
- A plug-in keeps no state between calls, because one instance handles many.
- Dispose what you open, and pass the culture when you format a date or a number.
- Throw an `InvalidPluginExecutionException` with a message that tells the user what to do.

## PowerShell

- Everything that changes something supports `-WhatIf` and asks for confirmation.
- Return objects, not formatted text, so others can build on your command.
- Report what could not be checked. An incomplete result must never look like a good one.
- Export only the commands that users need.
