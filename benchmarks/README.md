# Performance benchmarks

From the repository root, run `python -m benchmarks.runner` to benchmark Flask
requests against isolated temporary databases with 50, 150, 500, 1,000, 5,000,
and 10,000 rows in each application table. The runner checks table counts and
foreign keys before each size, warms up each operation once, and records three
timed requests per operation in `benchmarks/results/<module>.csv`. It records
failures in the module CSV or `errors.csv` and exits nonzero if any request or
setup fails. Setup, response validation, and cleanup are outside the timed
interval. The existing application database is not modified.

The workloads include the manager's paginated time-off page (which loads and
filters requests before pagination), employee qualification search, a full
forecast range, and schedule events containing all assignments in one shift.
The shift-management page renders the three active shifts and all synthetic
workdays, roles, and staffing requirements. The assistant's budget question uses a Monday schedule
containing all assignments and seven approved daily forecasts; its answer is
checked against the fixture's labor cost and budget.
Other page and fixed-range requests are included as baselines, not as claims
that every response grows with database size. Synthetic inactive shifts and
workdays make those tables the requested size while retaining the real
three-shift, seven-day active grid; synthetic lookup rows and the concentrated
schedule are stress fixtures, not a representative staffing distribution.

Assistant requests default to the keyword-parser fallback to avoid measuring
variable Ollama latency; CSVs record the assistant's degraded status. Use
`--assistant-mode live` to include the local model (a fallback response is
recorded as a failure), `--sizes` to choose sizes,
`--repeats` to change the number of samples, and `--output-dir` to choose
another output directory. Running the benchmark overwrites its per-module CSVs.
Older standalone result files are not updated by this runner. Run
`python -m unittest benchmarks.test_benchmarks -v` to validate the benchmark
fixtures and checks.

The repository ignores `benchmarks/`, including the scripts and results.
