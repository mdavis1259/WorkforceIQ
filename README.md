# WorkforceIQ

WorkforceIQ is an AI-assisted workforce planning and scheduling platform developed as part of the CMSC 495 Computer Science Capstone course.

The WorkforceIQ Alpha Release demonstrates integrated workforce forecasting, scheduling, employee management, user administration, and AI-assisted workforce analysis through a unified web application.

---

# Team

- Merrill Davis
- Stephen Douba
- Leia Gabriele

---

# Repository Workflow

The WorkforceIQ team uses a collaborative Git workflow designed to maintain code quality and project stability.

## Development Process

- Create feature branches for all development work.
- Submit completed work through Pull Requests (PRs).
- Review code prior to merging whenever possible.
- Avoid direct development on the `main` branch.
- Avoid force pushes to shared branches.

Example workflow:

```bash
git checkout -b feature-branch
git add .
git commit -m "Implement feature"
git push -u origin feature-branch
```

---

# Alpha Release Overview

The Alpha Release demonstrates:

- Authentication and user login
- Employee management
- User management
- Employee availability management
- Demand forecasting
- Labor budget forecasting
- Staffing requirements management
- Automated schedule generation
- Labor cost analysis
- AI Assistant for shift availability and qualification questions
- Automated testing
- GitHub Actions CI/CD integration

---

# Time-off requests

On the availability calendar, select **New Time-Off Request** and choose an
inclusive start and end date. Saving creates a pending request and displays it
as a yellow background on the calendar. Managers and administrators create
requests from their own availability view; the button is hidden when viewing
another employee's availability. Dates cannot be before today; the server
validates today using its local time zone. Requests cannot overlap any existing
non-cancelled request for the same employee.
Managers and administrators can review pending requests on another employee's
availability calendar or the time-off list. Select Approve or Deny, then confirm
the decision; Close discards the selection. Approved time off appears as a
green calendar background and denied time off appears red. Shift events on
approved days are unavailable for editing and appear red in the weekly view;
their dots appear red in the monthly view.

---

# Requirements

## Python

Python 3.11 or later.

## Ollama

The AI Assistant requires Ollama and the Llama 3.2 model.
If Ollama is not running, the assistant falls back to a simpler keyword parser and still answers supported questions.

Install Ollama:

<https://ollama.com>

Pull the model:

```bash
ollama pull llama3.2
```

Verify installation:

```bash
ollama list
```

Expected output:

```text
llama3.2
```

---

# Installation

Clone the repository:

