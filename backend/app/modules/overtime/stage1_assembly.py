"""Stage 1: Shift Assembly.

Groups raw work entries into shifts.
Gap between segments <= 3 hours = one shift with break.
Gap > 3 hours = two separate shifts.
"""

from collections.abc import Hashable
from dataclasses import replace
from datetime import datetime, date, time, timedelta
from decimal import Decimal

from ...ssot import DailyRecord, Shift, ShiftSegment, TimeRange


# Maximum gap to consider same shift (in hours)
MAX_GAP_HOURS = 3
# Shifts of two dates join into one work day only inside a day's length: without it a worker with long
# shifts every day would have one endless shift
MAX_JOINED_SPAN = timedelta(hours=24)


def time_to_datetime(d: date, t: time) -> datetime:
    """Combine date and time into datetime."""
    return datetime.combine(d, t)


def datetime_diff_hours(start: datetime, end: datetime) -> Decimal:
    """Calculate hours between two datetimes."""
    diff = end - start
    total_seconds = diff.total_seconds()
    return Decimal(str(total_seconds)) / Decimal("3600")


def handle_overnight_shift(d: date, start_time: time, end_time: time) -> tuple[datetime, datetime]:
    """Handle shifts that cross midnight.

    If end_time <= start_time, the shift crosses midnight.
    """
    start_dt = time_to_datetime(d, start_time)

    if end_time <= start_time:
        # Crosses midnight - end is on next day
        next_day = d + timedelta(days=1)
        end_dt = time_to_datetime(next_day, end_time)
    else:
        end_dt = time_to_datetime(d, end_time)

    return start_dt, end_dt


def _overlap(start: datetime, end: datetime, segments: list[ShiftSegment]) -> timedelta:
    """Time of start..end that falls inside the worked segments."""
    return sum((max(min(end, seg.end) - max(start, seg.start), timedelta(0)) for seg in segments), timedelta(0))


def place_breaks(d: date, breaks: list[TimeRange], segments: list[ShiftSegment]) -> list[ShiftSegment]:
    """Put the day's breaks on the timeline, against all the worked segments of that day.

    A break is a clock time without a date. In a shift that crosses midnight, a break after
    midnight (00:00-00:30 in an 18:00-06:30 shift) is on the next calendar day. Each break goes
    where it overlaps the day's work more; a tie goes to the day itself. A slot already taken by
    another break of the same day is not used twice.
    """
    placed: list[ShiftSegment] = []
    for brk in breaks:
        start, end = handle_overnight_shift(d, brk.start_time, brk.end_time)
        best: ShiftSegment | None = None
        best_overlap = timedelta(0)
        for offset in (timedelta(0), timedelta(days=1)):
            candidate = ShiftSegment(start=start + offset, end=end + offset)
            if any(p.start == candidate.start and p.end == candidate.end for p in placed):
                continue
            overlap = _overlap(candidate.start, candidate.end, segments)
            if overlap > best_overlap:
                best, best_overlap = candidate, overlap
        if best is not None:
            placed.append(best)
    return placed


def assemble_shifts(daily_records: list[DailyRecord], same_work: dict[str, Hashable] | None = None) -> list[Shift]:
    """Assemble shifts from daily records.

    For each work day, convert shift templates into actual Shift objects.
    Handles multi-segment shifts (gap <= 3h = same shift).

    Args:
        daily_records: List of daily records with shift templates

    Returns:
        List of assembled Shift objects
    """
    shifts: list[Shift] = []
    shift_counter = 0

    for record in daily_records:
        if not record.is_work_day or not record.shift_templates:
            continue

        # Sort shift templates by start time
        templates = sorted(record.shift_templates, key=lambda t: t.start_time)

        # The day's breaks are placed once, against all its segments, before the split into shifts
        placed_breaks = place_breaks(
            record.date,
            record.break_templates,
            [ShiftSegment(*handle_overnight_shift(record.date, t.start_time, t.end_time)) for t in templates],
        )

        # Group templates into shifts based on gap rule
        current_segments: list[ShiftSegment] = []
        current_start: datetime | None = None
        current_end: datetime | None = None

        for template in templates:
            seg_start, seg_end = handle_overnight_shift(
                record.date, template.start_time, template.end_time
            )

            if current_segments:
                # Check gap from previous segment
                gap_hours = datetime_diff_hours(current_end, seg_start)

                if gap_hours > MAX_GAP_HOURS:
                    # Gap too large - finalize current shift and start new one
                    shift = _create_shift(
                        shift_counter,
                        record,
                        current_segments,
                        current_start,
                        current_end,
                        placed_breaks,
                    )
                    shifts.append(shift)
                    shift_counter += 1

                    # Start new shift
                    current_segments = []
                    current_start = seg_start

            else:
                current_start = seg_start

            current_segments.append(ShiftSegment(start=seg_start, end=seg_end))
            current_end = seg_end

        # Finalize last shift for this day
        if current_segments:
            shift = _create_shift(
                shift_counter,
                record,
                current_segments,
                current_start,
                current_end,
                placed_breaks,
            )
            shifts.append(shift)
            shift_counter += 1

    return _join_across_dates(shifts, same_work)


