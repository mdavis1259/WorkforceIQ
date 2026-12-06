# WorkforceIQ

WorkforceIQ is an AI-assisted workforce planning and scheduling platform developed as part of the CMSC 495 Computer Science Capstone course.

The WorkforceIQ Alpha Release demonstrates integrated workforce forecasting, scheduling, employee management, user administration, and AI-assisted workforce analysis through a unified web application.

The WorkforceIQ final presentation for CMSC represents a culmination of the concepts presented in the alpha, including time-off requests, integration of availability with the AI and Scheduling, and of Forecasting with Scheduling.


# Team

- Merrill Davis
- Stephen Douba
- Leia Gabriele

# Running the Program
Please follow the steps outlined in  [InstallationGuide.md](./InstallationGuide.md) to install and run the program.

Once you are at <http://localhost:5000/login> and you can see the login page, please read [UserManual.md](./UserManual.md) for detailed instructions on how to navigate  the program

This README file contains general notes on the development of WorkforceIQ and the application workflow.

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


WorkforceIQ is intended to be used in the following order. For more detail on how to do the following steps, please see the relevant sections of `UserManual.md`

**WorkforceIQ operational workflow:**

1. Configure Staffing Requirements
2. Generate Draft Forecast
3. Review Forecast
4. Approve Forecast
5. Generate Schedule
6. Review Labor Analysis
7. Correspond with the AI Assistant


## 1. Login

Log in using a Manager or Administrator account.

## 2. Configure Staffing Requirements

Define staffing requirements in Shift Management based on the desired active:

- Workday
- Shift
- Role
- Required staffing levels

These requirements serve as the basis for schedule generation.

## 3. Generate Forecasts

Navigate to the Forecasting module and generate a draft forecast.

Forecasts provide:

- Projected sales
- Forecast high and low ranges
- Labor budget estimates

## 4. Review and Approve Forecasts

**Forecast approval is a required step before schedule generation.**

After generating a forecast, managers should review:

- Projected sales
- Forecast ranges
- Labor budget estimates

If necessary, forecast values may be adjusted prior to approval.

Only approved forecasts will be used for schedule generation. The Scheduling module relies on approved forecast data when evaluating labor budgets and labor variance reporting.

## 5. Generate Weekly Schedules

After forecasts are approved, and you see 

```
Status
✅ Approved
```
Click 
`Generate Draft Schedule`

The scheduling engine evaluates:

- Staffing requirements
- Employee qualifications
- Employee availability
- Weekly hour limits
- Shift conflicts

## 6. Review Labor Analysis

After draft schedule generation, managers can review:

- Scheduled labor cost
- Forecasted labor budget
- Labor variance analysis

This helps evaluate whether generated schedules align with planned labor spending.

## 7. Approve the Weekly Schedule
**Warning: Once approved, a schedule can no longer be edited**

Once the draft week has been reviewed and you are sure you no longer want to make any changes, click 
`Approve Schedule`

## 8. Use the AI Assistant

Open **AI Assistant** in the navigation bar. It is available to Managers and Administrators and is read-only: it never changes data.

### Questions the assistant can answer

| Question type | Example | What you get |
|---|---|---|
| Who is available for a shift | "Who is available to cover the Friday evening shift?" | Employees marked available for that shift, with their role |
| Who is qualified | "Who is qualified as an associate?" or "Who is qualified to give First Aid?" | Employees with that role or qualification |
| Is a week within budget | "Is next week within budget?" or "Is the schedule for 2026-11-30 within budget?" | Projected labor cost for the week (hours × hourly rate from the saved schedule) compared with the forecast labor budget, with a within-budget or over-budget verdict |

Tips for good questions:

- Name the day for availability questions and qualification questions that name
  a shift: a weekday (Friday), `today`, `tomorrow`, or a date like `2026-11-20`.
- Name the shift: the morning, afternoon, or evening shift.
- Name a role or qualification, such as Associate or First Aid / CPR.
- Questions must be 3 to 500 characters.
- For budget questions, say the week: `this week`, `next week`, `last week`, or a date for the start of the week in ISO format: ex. `2026-11-30`.
- A budget answer needs an **approved forecast** and a **generated schedule** for that week. If either is missing, the assistant says which one to create first.
- If the forecast has not been approved yet, the answer says so.

If the question is missing a detail, the assistant asks for it (for example, "Which day do you mean?"). If it is not one of the supported types of questions, it lists the supported types.

### Not available from the AI

- Questions about wages or hourly rates. Wages are never sent to the AI model or shown in its answers.
- Changing schedules or employee records.

### How it works

Llama 3.2 (through Ollama) only works out what the manager is asking. The answer itself always comes from the database and is re-checked against availability and qualification rules. If Ollama is not running or returns unusable output, a keyword parser answers the question and the page shows a notice that the AI model was not available.

---

# Current Modules

## Authentication

- Login
- Registration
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
- Time Off Requests - creation and management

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

# Legacy: Alpha Release Overview

Our Alpha Release demonstrated:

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

# Known Limitations

Current limitations include:

- SQLite development database
- Basic forecasting model
- Limited reporting functionality
- Limited schedule optimization rules
- Limited schedule fairness rules
- AI Assistant and Schedule treat unset availability enrties as available; it is the employee's responsability to list the shifts they are unavailable for

---

# Educational Use Notice

WorkforceIQ is an educational software project developed for the CMSC 495 Computer Science Capstone course.

The application is intended for academic and demonstration purposes and is not currently intended for production workforce management operations.
