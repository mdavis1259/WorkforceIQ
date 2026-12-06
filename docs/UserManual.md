# Welcome 
Welcome to the User Guide!

We are starting from <http://localhost:5000/login>. If this webpage does not show the login screen, please follow the steps in [InstallationGuide.md](InstallationGuide.md) first. 

# Login Screen- <http://localhost:5000/login>

## Login

To log in, please enter your **username** and **password**.  This will redirect you to the dashboard on a successful attempt. 

If you enter more than **5 failed attempts in 15 minutes**, you will be locked out for the remainder of that 15 minutes. This is implemented for your security.

If you are unsure of your username or password, please check with an Administrator.

## Registration

If do not have an account already, please click the `Create Account` button. This will open a pop-out with fields to enter for:
- Username
- Password
- First Name
- Last Name
- Job Title
- Account level (Associate, Manager, or Administrator)
- Hourly Wage (0 < value < $500/hour, at most 2 decimal points) 

>**Warning: an Administrator will review all new accounts of any level.** 
>If you are found misrepresenting any account details on the WorkforceIQ app, especially Account Level or Hourly Wage, expect **immediate** disciplinary action.

Once you have finished registration, click `Submit Registration` and you will be logged in to your new Account.

# Dashboard - <http://localhost:5000/dashboard>

Once logged in, you will be redirected to the Dashboard. There will be a number of links to each module you have access to. 

> **Note:** if you do not see one of the module listed below on your dashboard, it likely means you **do not have access** to that module. For example `Forecasts` is only viewable by Managers and Administrators.

The modules below are listed in the order in which they should be accessed for proper workflow.

