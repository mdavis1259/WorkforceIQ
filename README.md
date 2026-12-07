# WorkforceIQ

WorkforceIQ is an AI-assisted workforce planning and scheduling platform developed as part of the CMSC 495 Computer Science Capstone course.

The WorkforceIQ Alpha Release demonstrates integrated workforce forecasting, scheduling, employee management, user administration, and AI-assisted workforce analysis through a unified web application.

The WorkforceIQ final presentation for CMSC represents a culmination of the concepts presented in the alpha, including time-off requests, integration of availability with the AI and Scheduling, and of Forecasting with Scheduling.


# Team

- Merrill Davis
- Stephen Douba
- Leia Gabriele

# Running the Program
Please follow the steps outlined in the [Installation Guide](docs/InstallationGuide.md) in docs/ to install and run the program.

Once you are at <http://localhost:5000/login> and you can see the login page, please read the [User's Manual](docs/UserManual.md#welcome) in docs/ for detailed instructions on how to log in and navigate the program

**For Capstone Final Project Only**

Normally, a user would recieve their ID and use it to register for an account. Here are 3 IDs for purposes of the final. This would be removed in release.

| Employee ID | Level |
| ----------- | ----- |
| 10 | Employee |
| 11 | Manager |
| 12 | Administrator |


Please read the [User's Manual](docs/UserManual.md#welcome) in docs/ for detailed instructions on how to navigate the program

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


WorkforceIQ is intended to be used in the following order. For more detail on how to do the following steps, please see the relevant sections of the [User's Manual](docs/UserManual.md#welcome)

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

Please read the [AI Assistant](docs/UserManual.md#ai-assistant---httplocalhost5000ai) section of the User's Manual for tips in using the AI Assistant

---

# Current Modules

## Authentication - Leia Gabriele, Merrill Davis, and Stephen Douba

- Login
- Registration
- Session management
- Role-based access

## Employee Management - Stephen Douba

- Employee profiles
- Employee management
- Employee search

## User Management - Merrill Davis, Stephen Douba, and Leia Gabriele

- User account management
- Role assignment
- Password reset workflow
- Account activation and deactivation

## Availability Management - Leia Gabriele

- Employee availability tracking
- Scheduling support
- Time Off Requests - creation and management

## Forecasting - Merrill Davis

- Historical demand analysis
- 14-day forecasting
- Labor budget forecasting
- Draft and Approved forecast workflow

## Scheduling - Merrill Davis

- Staffing requirements management
- Schedule generation
- Assignment management
- Labor cost analysis

## AI Assistant - Stephen Douba

- Answers availability and qualification questions for a shift
- Pipeline: intent parsing, query planning, rule validation, response building
- Local Llama 3.2 through Ollama, with a keyword-parser fallback
- Read-only and manager-only; no employee records or wages are sent to the model
- Answers whether a week's schedule stays within the forecast labor budget, using saved schedule assignments and forecast data (read-only; totals only, no individual wages)
- Endpoints: `POST /api/assistant/query` and `GET /api/assistant/health`

## Documentation - Leia Gabriele and Merrill Davis

- README.md - Merrill Davis and Leia Gabriele
- [UserManual.md](docs/UserManual.md#welcome) - Leia Gabriele
- [TestGuide.md](docs/TestGuide.md) - Leia Gabriele
- [InstallationGuide.md](docs/TestGuide.md) - Merrill Davis
- [API_Documentation.md](docs/API_Documentation.md) - Merrill Davis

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
