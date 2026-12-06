# Running Tests
First, Navigate to the base WorkforceIQ folder.

Then, run unit tests:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```
Or, run Module Tests
```bash
python -m unittest discover -s . -p "*Tests.py" -v
```
The CI workflow runs both commands with every push and pull request, even if the first test suite fails, so results from both suites are reported.
