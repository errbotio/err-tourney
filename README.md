err-tourney
===========

*This is a plugin for [errbot](https://errbot.io/)
to manage ELO player rankings and direct elimination tournaments.*


Installation
------------

### Using Errbot's `!repos install`

Execute `!repos install errbotio/err-tourney`.

### Using `pip` (entry point package)

```bash
pip install git+https://github.com/errbotio/err-tourney.git
```

Errbot will automatically discover the plugin via the `errbot.plugins` entry point.


Usage
-----

Execute `!help Tourney` to get an overview of available commands.

### Examples

```text
!elo add alice
!elo add bob
!elo match alice bob alice
!elo rankings
!elo stats
!elo remove bob
!elim start alice bob carol dave
!elim cancel
```


Testing & Development
---------------------

Requires Python 3.12 or newer.

1. Create a virtual environment and install the plugin with development dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install ".[dev]"
   ```

2. Run the test suite:

   ```bash
   pytest -v
   ```

3. Run linting, import sorting, and formatting checks (or install the git pre-commit hook):

   ```bash
   ruff check .
   ruff format --check .
   ```

   To run checks automatically before every commit:

   ```bash
   pre-commit install
   pre-commit run --all-files
   ```
