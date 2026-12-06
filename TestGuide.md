# Running Tests
First, Navigate to the base WorkforceIQ folder.

Then, run unit tests:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```
Or, run Module Tests
```bash
python -m unittest discover -s . -p "*Tests.py"-v
```
Our `CI.yml` file runs both of these commands with every push and pull request.
