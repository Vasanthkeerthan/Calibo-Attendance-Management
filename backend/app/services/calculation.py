"""Attendance outcomes for authorized, elapsed learner-days."""
import calendar
from collections import Counter, defaultdict
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import and_, or_

from app.config import get_settings
from app.models import Attendance, Batch, Holiday, Learner, LearnerBatch, LeaveApplication
from app.services.access import authorized_starts, batch_scope
from app.services.common import academy_today


def month_bounds(month, year):
    if not month or not year or not 1 <= month <= 12 or not 1000 <= year <= 9999:
        raise HTTPException(422, "Select a valid month and four-digit year")
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def report_bounds(month, year, today):
    if month is None and year is None:
        return today - timedelta(days=30), today
    return month_bounds(month, year)


def dates(start, end):
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)


def summarize(counts, *, aggregate=False):
    """Pool counts before rounding. Missing/pending keep the legacy denominator provisionally."""
    c = Counter(counts)
    attended = c["Present"] + c["Late"]
    unknown = c["Unmarked"] + c["Pending Leave"] + c["Half Day"] + c["Review"]
    countable = attended + c["Absent"] + unknown
    working = countable + c["On Leave"]
    blocked = c["Half Day"] + c["Review"]
    rate = round(100 * attended / countable, 2) if countable and not blocked else None
    status = "unavailable" if rate is None else "provisional" if unknown or aggregate else "complete"
    return dict(total_working_days=working, eligible_working_days=working, attended_days=attended,
                countable_working_days=None if blocked else countable,
                present_days=c["Present"], late_days=c["Late"], absent_days=c["Absent"],
                approved_leave_days=c["On Leave"], non_working_days=c["Holiday"],
                excluded_days=c["Holiday"] + c["On Leave"], unresolved_days=unknown,
                missing_days=c["Unmarked"], pending_days=c["Pending Leave"],
                half_days=c["Half Day"], review_days=c["Review"],
                calculation_status=status, attendance_percentage=rate)


def outcome(mark, leave):
    if leave:
        return leave
    if mark is None:
        return "Unmarked"
    # An attendance label alone is not proof of approval.
    return "Review" if mark.status == "On Leave" else mark.status