```bash
git clone <repository-url>
cd workforceiq
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Initialize the database:

```bash
python database/init_db.py
```

Start the application:

```bash
python app.py
```

Open:

```text
http://localhost:5000
```

---

# Running Tests

Run the full test suite:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

Run Forecasting tests:

```bash
python -m unittest forecasting.ForecastTests -v
```

Run Scheduling tests:

```bash
python -m unittest scheduling.SchedulingTests -v
```

Run User Management tests:

```bash
python -m unittest user_management.UserTests -v
```

## Performance benchmarks

Run the opt-in benchmark from the project root:

```bash
python benchmarks.py
```

By default this tests database sizes of 500, 1,000, and 10,000 rows,
with three measured repetitions per operation. To choose different sizes,
repetitions, or an output folder:

```bash
python benchmarks.py --sizes 1000 5000 20000 --repeats 5 --output-dir benchmark_results
```

Each size must be between 21 and 1,000,000. The script creates a temporary
database using the project's initializer and synthetic data; it does not modify
the application database. Employees, users, availability entries, time-off
requests, forecasts, schedules, and shift assignments each have the specified
number of rows. Other tables retain the initializer's small seed data.

The output folder contains a separate CSV for each registered module:
authentication, employee management, availability, forecasting, scheduling,
user management, and assistant. Existing CSVs with these names are overwritten.
Each row contains the database size, operation, repetition, elapsed time in
milliseconds, and HTTP status. In Excel, use a PivotTable to average
`elapsed_ms` by `database_size` and `operation`, then insert a chart.
Filter `result` to `ok` for timings. Failed samples include an error and
continue to the next sample; failed warm-ups use iteration 0. Setup errors
are recorded in `errors.csv`, and the program exits nonzero if any test fails.
Availability includes the manager's all-time-off page. Assistant queries cover
availability and two qualification or role lookups. Assistant rows also record
the answer status, query type, and whether the keyword fallback was used
(`assistant_degraded`); do not compare fallback and model timings as equivalent.

The time-off page displays 25 requests per page by default. Its `page_size`
query parameter accepts 1 through 100; page controls below the table retain the selected
filters. Benchmarks measure the first page and check both its row count and
the total number of matching requests, rather than rendering all requests.

Measurements use Flask's in-process test client, with one unrecorded warm-up
per operation. They include request processing and response generation, but not
network or browser rendering time, database setup, login setup, result checking,
or cleanup. Assistant queries use the application's configured local Ollama
model when available, and otherwise its keyword fallback; model latency is
included in their timings. The scaled records are synthetic, so results are not a
substitute for production load testing. Runs with large sizes can be slow and
memory-intensive; do not run the benchmark concurrently with the app or tests
in the same Python process.

To benchmark only the manager's time-off page, including failed requests:

```bash
python benchmark_time_off.py --sizes 500 1000 10000 --repeats 1 --timeout 120
```

This creates separate temporary databases and writes
`benchmark_results/time_off_all.csv` incrementally. It records HTTP errors,
unexpected row counts, worker failures and timeouts as well as successful
timings. Each sample runs in a separate process, with a 120-second default
timeout including login; timeout rows have no request timing. The process exits
with a nonzero status if any sample fails. Unlike the full benchmark, these
samples do not include an unrecorded warm-up.
Use `--no-timeout` to wait indefinitely for each sample.

---

# Continuous Integration

WorkforceIQ uses GitHub Actions for Continuous Integration.

The CI/CD pipeline automatically:

- Installs project dependencies
- Initializes the application database
- Executes automated tests
- Validates pull requests prior to merge

All code intended for release should successfully pass the CI/CD pipeline.

---

# Application Workflow
> **Important:** WorkforceIQ follows a forecast-driven scheduling process.
> Staffing Requirements should be configured first, followed by Forecast generation and Forecast approval.
> Schedules should only be generated after a forecast has been reviewed and approved by a Manager.


The WorkforceIQ Alpha Release is intended to be used in the following order.

## 1. Login

Log in using a Manager or Administrator account.

---

## 2. Configure Staffing Requirements

Define staffing requirements based on:

- Workday
- Shift
- Role
- Required staffing levels

These requirements serve as the basis for schedule generation.

---

## 3. Generate Forecasts

Navigate to the Forecasting module and generate a draft forecast.

Forecasts provide:

- Projected sales
- Forecast high and low ranges
- Labor budget estimates

---

## 4. Review and Approve Forecasts

**Forecast approval is a required step before schedule generation.**

After generating a forecast, managers should review:

- Projected sales
- Forecast ranges
- Labor budget estimates

If necessary, forecast values may be adjusted prior to approval.

Only approved forecasts should be used for schedule generation. The Scheduling module relies on approved forecast data when evaluating labor budgets and labor variance reporting.

**WorkforceIQ operational workflow:**

1. Configure Staffing Requirements
2. Generate Draft Forecast
3. Review Forecast
4. Approve Forecast
5. Generate Schedule
6. Review Labor Analysis


---

## 5. Generate Weekly Schedules

After forecasts are approved, generate a weekly schedule.

The scheduling engine evaluates:

- Staffing requirements
- Employee qualifications
- Employee availability
- Weekly hour limits
- Shift conflicts

---

## 6. Review Labor Analysis

After schedule generation, managers can review:

- Scheduled labor cost
- Forecasted labor budget
- Labor variance analysis

This helps evaluate whether generated schedules align with planned labor spending.

---

## 7. Use the AI Assistant

Open **AI Assistant** in the navigation bar. It is available to Managers and Administrators and is read-only: it never changes data.

### Questions the assistant can answer in this Alpha

| Question type | Example | What you get |
|---|---|---|
| Who is available for a shift | "Who is available to cover the Friday evening shift?" | Employees marked available for that shift, with their role |
| Who is qualified | "Who is qualified as an associate?" or "Who is qualified for the evening shift on Friday?" | Employees with that role or qualification (and available, if a shift is named) |
| Is a week within budget | "Is next week within budget?" or "Is the schedule for 2026-11-30 within budget?" | Projected labor cost for the week (hours × hourly rate from the saved schedule) compared with the forecast labor budget, with a within-budget or over-budget verdict |

Tips for good questions:

- Name the day for availability questions and qualification questions that name
  a shift: a weekday (Friday), `today`, `tomorrow`, or a date like `2026-11-20`.
- Name the shift: the morning, afternoon, or evening shift.
- Optionally name a role or qualification, such as Associate or First Aid / CPR.
- Questions must be 3 to 500 characters.
- For budget questions, say the week: `this week`, `next week`, `last week`, or a date like `2026-11-30`.
- A budget answer needs a generated schedule and a saved forecast for that week. If either is missing, the assistant says which one to create first.
- If the forecast has not been approved yet, the answer says so.

If the question is missing a detail, the assistant asks for it (for example, "Which day do you mean?"). If it is not one of the supported types, it lists the supported types.

### Not available in this Alpha

- Questions about wages or hourly rates. Wages are never sent to the AI model or shown in its answers.
- Changing schedules or employee records.

### How it works

Llama 3.2 (through Ollama) only works out what the manager is asking. The answer itself always comes from the database and is re-checked against availability and qualification rules. If Ollama is not running or returns unusable output, a keyword parser answers the question and the page shows a notice that the AI model was not available.

For a named shift and day, the assistant uses the availability service, which
checks the matching weekday and approved time off. Under that service's current
rules, an unset entry is treated as available; a missing entry is not.
The assistant loads a fresh, read-only snapshot for each availability-check
pass rather than querying time off separately for every employee.

---

# Current Modules

## Authentication

- Login
- Session management
- Role-based access

## Employee Management

- Employee profiles
- Employee management
- Employee search

## User Management

- User account management
- Role assignment
- Password reset workflow
- Account activation and deactivation

## Availability Management

- Employee availability tracking
- Scheduling support

## Forecasting

- Historical demand analysis
- 14-day forecasting
- Labor budget forecasting
- Draft and Approved forecast workflow

## Scheduling

- Staffing requirements management
- Schedule generation
- Assignment management
- Labor cost analysis

## AI Assistant

- Answers availability and qualification questions for a shift
- Pipeline: intent parsing, query planning, rule validation, response building
- Local Llama 3.2 through Ollama, with a keyword-parser fallback
- Read-only and manager-only; no employee records or wages are sent to the model
- Answers whether a week's schedule stays within the forecast labor budget, using saved schedule assignments and forecast data (read-only; totals only, no individual wages)
- Endpoints: `POST /api/assistant/query` and `GET /api/assistant/health`

---

# Known Limitations

This Alpha Release is intended for demonstration and evaluation purposes.

Current limitations include:

- SQLite development database
- Basic forecasting model
- Limited reporting functionality
- Limited schedule optimization rules
- Ongoing SDS feature implementation
- AI Assistant budget answers compare the whole week's forecast budget with the cost of the saved assignments, so a partly filled schedule can look well under budget
- AI Assistant availability follows the availability service's weekly pattern
  and approved time-off rules; unset entries are treated as available

---

# Project Status

WorkforceIQ is currently in the Alpha Release phase.

Current focus areas include:

- Forecast refinement
- Schedule optimization
- Reporting features
- Administrative workflows
- Expanded AI capabilities, starting with budget questions
- SDS compliance enhancements

---

# Educational Use Notice

WorkforceIQ is an educational software project developed for the CMSC 495 Computer Science Capstone course.

The application is intended for academic and demonstration purposes and is not currently intended for production workforce management operations.
