# WorkforceIQ API Documentation

## Version

1.0 Capstone Release

## Overview

WorkforceIQ is an AI-assisted workforce planning and scheduling platform that integrates:

- Authentication
- User Management
- Employee Management
- Availability Management
- Forecasting
- Scheduling
- AI Assistant

The application uses Flask session authentication with role-based authorization.

---

# Authentication

## Authentication Method

WorkforceIQ uses:

- Flask-Login session authentication
- Session cookies
- CSRF protection

All endpoints require authentication except:

```text
POST /login
POST /register
```

---

# Roles

| Role | Description |
|---------|---------|
| Employee | View schedules, manage availability, submit time-off requests |
| Manager | Employee capabilities plus scheduling, forecasting, employee management, AI Assistant |
| Administrator | Manager capabilities plus user administration |

---

# CSRF Protection

All mutating requests require:

```http
X-CSRF-Token
```

or

```html
csrf_token
```

form field.

Protected methods:

```text
POST
PUT
PATCH
DELETE
```

---

# Authentication API

## POST /login

Authenticate user and establish a session.

### Request

```json
{
  "username": "mdavis",
  "password": "example-password"
}
```

### Response

```json
{
  "user": {
    "user_id": 3,
    "username": "mdavis",
    "system_role": "Manager",
    "employee_id": 12
  },
  "csrf_token": "..."
}
```

### Errors

| HTTP | Code |
|--------|--------|
| 400 | VALIDATION_ERROR |
| 401 | INVALID_CREDENTIALS |
| 403 | ACCOUNT_DISABLED |
| 429 | TOO_MANY_ATTEMPTS |

---

## POST /register

Create a user account and automatically log the user in.

### Authorization

Public

### Notes

Current implementation is being revised to associate new user accounts with existing employee records.

---

## POST /logout

Terminate session.

### Authorization

Employee and higher

---

## GET /api/auth/me

Retrieve the current authenticated user.

### Authorization

Employee and higher

---

# User Management API

## GET /api/users

Retrieve user accounts.

### Authorization

Administrator

---

## POST /api/users

Create a user account.

### Authorization

Administrator

---

## PATCH /api/users/{user_id}

Update user information.

### Supported Operations

- Role changes
- Password reset
- Account activation
- Account deactivation

### Authorization

Administrator

---

# Employee Management API

## GET /api/employees

Retrieve employee records.

### Authorization

Manager

### Query Parameters

| Parameter | Description |
|------------|-------------|
| search | Search employee records |
| include_inactive | Include inactive employees |
| page | Page number |
| page_size | Number of results |

---

## GET /api/employees/{id}

Retrieve employee information.

### Authorization

Manager

Employee (own record only)

---

## POST /api/employees

Create employee.

### Authorization

Manager

### Example Request

```json
{
  "first_name": "Ana",
  "last_name": "Ruiz",
  "role_id": 2,
  "hourly_rate": 18.50,
  "max_hours_per_week": 40,
  "preferred_hours_per_week": 32
}
```

---

## PUT /api/employees/{id}

Update employee information.

### Authorization

Manager

---

## DELETE /api/employees/{id}

Deactivate employee.

### Authorization

Manager

### Notes

WorkforceIQ never physically deletes employee records.

---

## POST /api/employees/{id}/reactivate

Reactivate previously deactivated employee.

### Authorization

Manager

---

## PUT /api/employees/{id}/qualifications

Assign qualifications.

### Authorization

Manager

---

# Availability Management API

## GET /api/employees/{id}/availability

Retrieve employee weekly availability grid.

### Authorization

Employee (own)

Manager

---

## PUT /api/employees/{id}/availability

Replace employee availability grid.

### Authorization

Employee (own)

Manager

---

## GET /api/availability

Retrieve available employees for a shift.

### Parameters

```text
date
shift_id
```

### Authorization

Manager

---

## POST /api/time-off-requests

Submit time-off request.

### Authorization

Employee

---

## GET /api/time-off-requests

Retrieve time-off requests.

### Authorization

