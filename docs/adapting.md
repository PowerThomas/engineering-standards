# Make your own version

You can use this repository as a starting point. Fork it instead of pointing your projects to mine: my rules change when my projects need it, and my exceptions are not yours.

## Only looking for ideas?

These parts are useful on their own:

- [`docs/standards.md`](standards.md): rules to copy into your own `AGENTS.md` or review checklist
- [`.github/workflows/quality.yml`](../.github/workflows/quality.yml): a reusable workflow that checks its own verifier before it runs
- [`exceptions.json`](../exceptions.json): exceptions with a reason, an approver and an end date
- The ESLint rules and the PowerShell check at the top of [`engineering.py`](../engineering.py)

## Make it yours

1. Fork the repository. Keep it public, or allow your other repositories to use its workflows under **Settings** > **Actions** > **General**.
2. Change `REPO` at the top of `engineering.py` to your own repository.
3. Change the rules you don't agree with. They are in the same file: `ESLINT`, `PRETTIER`, `PS` for PowerShell, `PHPSTAN` and `PHPCS` for PHP, the names that start with `DOTNET` for .NET, and `BLOCK` for the agent instructions.
4. Leave `exceptions.json` as it is until you have your own. The entry in it only applies to my repository, and the tests use it as an example.
5. Calculate the new hash of `engineering.py` and put it in `.github/workflows/quality.yml`. The workflow refuses to run a verifier that it doesn't know.

   ```sh
   sha256sum engineering.py
   ```

6. Run the tests, and merge when they pass:

   ```sh
   python -m unittest -v test_engineering.py
   ```

Then follow the [setup](setup.md) for your first project, with your own repository instead of mine.

## Why the hashes?

Every project has a copy of the verifier. Without a check, somebody could weaken that copy and still get a green result. The workflow compares it with the hash before it runs any code from the project. The verifier then checks the rules and the lint tools in the same way.