class Period:
    """One scoped read for a requested period. No database access inside day loops."""

    def __init__(self, db, user, start, end, *, learner_id=None, batch_id=None, today=None, preloaded_starts=None, collect_series=False):
        self.series = defaultdict(list)
        self.today = today or academy_today()
        self.start, self.end = start, end
        self.through = min(end, self.today)
        self.period = dict(start=start.isoformat(), end=end.isoformat(), as_of=self.today.isoformat(),
                           elapsed_through=self.through.isoformat() if self.through >= start else None)
        starts = {}
        if user.role == "learner":
            if not user.learner_profile or learner_id != user.learner_profile.id:
                raise HTTPException(403, "Access denied")
            scope = [batch_id] if batch_id is not None else None
        elif user.role == "trainer":
            if preloaded_starts is not None:
                if batch_id is not None and batch_id not in preloaded_starts:
                    raise HTTPException(403, "Access denied")
                starts = {batch_id: preloaded_starts[batch_id]} if batch_id is not None else preloaded_starts
            else:
                starts = authorized_starts(db, user, batch_id)
            scope = list(starts)
        else:
            scope = batch_scope(db, user, batch_id)

        self.non_working_weekdays = get_settings().non_working_weekdays
        self.holidays = dict(db.query(Holiday.holiday_date, Holiday.title)
                             .filter(Holiday.holiday_date.between(start, end)).all())
        self.members = {}
        self.by_pair = defaultdict(Counter)
        self.by_batch = defaultdict(Counter)
        self.by_date = defaultdict(Counter)
        self.total = Counter()
        self.days = {}
        self.history = []
        self.batches = {}
        if scope == []:
            return

        def restrict(query, model):
            if scope is not None:
                query = query.filter(model.batch_id.in_(scope))
            if learner_id is not None:
                query = query.filter(model.learner_id == learner_id)
            return query

        batch_query = db.query(Batch)
        if scope is not None:
            batch_query = batch_query.filter(Batch.id.in_(scope))
        if learner_id is not None:
            batch_query = batch_query.filter(Batch.id.in_(
                db.query(LearnerBatch.batch_id).filter_by(learner_id=learner_id)))
        self.batches = {b.id: b for b in batch_query.order_by(Batch.id)}
        if start > self.through or not self.batches:
            return

        memberships = restrict(db.query(LearnerBatch, Learner).join(
            Learner, Learner.id == LearnerBatch.learner_id), LearnerBatch).filter(
            LearnerBatch.assigned_date <= self.through,
            LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= start),
        ).order_by(Learner.id, LearnerBatch.assigned_date, LearnerBatch.id)

        details = [Attendance.id, Attendance.remarks] if learner_id is not None or start == end else []
        marks_query = restrict(db.query(Attendance.learner_id, Attendance.batch_id,
            Attendance.attendance_date, Attendance.status, *details),
            Attendance).filter(Attendance.attendance_date.between(start, self.through))
        leaves_query = restrict(db.query(LeaveApplication.learner_id, LeaveApplication.batch_id,
            LeaveApplication.from_date, LeaveApplication.to_date, LeaveApplication.status,
            LeaveApplication.leave_type), LeaveApplication).filter(
                LeaveApplication.status.in_(["Approved", "Pending"]),
                LeaveApplication.from_date <= self.through, LeaveApplication.to_date >= start)
        if user.role == "trainer":
            marks_query = marks_query.filter(or_(*(and_(Attendance.batch_id == b,
                Attendance.attendance_date >= first) for b, first in starts.items())))
            leaves_query = leaves_query.filter(or_(*(and_(LeaveApplication.batch_id == b,
                LeaveApplication.from_date >= first) for b, first in starts.items())))

        marks = {(r.learner_id, r.batch_id, r.attendance_date): r for r in marks_query}
        leave = {}
        for row in leaves_query:
            label = ("Pending Leave" if row.status == "Pending" else
                     "Half Day" if row.leave_type == "Half Day" else "On Leave")
            for d in dates(max(start, row.from_date), min(self.through, row.to_date)):
                key = row.learner_id, row.batch_id, d
                if label != "Pending Leave" or key not in leave:
                    leave[key] = label

        # Process one learner at a time so overlapping assignments cannot double-count.
        from itertools import groupby
        for lid, rows in groupby(memberships, key=lambda row: row[0].learner_id):
            owners = {}
            for link, learner in rows:
                bid = link.batch_id
                batch = self.batches.get(bid)
                if not batch:
                    continue
                first = max(start, learner.joining_date, batch.start_date, link.assigned_date,
                            starts.get(bid, date.min))
                last = min(self.through, batch.end_date, link.end_date or date.max)
                if first > last:
                    continue
                self.members[lid, bid] = learner
                uncertain = link.end_date is None and (not link.is_active or learner.status != "Active")
                for d in dates(first, last):
                    owners[d] = (bid, uncertain) if d not in owners else (None, True)
            for d, (bid, uncertain) in owners.items():
                key = lid, bid, d
                mark = marks.get(key)
                if d.weekday() in self.non_working_weekdays or d in self.holidays:
                    label = "Holiday"
                elif bid is None or (uncertain and not mark and key not in leave):
                    label = "Review"
                else:
                    label = outcome(mark, leave.get(key))
                self.total[label] += 1
                self.by_date[d][label] += 1
                if bid is not None:
                    if collect_series and label != "Holiday":
                        self.series[lid, bid].append((d, label))
                    self.by_pair[lid, bid][label] += 1
                    self.by_batch[bid][label] += 1
                if learner_id is not None or start == end:
                    self.days[lid, d] = (label, mark.remarks if mark else None)
                if learner_id is not None and (mark or label != "Holiday"):
                    self.history.append(dict(id=mark.id if mark else None, date=d.isoformat(),
                        batch_id=bid, batch_name=self.batches[bid].batch_name if bid else None,
                        status=label, remarks=mark.remarks if mark else None))
        self.history.sort(key=lambda row: row["date"], reverse=True)

    def summary(self, counts=None, *, aggregate=False):
        return dict(period=self.period, **summarize(self.total if counts is None else counts, aggregate=aggregate))

    def rows(self):
        return [dict(learner_id=lid, learner_code=l.learner_code, full_name=l.full_name,
                     batch_id=bid, batch_name=self.batches[bid].batch_name,
                     **self.summary(self.by_pair[lid, bid]))
                for (lid, bid), l in self.members.items()]

    def batches_summary(self):
        sizes = Counter(bid for _, bid in self.members)
        result = []
        for bid, batch in self.batches.items():
            summary = self.summary(self.by_batch[bid], aggregate=True)
            result.append(dict(batch_id=bid, batch_code=batch.batch_code, batch_name=batch.batch_name,
                course_name=batch.course_name, status=batch.status, learner_count=sizes[bid],
                total_learners=sizes[bid], total_present=summary["attended_days"],
                total_absent=summary["absent_days"], total_on_leave=summary["approved_leave_days"],
                average_attendance_percentage=summary["attendance_percentage"], **summary))
        return result

    def daily(self, day):
        c = self.by_date[day]
        return dict(date=day.isoformat(), present=c["Present"], late=c["Late"], absent=c["Absent"],
                    on_leave=c["On Leave"], missing=c["Unmarked"], pending=c["Pending Leave"],
                    unresolved=summarize(c)["unresolved_days"])