Employee (own)

Manager

---

## PATCH /api/time-off-requests/{id}

Approve, deny, or cancel request.

### Authorization

Manager

### Status Values

```text
Approved
Denied
Cancelled
```

---

# Forecasting API

## POST /api/forecasts/submit

Upload historical demand records used by the forecasting model.

### Authorization

Manager

### Request

Multipart form upload containing a CSV file.

### Required Columns

- demand_date (YYYY-MM-DD)
- sales_amount

### Example CSV
```csv
demand_date,sales_amount
2026-10-01,4200
2026-10-02,4350
2026-10-03,5200
```

### Example Response

```json
{
  "status": "success",
  "rows_inserted": 56
}
```

### Validation

- CSV must contain demand_date and sales_amount columns
- demand_date must be a valid ISO date
- sales_amount must be numeric
- sales_amount must be greater than or equal to zero
- Invalid uploads are rolled back and no records are imported
  
---

## POST /api/forecasts/generate

Generate forecasts.

### Authorization

Manager

### Example Request

```json
[
  {
    "start_date": "2026-11-09",
    "horizon_days": 14,
    "sales_per_labor_hour_goal": 55.0,
    "labor_percent": 28.0
  }
]
```

### Example Response

```json
[
  {
    "forecast_date": "2026-11-09",
    "projected_sales": 4820.00,
    "projected_sales_low": 4210.00,
    "projected_sales_high": 5430.00,
    "required_labor_hours": 87.64,
    "labor_budget": 1349.60
  }
]
```

### Validation
- horizon days must be between 1 and 28
- sales_per_labor_hour_goal must be greater than 0
- start_date must be a valid ISO date
- At least 56 historical demand records must exist

### Notes

Required labor hours and labor budget are calculated automatically:

```text
required_labor_hours =
  projected_sales / sales_per_labor_hour_goal

labor_budget =
  projected_sales * (labor_percent / 100)
```

---

## GET /api/forecasts

Retrieve forecasts.

### Authorization

Manager

### Parameters

```text
from
to
```

### Example Request

```http
GET /api/forecasts?from=2026-11-09&to=2026-11-22
```
### Example Response

```json
[
  {
    "forecast_date": "2026-11-09",
    "projected_sales": 4820.00,
    "projected_sales_low": 4210.00,
    "projected_sales_high": 5430.00,
    "required_labor_hours": 87.64,
    "labor_budget": 1349.60,
    "status": "Approved"
  }
]
```
---

# Forecast Management Endpoints

The following endpoints support forecast review and maintenance through
the Forecast user interface.

## POST /forecast/update

Update an existing forecast.

### Authorization

Manager

### Form Parameters

```text
forecast_id
projected_sales
labor_percent
uncertainty
week_start
```

### Behavior

- Updates projected sales
- Recalculates labor budget
- Recalculates projected_sales_low
- Recalculates projected_sales_high

---

## POST /forecast/recalculate

Regenerate draft forecasts using updated forecasting settings.

### Authorization

Manager

### Form Parameters

```text
labor_percent
uncertainty
week_start
```

### Behavior

- Deletes existing draft forecasts
- Generates replacement draft forecasts
- Applies updated labor percentage
- Applies updated uncertainty tolerance

---

## POST /forecast/approve

Approve a forecast record.

### Authorization

Manager

### Form Parameters

```text
forecast_id
week_start
```

### Behavior

Changes the forecast status from:

```text
Draft
```
to:

```text
Approved
```

Approved forecasts are required before schedule generation can occur.

---

# Forecast Model Quality

ForecastService provides model quality information for diagnostics and
reporting.

### Returned Values

```json
{
  "history_points": 56,
  "minimum_required": 56,
  "model_type": "LinearRegression",
  "sufficient_history": true
}
```

### Definitions

| Field | Description |
| --------|-------------|
| history_points | Number of historical demand records available |
| minimum_required | Minimum records required for forecasting |
| model_type | Forecasting model used |
| sufficient_history | Indicates whether enough history exists to generate forecasts |

