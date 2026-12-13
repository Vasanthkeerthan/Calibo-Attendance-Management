# Business Requirement Understanding — Calibo AI Academy

## 1. Objective
Centralize daily attendance tracking, online leave management, approval workflows, automated attendance percentage calculation, and multi-granularity reporting across multiple concurrent technical training batches at **Calibo AI Academy**.

## 2. Role Summary & Terminology
- Strictly use **Learner** across all screens, APIs, and database entities (never "Student").
- **Admin**: Manages batches, trainers, learners, batch assignments/transfers, holidays, policy rules, academy-wide attendance corrections, leave approvals, bulk imports, and full reports.
- **Trainer**: Accesses only Admin-assigned batches; marks daily attendance, edits within the configured correction window, reviews leave requests for assigned learners, and exports batch reports.
- **Learner**: Views personal KPIs and color-coded monthly calendar, submits leave applications (Full Day / Half Day + optional supporting document), tracks or cancels pending leaves, and receives approval/rejection notifications.

## 3. Attendance Percentage Rule
$$\text{Attendance \%} = \frac{\text{Present} + \text{Late}}{\text{Total Working Days} - \text{Approved Leave Days}} \times 100$$

- **Present** & **Late**: Counted as attended.
- **Absent**: Counted as not attended.
- **Approved Leave**: Excluded from countable working days (cannot be casually overwritten by trainers).
- **Pending Leave**: Treated as pending until decided (not auto-approved).
- **Holidays / Non-Working Days**: Excluded from countable working days.

## 4. Meeting Alignment Refinements (11 Dec 2026)
1. **Shared Leave Approval Flexibility**: Both Trainer (for assigned batches) and Admin can approve/reject leave requests; whoever acts first updates the request status (configurable via Admin policy setting).
2. **Import & Export**: Support both **Excel/CSV Export** of reports and **Excel/CSV Import** of existing attendance sheets and learner rosters.
3. **Weekly & Batch Analytics**: Include Weekly reports alongside Daily, Monthly, Individual, and Batch-wise analytics.
4. **Notification Scope**: Include leave submission, approval/rejection, and attendance alerts; exclude upcoming session notifications.
