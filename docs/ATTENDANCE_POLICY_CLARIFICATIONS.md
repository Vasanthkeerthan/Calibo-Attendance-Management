# Attendance decisions awaiting mentor approval

The project owner authorized these temporary settings for Increment 3. No official confirmation has been received. The BRD section 5.6 example establishes the resolved full-day formula. It does not settle the questions below.

|Decision|Temporary behavior|Mentor decision needed|
|---|---|---|
|Working calendar|Use the academy Holiday table and NON_WORKING_WEEKDAYS as a JSON array of weekday numbers, Monday 0 through Sunday 6. The existing development fallback is [6]. An empty array permits all weekdays. No batch calendar exists.|Supply approved holidays, recurring closures, effective dates, exceptions and any batch variation.|
|Business date|ACADEMY_TIMEZONE defaults to Asia/Kolkata (IST). The local date changes at 18:30 UTC. The server validates IANA names at startup. Security timestamps remain UTC.|Confirm business timezone, cutoff and treatment of the open day. Existing trainer assignment access uses UTC date precision. Browser pickers initially follow the device date.|
|Half-day approval|No fractional credit or full-day synchronization. Block ordinary marking, count the affected working day separately and return null for countable days and rate. Previously synchronized raw rows are retained.|Specify fractions, partial attendance and legacy repair.|
|Pending leave|Separate Pending Leave outcome, no approved exclusion or confirmed absence. Temporarily keep the day in the denominator without credit, even if an underlying mark exists. The raw mark remains available in history and can reappear after rejection or cancellation.|Decide which record takes precedence and how the denominator should change.|
|Missing mark|Unmarked means unrecorded. Retain the elapsed day in the denominator provisionally. It adds no confirmed absence. A wholly unrecorded period may therefore show provisional 0%.|Set submission cutoff, escalation and denominator policy.|
|Zero countable days|Return null and unavailable, display N/A. File percentage cells are empty with calculation state unavailable.|Confirm presentation for all-leave, future and empty periods.|
|Academy and batch rates|Pool attended and countable learner-days before rounding. All numeric aggregates are provisional. An unresolved half day or review blocks the rate for the entire affected group.|Confirm weighting and handling of incomplete cohorts.|
|Transfers|Keep the existing restricted transfer action and disjoint stored intervals. No inference from current batch. Overlap in the visible scope goes to review.|Approve effective-day ownership, backdating and historical trainer access.|
|Inactive or inconsistent history|Count closed intervals. Missing days on an inactive open assignment and unsupported On Leave marks require review.|Provide effective deactivation dates, evidence for historical exceptions and a remediation process.|

Changing timezone or weekdays requires restarting the API. Recalculating past dates with a changed schedule can change past results. Capture dated policy versions and authorize corrections before relying on historical exports for compliance. Never use provisional figures for sanctions.