---

# Scheduling API

## POST /api/schedules/generate

Generate draft schedule.

### Authorization

Manager

### Example Request

```json
{
  "week_start": "2026-11-09"
}
```

### Scheduling Constraints

All assignments must satisfy:

- Availability
- Qualifications
- Weekly hour limits
- Shift overlap prevention

---

## GET /api/schedules

Retrieve schedule.

### Parameters

```text
week_start
```

### Authorization

Employee (approved schedules only)

Manager

---

## GET /api/schedules/events

Retrieve calendar events.

### Authorization

Authenticated users

---

## GET /api/schedules/shifts/{shift_id}

Retrieve shift details.

### Authorization

Authenticated users

---

## POST /api/schedules/shifts/{shift_id}/assignments

Save shift assignments.

### Authorization

Manager

---

## POST /api/schedules/assignments

Create shift assignment.

### Authorization

Manager

---

## PUT /api/schedules/assignments/{assignment_id}

Update shift assignment.

### Authorization

Manager

---

## DELETE /api/schedules/assignments/{assignment_id}

Delete shift assignment.

### Authorization

Manager

---

## GET /api/schedules/cost

Calculate schedule labor costs.

### Authorization

Manager

### Parameters

```text
week_start
```

---

## POST /api/schedules/approve

Approve schedule.

### Authorization

Manager

---

# AI Assistant API

## POST /api/assistant/query

Submit AI staffing question.

### Authorization

Manager

### Supported Query Types

```text
AVAILABLE_FOR_SHIFT
QUALIFIED_FOR_SHIFT
SCHEDULE_WITHIN_BUDGET
```

### Example Request

```json
{
  "question": "Who is available to cover the Friday evening shift?"
}
```

### Example Response

```json
{
  "status": "answered",
  "query_type": "AVAILABLE_FOR_SHIFT",
  "answer": "2 employees are available.",
  "employees": [],
  "validation": {
    "passed": true
  },
  "degraded": false
}
```

---

## GET /api/assistant/health

Retrieve Ollama health status.

### Authorization

Manager

---

# Common Error Format

All WorkforceIQ API errors follow a common schema.

## Example

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields are invalid.",
    "details": [
      {
        "field": "hourly_rate",
        "issue": "must be greater than 0"
      }
    ],
    "request_id": "7c1e4a90"
  }
}
```

---

# Error Codes

| HTTP | Code | Description |
|--------|--------|-------------|
| 400 | VALIDATION_ERROR | Invalid or missing input |
| 401 | INVALID_CREDENTIALS | Authentication failed |
| 401 | UNAUTHENTICATED | Login required |
| 403 | FORBIDDEN | Insufficient permissions |
| 403 | ACCOUNT_DISABLED | Account disabled |
| 403 | CSRF_FAILED | Invalid CSRF token |
| 404 | NOT_FOUND | Record not found |
| 404 | FORECAST_MISSING | Required forecast not found |
| 409 | CONFLICT | Resource conflict |
| 409 | INVALID_STATE | Invalid state transition |
| 409 | RULE_VIOLATION | Scheduling rule violation |
| 409 | APPROVED_WEEK_LOCKED | Approved schedule locked |
| 409 | UNFILLED_SLOTS | Schedule contains unfilled slots |
| 422 | INSUFFICIENT_HISTORY | Insufficient forecasting data |
| 429 | TOO_MANY_ATTEMPTS | Login lockout triggered |
| 500 | INTERNAL_ERROR | Unexpected server error |
| 500 | FORECAST_FAILED | Forecast generation failed |

---

# Security Notes

WorkforceIQ enforces:

- Session-based authentication
- CSRF protection
- Server-side validation
- Role-based authorization
- Parameterized SQL
- Read-only AI Assistant access

The AI Assistant never:

- Creates schedules
- Modifies data
- Approves records
- Receives employee wage information

---

# Future API Enhancements

Planned future improvements include:

- Schedule change requests
- Additional AI Assistant queries
- Assistant query logging
- Advanced reporting APIs