- [Employee Management](#employee-management---httplocalhost5000employees)
- [Shift Management (*Managers Only*)](#shift-management---httplocalhost5000shift_management)
- [Availability Management](#availability-management---httplocalhost5000availability)
- [Forecasting (*Managers Only*)](#forecasting---httplocalhost5000forecast)
- [Schedule](#schedule---httplocalhost5000schedule)
- [User Management (*Admin Only*)](#user-management---httplocalhost5000users)

- [AI Assistant (*Managers Only*)](#ai-assistant---httplocalhost5000ai)
- [Reports (*In Progress*)](#reports)

Please read the modules in the following way:
- **If you are an Associate (or Employee)**: Direct yourself to only modules not labelled *Managers Only* or *Administrators Only*. Only read the subsections titled `Associate View`
- **If you are a Manager**: Read everything the Associate does, then read the `Manager View` sections as well. Read the remaining `Managers Only` Modules, ignoring any *Italicized text*.
- **If you are an Administrator**: Read everything the Manager does, but read the *Italicized portions*

To access a module from the Dashboard, click its blue `Open Module` button

To return to the Dashboard, click `Dashboard` on the blue bar along the top (also known as the "navigation bar")

# Employee Management - <http://localhost:5000/employees>

## Associate View - Employee Directory

If you're an Associate,  you see the directory, a table of you and your fellow employees showing

- **First Name**
- **Last Name**
- **Role Name** (or Job Title)
- **Account Level** - Associate, Manager, or Administrator. This represents what this employee can and can't see on the website 
- **Hours** - The first value is the employee's maximum hours per week, the second is their preferred hours per week. You will never be scheduled beyond your maximum hours per week
- **Qualifications** - For example, First Aid/CPR trained or Food Handler
- **Hourly Wage** - You will only be able to see your own 

You may use the search bar at the top to search for an employee's:
- Name (First or Last or both)
- Job role
- Qualification

You may search with just part of the term you're looking for, for example `CPR` returns results for `First Aid / CPR`

Your first name should be blue and clickable. Clicking it gives a summary of the details from the table.

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar

## Manager View - Employee Management

Managers have the following changes from Associates:
- You have a toggle to the right of the search bar that allows you to search for inactive employees (See [View](#view) below for information on Deactivating an employee)
- Next to the `Search` button is an [Add Employee](#add-employee-or-edit) button. See the section below.
- You are able to see the wages of yourself and any Associates, but not fellow Managers or Administrators. 
*Administrators are able to see everyone's wage data*
- There is a new leftmost column labeled **Employee ID**. This is a unique value representing each employee, and it is used by administrators (*used for User Management*)
- There is a final column on the right of the table with links labelled [View](#view) and [Edit](#add-employee-or-edit) for every employee in the table.
- When searching for an inactive employee, the column on the right will have a label of `Inactive` and an additional `Reactivate` link. Clicking this will reactivate the inactive employee.

### Add Employee or Edit
Clicking the `Add Employee` button takes you to a new page with fields to enter to create a new Employee.

Clicking Edit on an existing employee takes you to that same screen, but with the fields already filled out.

To create a new employee or edit an existing employee, enter their:
- **First name**
- **Last name**
- **Job role**
- **Hourly Rate** - Hourly rate must a value of US currency greater than $0/hr but less than or equal to $500/hr
- **Max hours per week**- Max hours must be a number between 1 and 80, inclusive for both 
- **Preferred hours per week**- Preferred hours must be a number between 0 and the value you set for max hours, inclusive for both
- **Qualifications**- Click the checkbox for any qualifications this employee has

Once you are finished, press the blue button at the bottom, it says `Add Employee` or `Save Changes` depending on which operation you're performing. 

This will save the employee's details, either creating them or making the changes you wrote. You will be redirected to the [View](#view) screen for this employee.

Clicking `Cancel` at any point will discard what you have written and returns you to the Employee Management screen.

### View 
Clicking `View` on an employee shows an overview of their details. It also presents 3 new buttons. 

`Edit` takes the user to the [Edit](#add-employee-or-edit) screen (see above)

`Deactivate` will make the employee you selected **no longer active** (they will **not** be selected for new Schedules, and they will not show up on the Employee Management screen by default). 

Once clicked, you will have to click `OK` on the alert that pops up to confirm the deactivation. This will redirect you back to the Employee Management table. Clicking `Cancel` will cancel the deactivation and return you to the View screen.

`Back to List` returns you to the Employee Management table.


> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar

# Shift Management - <http://localhost:5000/shift_management>

**This Module is only available for Managers and Administrators**

The Shift Management screen allows you to view and manage:
**Workdays**, days of the week when shifts will be scheduled

**Shifts**, lengths of time on the 24 hour clock

**Staffing Requirements**: The number of people of a single role that will be needed for a specific shift. It is a combination of:
- A Shift (ex. 9am - 12pm)
- A Workday (ex. Tuesday)
- A Role (ex. Cook)
- The number of that role that are required (ex. 2)

This translates to: **From 9-12 on Tuesdays, we need 2 Cooks**

Neither Workdays or Shifts represent actual date-times, or a period of time connected with a specific date. (ex. August 4th, 2026 from 3pm to 5pm). Instead, they represent days of the week where shifts might be scheduled (ex. Monday, Tuesday, etc.) and when in the day those shifts might happen (ex. 9am - 12pm). Their combination (ex. Monday from 9am-12pm) are representing by Staffing Requirements.

## Workdays
 To edit which workdays, or days of the week, are active (meaning they may have at least one shift scheduled on them), click the `⚙ Settings` button above the table of Workdays. By default, all the workdays start active.

This displays a box with a checkbox for each day of the week. Days with a check will be active, those without a check will be inactive. Click `Save Workdays` to save your changes.

## Shifts 
### Create a Shift
To create a new shift, click the `⚙ Settings` button above the table of Shifts.

This will open a box where you may enter shift details: **Shift Name**, **Start Time**, **End Time**

Once all details have been entered, click the `Create Shift` button

### Edit Shift
If you wish to Edit an existing shift, click the `Edit` button on the shift's rightmost column. A box will open below that shift . There are fields for **Shift Name**, **Start Time**, and **End Time**, pre-filled with the current values.

 Edit them to your desired values then click the `Save` button.

### Delete Shift

If you wish to Delete an existing shift, click the `Delete` button on the shift's rightmost column. 

This will create an alert that says "Delete this shift?" Clicking `OK` deletes the shift, removing it from the list. Clicking `Cancel` returns to the Shift Management screen without making any changes

## Staffing Requirements

### Create Staffing Requirement
To create a new Staffing Requirement, click the `⚙ Settings` button above the table of Staffing Requirements.

This will open a box where you may enter details:
- **Shift** - There is a drop-down menu with all the existing shifts (deleted Shifts will not be in this menu)
- **Role** -  A drop down menu of existing roles that any employee has.
- **Required Count** - Must be a number, min 1, max 100. If you need more than 100 of a single Role for a single Staffing Requirement, please speak to an Administrator.
- **Apply To** - Checkboxes of workdays. A checked box to the left of a day means you want this staffing requirement to be on that day.

Once all details have been entered, click the `Create Requirement` button at the bottom

### Edit Staffing Requirement
If you wish to edit an existing Staffing Requirement, click the `Edit` button on the  Staffing Requirement's rightmost column.

A box will open below the that Staffing Requirement. There is just one field for **Required Count.** You may enter an integer, or whole number, min 1, max 100.

### Delete Staffing Requirement
If you wish to delete an existing Staffing Requirement, click the `Delete` button on the  Staffing Requirement's rightmost column.

This creates an alert that says "Delete this staffing rule?" Clicking `OK` deletes the staffing requirement, removing it from the list. Clicking `Cancel` returns to the Shift Management screen without making any changes


# Availability Management - http://localhost:5000/availability

## Associate View - Submit Availability
You will see a screen with 2 boxes, each of which has a button.

#### **My Schedule**

Clicking `View My Availability` will take you to your [**Availability Calendar**](#availability-calendar). From here you can set which shifts you are available for every week and create new Time-Off Requests for specific date ranges when you'll be busy.

#### **Time Off**

Clicking `View Time Off` will take you to all your [**Time-Off Requests**](#time-off-requests--httplocalhost5000time-off-all). This will be a list of all the Time-Off Requests you've ever made. It shows the status of each, including if its been denied.

### Availability Calendar
#### **Calendar Controls**
The Availability Calendar is a typical web calendar. Along the top you will see controls:
- In the top right are two buttons labelled `month` and `week`. Clicking them switches from viewing just a week at once to viewing the whole month at once.
- In the top center is text displaying the date range you're viewing (Ex. Dec 6 - 12 if you're on weekly view). 
- In the top left, `<` and `>` will move to the previous and next week or month respectively (depending on which view you're in). Next to them is the `today` button which jumps to the current week or month (depending on which view you're in)

#### **Availability Events**

The calendar is populated by all the active shifts for each active workday, or all the possible shifts there will be in a week. Right now they're all gray, or unset. This means **you will be scheduled for these shifts**. It is your responsibility to set which days you are busy.

You may do so by clicking on a shift, ex. 8-12 on Mondays. A pop-up will appear with the Shift's Details and two buttons: `Available` or `Busy`. Click the appropriate button. Then click `Save`. If you don't wish to set your availability for this shift yet, click `Close` instead.

 >**Note:** This sets your availability for that shift **every week**. If you are available in general, but with a few exceptions when you wil be busy, set the shift as **Available** and submit a [Time-Off Request](#new-time-off-requests) for the specific dates when you will be busy

This will change the Shift to green for Available or red for Busy.

If you have an approved Time-Off Request, the background during the span of that Time-Off will be green, and the shifts themselves will be **red and unclickable**. This represents how you're busy during these shifts, and won't be scheduled. Please navigate to a different week if you need to change your weekly availability for one of these shifts.  

#### **New Time-Off Request**

If you wish to submit a New Time Off Request, click the blue `New Time-Off Requests` button in the bottom right of the page.

You will be prompted to enter the **Start Date** and the  **End Date**. Both of these days must be the current date or later. The End Date must be equal to or later than the Start Date. To request just a single day off, enter the same date for both.

This will make the day or days you selected yellow in the background, behind the events. It will also display text that says "Status: Pending". Clicking on it will open a pop-up that displays the details of the Time Off Request. This pop-up also contains a red button that says `Cancel`. Clicking this and then `Confirm` will cancel this Time-Off request, erasing it from the calendar. Press `Close` in the bottom left to close this pop-up without cancelling.

Once a Manager views a Pending Time-Off request, they can Approve or Deny it. Approving will change the background of the time-off period to be **green**, and shifts on that day to red and unclickable. You will not be scheduled for any of these shifts. Denying will change the background to **red**, meaning you **can be scheduled** for this period. 

To view the status of all your Time-Off Requests at once, please return to the Availability select screen. You may do so by clicking `Availability` from the navigation bar or the Dashboard. The [Time Off Requests](#time-off-requests--httplocalhost5000time-off-all) section below will guide you through that navigating that screen.
> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 

### Time-Off Requests- <http://localhost:5000/time-off-all>

This is a table of all your Time-Off Requests. Each request is a row, and each row has **Your Name**,  the **Start Date** of the request, the **End Date** of the request, and its **Status**:

- **Pending (Yellow)** - This means it has not been reviewed by a manager yet. You can still be scheduled during these days.
- **Approved (Green)** - This means your Manager has approved you taking the day(s) off that you requested. You will not be scheduled during these days.
- **Denied (Red)** - This means your Manager has seen the request and Denied it. You can be scheduled during this period.

In the bottom right, under the table, is the [New Time-Off Request](#new-time-off-request) button (see the earlier section on how this button works).

>**Note:** You may not request a new Time-Off Request on any days you've requested before, including those requests that have been Denied. 

Above the table is the search bar and its settings. You may search via Status to find your requests of a certain status. 
- Select a **Start Date** to find only requests on or after a certain date.
- Select **End Date** to find requests on or before a certain date.
-  Toggle **Only Future** to only show requests on or after the current date
- Click **Clear** to reset any changes you've made to the search bar settings.

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 
## Manager View - Availability Management
As a manager, your options are slightly different:
#### **My Schedule**
This is the same calendar Associates see
#### **View an Employee**

This gives you a drop down menu of yourself and any employees you have access too (*Administrators may select any employee*). Once you click `View Selected Employee`, it takes you to that Employee's calendar.

From there, you may click a Pending  Time-Off Request and it will show you a popup with `Approve` and `Deny` buttons. Click the option you want and click `Confirm` to either Approve the Time-Off Request, meaning that employee will not be scheduled during this period, or Deny, meaning the employee can be scheduled. Click `Close` if you want to leave the request Pending.

#### **All Time-Off Requests** 

This takes you to the same page as Associates, however you may also see rows of the employees you have access to. Just as with the Calendar, if you click on the row of any Pending Time-Off Request, you will recieve the same popup as on the Calendar with the same buttons (see above for details).

In addition, you may filter the results of the table by entering an Employee's name or ID number. You also have a new toggle box "Show cancelled". This shows any cancelled requests as well.
> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 
# Forecasting - <http://localhost:5000/forecast>

**This Module is only available for Managers and Administrators**

### Generating Forecasts
To create a Forecast, click the Date selector next to "Forecast Start Date". Select the first day you would like to generate a Forecast for. The Forecast will include that date and the following 13, for a total of 14 days, or two weeks, forecasted.

Then, click the `Retrieve Forecast` button. This will show you 14 cards, one for each day. On each of these cards is:
- The **Date** that is forecasted (Black)
-  The **▲ Upper Bound** of the projected sales (Green), or the highest value the model predicts for this day
- The **Average** projected sales (Blue)
- The **▼ Lower Bound** of the projected sales (Red), or the lowest value the model predicts for this day
- The projected **Labor Budget**, or the total predicted cost for employee salaries for that day.
- The **Status** bar: *Draft* (Yellow) for unapproved or *Approved* (Green) once you approve 
- The `Approve` button. Clicking it changes the Status to *Approved*.

> **Note:** Once a Forecast has been approved it cannot be edited, either by directly editing or changing Forecast settings

If you do not agree with the average projected sales for a certain day, you may click on it (the Blue text), and a new text field will popup below. You may enter any value of US currency, greater than $0, and less than $1,000,000, inclusive. If you need to enter a value higher than $1,000,000, please speak to an Administrator. After you click `Save`, the **Labor Budget**, **Upper Bound**, and **Lower Bound** will update based on the new value.

If you want to edit the settings of the Forecasts, click the `⚙ Settings` button in the top right. This will open a new box with the following fields:
- **Labor Cost Target (%)** - The percent of the forecasted sales that will be spent on labor. Directly determines the value of the **Projected Labor Budget** for each card.
- **Uncertainty Tolerance** - The level of variance in the projection. *Conservative* creates higher **Upper Bounds** and lower **Lower Bounds**, *Aggressive* does the opposite.

Once you have selected your settings, click the `Update Forecast` button. Any unapproved, or Draft, cards will update with the new values. Approving at this point will lock these values in, meaning you may change the settings without affecting that card or any other Approved cards.

### Import Historical Demand Data
To add historical sales data, click `⚙ Settings`, select a CSV file under **Historical Demand Import**, then click `Import Historical Data`.

The CSV must include these columns:
- **demand_date** - The date in `YYYY-MM-DD` format
- **sales_amount** - A number greater than or equal to 0

For example:
```csv
demand_date,sales_amount
2026-01-01,1250.00
```

After a successful import, a message confirms the number of records added. At least 56 historical demand records are required to generate forecasts.

> **Note:** If you plan on creating a Schedule for a week, be sure to Approve every day of that Week first. A default week for WorkforceIQ begins on a Monday and ends on a Sunday.

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 

# Schedule - http://localhost:5000/schedule

## Associate View - View Schedule 
 Upon clicking on Schedule, you will see:
 #### **Week Selection:**
 Select the date for the start of the week you want to view. By default, weeks start on Monday. That day and the following 6 will be loaded into the calendar. Click `Load Week` to load this week.
#### **Weekly Schedule:**

This is the calendar that will display the shifts that you are currently scheduled for. For more information on navigating a web calendar, see [Calendar Controls](#calendar-controls) in the Availability section. 

> **Tip:** To see the whole week of shifts at once, click the `months` button in the top right

You will only see shifts that you have been scheduled for on the Calendar. To select a different week of shifts, use **Week Selection** 

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 

## Manager View - Manage Schedule
The Manager View has more fields
#### **Week Selection**
This is the same as for Associates
#### **Forecast Status**
Once you have selected a week, this will display the **Status** of the forecasts for this week:
- Approved ✅ - If every day of the week you selected has an approved Forecast
- Partially Approved⚠️ - If some of the days have approved Forecasts, but others don't
- Missing❌ - If none of the days have an approved Forecast

It will also display the **Projected Sales** for the entire week, the **Required Labor Hours** for the week, and the total **Labor Budget.** See [Forecasting](#forecasting---httplocalhost5000forecast) for more details on what these fields mean.

#### **Schedule Summary**
This gives a Summary of the schedule that will be generated. The values are calculated from the selected week's assignments and forecast. It contains:
- **Status**: Can be in the following states:
   - **Not Generated** means you haven't clicked the `Generate Draft Schedule` button yet.
   - **Draft 🔴** means you've generated a Draft, but not approved it yet.
   - **Approved ✅** means you've approved the Draft, and it is now published.
- **Unfilled Slots:** The number of employees still needed to fill every shift to achieve the desired Labor Hours. The scheduler should have already assigned every available, qualified employee. A value higher than 0 here may imply the need to hire more employees.
- **Projected Labor Cost:** The total cost of each employee's salary for the week.
- **Budget:** The **Labor Budget** from the Forecast
- **Variance:** Budget - Projected Labor Cost = Variance. Positive value means you are spending less than the schedule budgeted for, negative means the opposite. The value is green when within budget and red when over budget.
#### **Generate Draft and Approve Draft**
Below the Schedule Summary are 2 buttons:

**Generate Draft Schedule:** Sets the Schedule Summary status to Draft 🔴. During this state, you are able to click on the shifts and edit them (see [Weekly Schedule](#weekly-schedule-1) below).

**Approve Schedule:** Sets the Schedule Summary status to Approved ✅. If the projected labor cost is over budget, a warning asks you to confirm that you want to approve anyway. Click `OK` to continue or `Cancel` to leave the schedule unapproved. Associates assigned to the schedule will now see the shifts they're working, and the AI Assistant will refer to it when asked budget questions.

#### **Weekly Schedule**
Click the events on the calendar to see details for this Shift such as:
- **Shift Summary:** The status of the Shift (Draft 🔴 or Approved ✅). This is the same as the Schedule's status
- **Required:** The number of employees required for this shift
- **Assigned:** The number of employees assigned to the shift, see Assignments below
- **Open Slots:** The number of unassigned slots in this shift. Required - Assigned = Open Slots

Below are the **Assignments** for the shift. The scheduler will automatically assign as many roles as it can. You may manually change any of these by clicking the dropdown menu. It will list the availble employees for that shift, and you can select the one you want. 
> **Note:** If you have already Approved the schedule, you are **no longer able** to edit Assignments.

When you save assignment changes, the application checks that each employee is available for the shift, has the required role, stays within their weekly maximum hours, and does not have an overlapping shift. If an assignment breaks one of these rules, the changes will not be saved and a message will explain the problem. Correct or remove the assignment, then save again.

The final field is **Labor Analysis**. This lists the total labor **Hours** for the shift, the total **Cost** of the labor, and the **Variance** between that cost and the budget.

At the bottom, the `Cancel` button exits the popup without commiting any of the changes you have made.

`Save Changes` will instead save any changes you made and incorporate them into the schedule once it is approved. This option will be grayed out and unclickable if the Status is Approved ✅

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 

# User Management - http://localhost:5000/users
**This Module is only available for Administrators**

The User Management Page displays all the active users and their data in a table:
- **Username:** The username of the user
- **Role:** The user's level of access: Employee (or Associate), Manager, and Administrator. To change an account role, select the new desired role from the drop down menu for that account. Then, click the `Update Role` button in the **Actions** column.
- **Employee ID:** The unique ID each employee has. This associates an employee with an account, and only one account can be associated with a single employee.
- **Active:** If this account is active. An active account is able to log in.
- **Actions:** Buttons for `Update Role` and `Deactivate`. Clicking `Update Role` updates to the role set in the **Roles** column. Clicking `Deactivate` sets the user as inactive, preventing them from logging in.

Above the table are 2 toggles:

- `⚙ Settings`: Expands the **Create User** box. Enter a unique **Username**, an **Employee ID** corresponding to an existing employee who doesn't have an account already, select the desired **Role**, then click `Create User`. This will result in a popup with the username and automatically generated password. Click the `❐` button to copy the password to your clipboard
> **Note:** To create an account, you will usually need to make a new Employee first. Go to [Employee Management](#manager-view---employee-management) to do so, and note the **Employee ID** of the new employee
- A toggle box for **Show Inactive Users**. Toggling this will add all currently inactive users to the table below. Clicking the `Reactivate` button in the rightmost column of one of these users' rows will reactivate the corresponding user. This is the **only way to reactivate** a deactivated user

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 

# AI Assistant - http://localhost:5000/ai
**This module is only available for Managers and Administrators**

The AI Assistant is designed to help you easily access information from the other modules without needing to navigate them. It is available to Managers and Administrators and is read-only: it never changes data.

To use the AI, simply type your question into the **Ask a question** field. Click the text field (it has "Who is available to cover the Friday evening shift?" grayed out, this is an example question) and enter your question. Then hit `Submit`. 

You may have to wait up to 10 seconds for an answer. Please be patient while it loads and refrain from reloading the page.

If you ask a question the model can't answer, you will recieve the following response:
> I can answer three kinds of questions: who is available for a shift, who is qualified for a shift, and whether a schedule stays within budget.

If you ask a question the model is able to answer, just with more information, you wil be prompted for that information. For example, asking "Who is available?" will lead to:
> Which shift do you mean (for example morning, afternoon or evening)?

For more general tips on using the AI, please read the section below.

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
- For budget questions, say the week: `this week`, `next week`, `last week`, or a date for the start of the week in ISO format: ex. `2026-11-30`. Weeks are assumed to start on a Monday unless otherwise specified.
- A budget answer needs an **approved forecast** and a **generated schedule** for that week. If either is missing, the assistant says which one to create first.
- If the forecast has not been approved yet, the answer says so.

If the question is missing a detail, the assistant asks for it (for example, "Which day do you mean?"). If it is not one of the supported types of questions, it lists the supported types.

### Not available from the AI

- Questions about wages or hourly rates. Wages are never sent to the AI model or shown in its answers.
- Changing schedules or employee records: The AI is read only, and created to quickly answer questions you may have about the other modules

### How it works

Llama 3.2 (through Ollama) only works out what the manager is asking. The answer itself always comes from the database and is re-checked against availability and qualification rules. If Ollama is not running or returns unusable output, a keyword parser answers the question and the page shows a notice that the AI model was not available.

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 

# Reports
**This Module is `In Progress`**

This means this module is currently inaccessible to all users, including Managers and Administrators. Please look for it on a future release! 

> To return to the [Dashboard](#dashboard---httplocalhost5000dashboard), click `Dashboard` on the navigation bar 
 
# Closing the Program
Return to the terminal or command line you used to run command that started the program:
```bash
python app.py
```
Press `Ctrl + C` to stop the program.

Then, if you haven't already, close the webpage you were on from your browser. 
