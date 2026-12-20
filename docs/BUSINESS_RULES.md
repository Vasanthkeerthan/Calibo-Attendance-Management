# Attendance and leave business rules

## Confirmed calculation

The local academy BRD section 5.6, saved page 12, credits Present and Late equally. Count only eligible working days. Exclude holidays and approved full-day leave. Rejected and cancelled applications provide no exclusion. A learner joining during the month has no obligation for earlier dates.

Attendance percentage = 100 × (Present + Late) / (eligible working days - approved full working days of leave).

The BRD example has 22 working days, 16 present, two late, two absent and two approved leave days. The result is 18 / 20 = 90%. A learner attending all ten eligible days in a 20-day month earns 100%.

## Operational safeguards

- Use dated batch membership, joining and batch dates together. A transfer retains previous records against their original batch. Exclude future days from elapsed calculations.
- Use the application decision as authority for leave. Count each working day once. A holiday during leave consumes no countable day and creates no second exclusion.
- Staff must have batch authority. Learners read their own results. Trainer corrections retain the configured window. Imports enforce eligibility, assignment dates, closed days and approval locks.
- Approval, full-day synchronization, audit and notifications share a transaction. A repeated terminal decision conflicts. Replaying an identical correction leaves its log unchanged. Administrative corrections are logged. No database migration is required.

See [temporary policy decisions](ATTENDANCE_POLICY_CLARIFICATIONS.md) for open cases and [engine contract](ATTENDANCE_CALCULATION_ENGINE.md) for calculation details.