def _join_across_dates(shifts: list[Shift], same_work: dict[str, Hashable] | None) -> list[Shift]:
    """The gap rule between the shifts of two dates too (user decision 25.12.2026; Hours of Work and Rest
    Law §20(b), §21): a shift until 23:00 and the next one from 01:00 are one work day with a break.
    same_work: effective period id → its wage. Shifts under two wages are not joined (each is priced by its
    own), nor those of a period with None: a statistical pattern, whose hours and dates are assumed."""
    def one_day(a: Shift, b: Shift) -> bool:
        if same_work is None:
            return a.effective_period_id == b.effective_period_id
        work = same_work.get(a.effective_period_id)
        return work is not None and work == same_work.get(b.effective_period_id)

    joined: list[Shift] = []
    for shift in sorted(shifts, key=lambda s: s.start):
        prev = joined[-1] if joined else None
        if (prev is not None and prev.date != shift.date and one_day(prev, shift)
                and timedelta(0) <= shift.start - prev.end <= timedelta(hours=MAX_GAP_HOURS)
                and shift.end - prev.start <= MAX_JOINED_SPAN):
            gap = [ShiftSegment(start=prev.end, end=shift.start)] if shift.start > prev.end else []
            joined[-1] = replace(prev, end=shift.end, segments=[*prev.segments, *shift.segments],
                                 breaks=[*prev.breaks, *gap, *shift.breaks], net_hours=prev.net_hours + shift.net_hours)
        else:
            joined.append(shift)
    if len(joined) == len(shifts):
        return shifts
    return [replace(s, id=f"SHIFT_{i:04d}", shift_index=i) for i, s in enumerate(joined)]


def _create_shift(
    shift_counter: int,
    record: DailyRecord,
    segments: list[ShiftSegment],
    start: datetime,
    end: datetime,
    placed_breaks: list[ShiftSegment],
) -> Shift:
    """Create a Shift object from segments."""
    # Pattern breaks: the part inside the worked segments
    ordered = sorted(segments, key=lambda x: x.start)
    break_segments = []
    for brk in placed_breaks:
        for seg in ordered:
            b0, b1 = max(brk.start, seg.start), min(brk.end, seg.end)
            if b1 > b0:
                break_segments.append(ShiftSegment(start=b0, end=b1))

    # Net hours = worked segments minus the breaks inside them. A gap of up to 3 hours
    # between segments is a break of the same shift, not worked time (skill, stage 1).
    net_hours = sum((datetime_diff_hours(seg.start, seg.end) for seg in segments), Decimal("0"))
    net_hours -= sum((datetime_diff_hours(b.start, b.end) for b in break_segments), Decimal("0"))

    for prev, nxt in zip(ordered, ordered[1:]):
        if nxt.start > prev.end:
            break_segments.append(ShiftSegment(start=prev.end, end=nxt.start))
    break_segments.sort(key=lambda b: b.start)

    return Shift(
        id=f"SHIFT_{shift_counter:04d}",
        date=record.date,
        shift_index=shift_counter,
        effective_period_id=record.effective_period_id,
        start=start,
        end=end,
        segments=segments,
        breaks=break_segments,
        net_hours=net_hours,
    )
