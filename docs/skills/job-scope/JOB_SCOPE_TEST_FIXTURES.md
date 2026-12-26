# היקף משרה — Test Fixtures

היקף המשרה נגזר מדפוס העבודה: שעות שבועיות ÷ 42 (החלטת המשתמש, 08.12.2026).

## Test 1: Full-Time

**Input:** pattern Sun–Thu, 8.4 net hours a day (42 weekly), whole month employed.
**Expected:** scope = 42 / 42 = 1.0

## Test 2: Part-Time

**Input:** pattern Sun–Thu, 4.2 net hours a day (21 weekly).
**Expected:** scope = 21 / 42 = 0.5

## Test 3: Over 42 Weekly Hours — Capped

**Input:** pattern Sun–Fri, 9 hours a day (54 weekly).
**Expected:** raw = 54 / 42 = 1.286, scope = 1.0

## Test 4: No Pattern Hours

**Input:** employed, but the pattern has no work days.
**Expected:** scope = 0.0

## Test 5: Partial Month (Started Mid-Month)

**Input:** full-time pattern, employment starts 16.03.2024 (16 of 31 days).
**Expected:** scope = 16 / 31

## Test 6: Pattern Change Mid-Month

**Input:** April 2024 (30 days): 1–15 full-time pattern, 16–30 half-time pattern.
**Expected:** scope = (15 × 1.0 + 15 × 0.5) / 30 = 0.75

## Test 7: Short Month, Full-Time

**Input:** full-time pattern, February 2024 (fewer work days than an average month).
**Expected:** scope = 1.0 — the number of work days in a calendar month does not change the scope.

## Test 8: Holiday on a Work Day

**Input:** full-time pattern; a holiday falls on a pattern work day (no shift that day).
**Expected:** scope = 1.0 — the holiday keeps its pattern hours.

## Test 9: Weekly Pattern Without a Whole Week

**Input:** pattern Sun–Thu, 4.2 net hours a day (21 weekly), used only 02.06.2024 (Sunday) – 06.06.2024 (Thursday).
**Expected:** weekly hours = 21, pattern scope = 0.5 (not 21 ÷ (5 ÷ 7) = 29.4 → 0.7); June: 5 × 0.5 / 30.

## Test 10: A Week of Work and a Week Off (user decision 26.12.2026)

**Input:** cyclic pattern: a week of Sun–Thu × 9 h (45 h), then a week off; employed 04.01.2024 – 23.04.2024.
**Expected:** weekly hours = 22.5, pattern scope = 22.5 / 42 = 53.57% (not 50%, the seven worked weeks of fifteen).
