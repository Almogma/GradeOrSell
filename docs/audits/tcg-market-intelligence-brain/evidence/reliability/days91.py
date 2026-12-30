"""Which archived day serves "N days ago", with the app's own past_days(), on the day of installation and after."""
from datetime import UTC, date, datetime, time, timedelta
from collections import Counter
from gradeorsell.modules.marketplaces.tcgcsv import TcgCsvProvider
p = TcgCsvProvider()
def used(installed, now, n, daily=True):
    # What was fetched on an earlier day stays, so all days asked for since the installation count.
    asked = set(p.past_days(installed.date())) | set(p.past_days(now.date()))
    x = installed
    while x < now: asked |= {d for d in PAST[x.date()]}; x += timedelta(days=1)
    days = {datetime.combine(d, time(20), UTC) for d in asked}
    d = installed
    while daily and d <= now: days.add(d); d += timedelta(days=1)
    return max(x for x in days if x <= now - timedelta(days=n))
class _P(dict):
    def __missing__(self, d): self[d] = p.past_days(d); return self[d]
PAST = _P()
now = datetime(2026, 12, 30, 12, tzinfo=UTC)
for n in (7, 30, 91): u = used(now, now, n); print(f"installed 2026-12-30: '{n} days ago' is {u:%F}, {(now-u).days} days")
ages = [(now + timedelta(days=k) - used(now, now + timedelta(days=k), 91)).days for k in range(0, 100)]
print("same installation, age of the '91 day' price after 0,1,2.. days:", ages[:20], "...", ages[88:95])
c = [(x - used(x, x, 91)).days for x in (datetime(2026, 1, 1, 12, tzinfo=UTC) + timedelta(days=k) for k in range(365))]
print("installed on any day of 2026: min", min(c), "median", sorted(c)[182], "max", max(c), "| over 98 days:", sum(x > 98 for x in c), "of 365 days")
c = [(x - used(x, x, 30)).days for x in (datetime(2026, 1, 1, 12, tzinfo=UTC) + timedelta(days=k) for k in range(365))]
print("'30 days ago': min", min(c), "max", max(c), "; archived days", len(p.past_days(now.date())))
def settled(x):
    k = 0
    while (x + timedelta(days=k) - used(x, x + timedelta(days=k), 91)).days > 98: k += 1
    return k
c = [settled(datetime(2026, 1, 1, 12, tzinfo=UTC) + timedelta(days=k)) for k in range(365)]
print("days until the price is at most 98 days old: median", sorted(c)[182], "max", max(c))
