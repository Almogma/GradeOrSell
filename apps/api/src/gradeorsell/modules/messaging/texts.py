"""What messages outside the application say, in the language of the user.

The web application has its own texts. These are here because no browser is involved.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from gradeorsell.core.money import Currency
from gradeorsell.modules.daily_summary.values import Contents, Picks
from gradeorsell.modules.messaging.values import Message
from gradeorsell.modules.notifications.values import (
    AdviceChange,
    Details,
    GainMove,
    GradedMove,
    HealthProblem,
    LateBackup,
    PriceMove,
    SilentSource,
    TargetReached,
    WatchReached,
    WorthThePrice,
)
from gradeorsell.modules.recommendations.rules import Category

MOST_LINES = 10
MOST_MOVES, MOST_PICKS = 2, 2
"""In a daily summary. The page that it opens has more."""

Locale = Literal["en", "he"]


@dataclass(frozen=True)
class _Texts:
    one_alert: str
    alerts: str
    more: str
    price_up: str
    price_down: str
    graded_up: str
    graded_down: str
    gain: str
    advice: str
    target_above: str
    target_below: str
    buy: str
    watch_above: str
    watch_below: str
    watch_sales: str
    language: Mapping[str, str]
    source: str
    backup: str
    offsite: str
    ranking: str
    never: str
    health: Mapping[str, str]
    workers: Mapping[str, str]
    checks: Mapping[str, str]
    test_title: str
    test_body: str
    password_title: str
    password_body: str
    email_title: str
    email_body: str
    new_password_title: str
    new_password_body: str
    one_step_title: str
    one_step_body: str
    categories: Mapping[Category, str]
    summary_title: str
    summary_quiet: str
    summary_old: str
    yesterday: str
    up: str
    down: str
    to_grade: str
    to_sell: str
    some_new: str
    none_new: str
    pick: str
    graded_pick: str
    doubtful: str
    old_prices: str
    updates: str
    kinds: Mapping[str, str]


_TEXTS: dict[Locale, _Texts] = {
    "en": _Texts(
        one_alert="GradeOrSell: 1 new alert",
        alerts="GradeOrSell: {count} new alerts",
        more="And {count} more.",
        price_up="{card}: raw price up {change}, from {before} to {now}.",
        price_down="{card}: raw price down {change}, from {before} to {now}.",
        graded_up="{card}: value at the top grade up {change}, from {before} to {now}.",
        graded_down="{card}: value at the top grade down {change}, from {before} to {now}.",
        gain="{card}: expected gain from grading up, from {before} to {now}, with your odds.",
        advice="{card}: the advice changed from “{before}” to “{now}”.",
        target_above="{card}: the raw price reached your target of {target}. It is now {now}.",
        target_below=("{card}: the raw price fell to your target of {target}. It is now {now}."),
        buy=(
            "{card} fell to your price to buy. TCGplayer's market price is {now}, pay {most} at "
            "most. If it gets a PSA 10: {gain}. On average over all grades, with an assumed "
            "chance of a 10: {average}. Not proven, and no offer."
        ),
        watch_above="{card} {grade} is at the price you wait for, {target}, or above: {now}.",
        watch_below="{card} {grade} is at the price you wait for, {target}, or below: {now}.",
        watch_sales=" By {count} sales, the newest on {date}. This is no offer.",
        language={"ja": "Japanese"},
        source="{name} has sent no prices since {date}. Values can be out of date.",
        backup="The server has made no backup since {date}.",
        offsite="The encrypted copy of the backups elsewhere has not worked since {date}.",
        ranking="The daily ranking of the market fails since {date}.",
        never="it was set up",
        health={
            "unusual_ranking": (
                "The ranking of {subject} changed on {date} more than any did in the past. No card "
                "of it is recommended until the next ranking agrees."
            ),
            "job": "Work of the server has not succeeded since {date}: {subject}.",
            "queue": "Much work waits on the server and is not getting done.",
            "discrepancy": "The market data contradicts itself: {subject}.",
            "update": "The update of the server on {date} failed. The System page says why.",
        },
        workers={
            "raw_sales": "collecting sales of raw cards",
            "graded_sales": "collecting sales of graded cards",
            "graded_medians": "collecting medians of graded cards",
            "grading": "looking for cards worth grading",
            "shadow": "the shadow portfolios",
            "rates": "exchange rates",
        },
        checks={
            "ranked_without_ranking": "ranked cards without a ranking",
            "ranked_with_fault": "ranked cards whose price has a fault",
            "counts_differ": "a ranking with another number of cards than it says",
            "from_the_future": "prices or sales of a day that has not come",
        },
        test_title="GradeOrSell: it works",
        test_body="Alerts about your cards will arrive here.",
        password_title="GradeOrSell: choose a new password",  # noqa: S106
        password_body=(  # noqa: S106
            "Someone asked for a new password for your account. If it was you, follow this link "
            "within an hour. If not, ignore this message: nothing changes."
        ),
        email_title="GradeOrSell: confirm your email",
        email_body="Follow this link within a day to get alerts about your cards by email.",
        new_password_title="GradeOrSell: your password was changed",  # noqa: S106
        new_password_body=(  # noqa: S106
            "The password of your account was just changed, and other devices were signed out. "
            "If it was not you, choose a new password now with “Forgot password” on the sign-in "
            "page."
        ),
        one_step_title="GradeOrSell: two-step sign-in was turned off",
        one_step_body=(
            "From now on the password alone opens your account. If it was not you, change the "
            "password now and turn two-step sign-in on again."
        ),
        categories={
            "strong_grade": "Strong candidate to grade",
            "grade": "Worth grading",
            "conditional_grade": "Grade only if it is clean",
            "inspect": "Inspect the card",
            "monitor": "Watch the price",
            "hold": "Hold",
            "sell_raw": "Sell raw",
            "insufficient_data": "Not enough data",
        },
        summary_title="Your cards: {change} since {since}",
        summary_quiet="Your cards: no price changes since {since}",
        summary_old="Your cards today",
        yesterday="yesterday",
        up="▲ {card}: {change}, now {now}",
        down="▼ {card}: {change}, now {now}",
        to_grade="Worth grading: {count}",
        to_sell="Worth selling RAW: {count}",
        some_new=" ({count} new)",
        none_new=" (none new)",
        pick="{card} ({amount})",
        graded_pick="{card} ({amount} at {grade})",
        doubtful="Not counted, the price is in doubt: {count}",
        old_prices="No new prices since {date}.",
        updates="More in the application: {found}",
        kinds={
            "price": "RAW prices",
            "graded": "graded values",
            "gain": "expected gains",
            "advice": "changed recommendations",
        },
    ),
    "he": _Texts(
        one_alert="GradeOrSell: התראה חדשה",
        alerts="GradeOrSell: {count} התראות חדשות",
        more="ועוד {count}.",
        price_up="{card}: מחיר ה־RAW עלה ב־{change}, מ־{before} ל־{now}.",
        price_down="{card}: מחיר ה־RAW ירד ב־{change}, מ־{before} ל־{now}.",
        graded_up="{card}: השווי בציון הגבוה עלה ב־{change}, מ־{before} ל־{now}.",
        graded_down="{card}: השווי בציון הגבוה ירד ב־{change}, מ־{before} ל־{now}.",
        gain="{card}: הרווח הצפוי מדירוג עלה, מ־{before} ל־{now}, לפי הסיכויים שלך.",
        advice='{card}: ההמלצה השתנתה מ"{before}" ל"{now}".',
        target_above="{card}: מחיר ה־RAW הגיע ליעד שלך, {target}. עכשיו הוא {now}.",
        target_below="{card}: מחיר ה־RAW ירד ליעד שלך, {target}. עכשיו הוא {now}.",
        buy=(
            "{card} ירד למחיר הקנייה שלך. מחיר השוק ב־TCGplayer הוא {now}, לשלם עד {most}. "
            "אם יקבל PSA 10: {gain}. בממוצע על כל הציונים, בהנחה על הסיכוי ל־10: {average}. "
            "לא הוכח, וזו לא הצעת מכירה."
        ),
        watch_above="{card} {grade} במחיר שחיכית לו, {target}, או מעליו: {now}.",
        watch_below="{card} {grade} במחיר שחיכית לו, {target}, או מתחתיו: {now}.",
        watch_sales=" לפי {count} מכירות, האחרונה ב־{date}. זו לא הצעת מכירה.",
        language={"ja": "יפני"},
        source="לא הגיעו מחירים מ־{name} מאז {date}. ייתכן שהשווי לא מעודכן.",
        backup="השרת לא יצר גיבוי מאז {date}.",
        offsite="ההעתק המוצפן של הגיבויים במקום אחר לא מצליח מאז {date}.",
        ranking="הדירוג היומי של השוק נכשל מאז {date}.",
        never="שהוגדר",
        health={
            "unusual_ranking": (
                "הדירוג של {subject} השתנה ב־{date} יותר מכל דירוג בעבר. שום קלף ממנו לא יומלץ "
                "עד שהדירוג הבא יאשר אותו."
            ),
            "job": "עבודה של השרת לא הצליחה מאז {date}: {subject}.",
            "queue": "הרבה עבודה ממתינה בשרת ולא מתבצעת.",
            "discrepancy": "נתוני השוק סותרים את עצמם: {subject}.",
            "update": "עדכון השרת ב־{date} נכשל. הסיבה מופיעה בעמוד המערכת.",
        },
        workers={
            "raw_sales": "איסוף מכירות של קלפי RAW",
            "graded_sales": "איסוף מכירות של קלפים מדורגים",
            "graded_medians": "איסוף חציונים של קלפים מדורגים",
            "grading": "חיפוש קלפים ששווה לדרג",
            "shadow": "תיקי הצל",
            "rates": "שערי מטבע",
        },
        checks={
            "ranked_without_ranking": "קלפים מדורגים בלי דירוג",
            "ranked_with_fault": "קלפים מדורגים שהמחיר שלהם פגום",
            "counts_differ": "דירוג עם מספר קלפים שונה ממה שרשום בו",
            "from_the_future": "מחירים או מכירות של יום שעוד לא הגיע",
        },
        test_title="GradeOrSell: זה עובד",
        test_body="ההתראות על הקלפים שלך יגיעו לכאן.",
        password_title="GradeOrSell: בחירת סיסמה חדשה",  # noqa: S106
        password_body=(  # noqa: S106
            "התבקשה סיסמה חדשה לחשבון שלך. אם הבקשה שלך, יש לפתוח את הקישור בתוך שעה. "
            "אם לא, אפשר להתעלם מההודעה: שום דבר לא משתנה."
        ),
        email_title="GradeOrSell: אישור כתובת האימייל",
        email_body="כדי לקבל באימייל התראות על הקלפים שלך, יש לפתוח את הקישור בתוך יממה.",
        new_password_title="GradeOrSell: הסיסמה שלך שונתה",  # noqa: S106
        new_password_body=(  # noqa: S106
            "הסיסמה של החשבון שלך שונתה עכשיו, ומכשירים אחרים נותקו. אם זה לא היה ביוזמתך, "
            'יש לבחור מיד סיסמה חדשה דרך "שכחתי סיסמה" בעמוד הכניסה.'
        ),
        one_step_title="GradeOrSell: הכניסה בשני שלבים בוטלה",
        one_step_body=(
            "מעכשיו הסיסמה לבדה פותחת את החשבון שלך. אם זה לא היה ביוזמתך, יש לשנות מיד את "
            "הסיסמה ולהפעיל שוב כניסה בשני שלבים."
        ),
        categories={
            "strong_grade": "מועמד חזק לדירוג",
            "grade": "כדאי לדרג",
            "conditional_grade": "לדרג רק אם הקלף נקי",
            "inspect": "לבדוק את הקלף",
            "monitor": "לעקוב אחרי המחיר",
            "hold": "להחזיק",
            "sell_raw": "למכור RAW",
            "insufficient_data": "אין מספיק נתונים",
        },
        summary_title="הקלפים שלך: {change} מאז {since}",
        summary_quiet="הקלפים שלך: המחירים לא השתנו מאז {since}",
        summary_old="הקלפים שלך היום",
        yesterday="אתמול",
        up="▲ {card}: {change}, עכשיו {now}",
        down="▼ {card}: {change}, עכשיו {now}",
        to_grade="כדאי לשלוח לדירוג: {count}",
        to_sell="כדאי למכור RAW: {count}",
        some_new=" ({count} חדשים)",
        none_new=" (אין חדשים)",
        pick="{card} ({amount})",
        graded_pick="{card} ({amount} בציון {grade})",
        doubtful="לא נספרו כי המחיר בספק: {count}",
        old_prices="אין מחירים חדשים מאז {date}.",
        updates="עוד באפליקציה: {found}",
        kinds={
            "price": "מחירי RAW",
            "graded": "שווי מדורג",
            "gain": "רווח צפוי",
            "advice": "המלצות שהשתנו",
        },
    ),
}


def alerts(locale: str, news: Sequence[tuple[str, Details]], total: int, url: str) -> Message:
    """Each item has the name of its card. The total can be more than what is listed."""
    texts = _of(locale)
    title = texts.one_alert if total == 1 else texts.alerts.format(count=total)
    lines = [_line(texts, card, item) for card, item in news]
    if total > len(news):
        lines.append(texts.more.format(count=total - len(news)))
    return Message(title, "\n".join(lines), url)


def summary(
    locale: str, contents: Contents, names: Mapping[UUID, str], now: datetime, url: str
) -> Message:
    """The most important first, because a phone shows only a few lines."""
    texts = _of(locale)
    moves = contents.moves
    lines = []
    if contents.prices_from:
        lines.append(texts.old_prices.format(date=_day(contents.prices_from)))
    for text, found in ((texts.up, moves.up), (texts.down, moves.down)):
        lines += [
            text.format(
                card=_ltr(names[item.card_id]),
                change=_ltr(f"{item.fraction:+.0%}"),
                now=_money(item.amount, moves.currency),
            )
            for item in found[:MOST_MOVES]
            if item.card_id in names
        ]
    lines += [
        _picks(texts, text, picks, names)
        for text, picks in ((texts.to_sell, contents.selling), (texts.to_grade, contents.grading))
        if picks.count
    ]
    if moves.doubtful_count:
        lines.append(texts.doubtful.format(count=moves.doubtful_count))
    if contents.updates:
        counts = ", ".join(f"{texts.kinds[item.kind]} {item.count}" for item in contents.updates)
        lines.append(texts.updates.format(found=counts))
    return Message(_summary_title(texts, contents, now), "\n".join(lines), url)


def _summary_title(texts: _Texts, contents: Contents, now: datetime) -> str:
    moves = contents.moves
    is_yesterday = now - contents.since < timedelta(hours=36)
    since = texts.yesterday if is_yesterday else _day(contents.since)
    # As it is shown, so that a change of nothing is none.
    if change := moves.change.quantize(Decimal("0.01")):
        return texts.summary_title.format(
            change=_ltr(f"{change:+,.2f} {moves.currency}"), since=since
        )
    if contents.prices_from or moves.up or moves.down or moves.doubtful_count:
        return texts.summary_old
    return texts.summary_quiet.format(since=since)


def _picks(texts: _Texts, text: str, picks: Picks, names: Mapping[UUID, str]) -> str:
    """Names only what is new. The rest was told before, and is on its page."""
    line = text.format(count=picks.count)
    if picks.new == 0:
        return line + texts.none_new
    if picks.new is not None:
        line += texts.some_new.format(count=picks.new)
    named = [
        (texts.graded_pick if item.grade else texts.pick).format(
            card=_ltr(names[item.card_id]),
            amount=_money(item.amount, picks.currency),
            grade=_ltr(item.grade or ""),
        )
        for item in picks.items[:MOST_PICKS]
        if item.card_id in names
    ]
    return f"{line}: {', '.join(named)}" if named else line


def test(locale: str, url: str) -> Message:
    texts = _of(locale)
    return Message(texts.test_title, texts.test_body, url)


def new_password(locale: str, url: str) -> Message:
    texts = _of(locale)
    return Message(texts.password_title, texts.password_body, url)


def confirm_email(locale: str, url: str) -> Message:
    texts = _of(locale)
    return Message(texts.email_title, texts.email_body, url)


def account_changed(
    locale: str, change: Literal["password", "two_factor_off"], url: str
) -> Message:
    texts = _of(locale)
    if change == "password":
        return Message(texts.new_password_title, texts.new_password_body, url)
    return Message(texts.one_step_title, texts.one_step_body, url)


def _of(locale: str) -> _Texts:
    return _TEXTS["he" if locale == "he" else "en"]


def _line(texts: _Texts, card: str, item: Details) -> str:
    match item:
        case PriceMove():
            up, down = (
                (texts.graded_up, texts.graded_down)
                if isinstance(item, GradedMove)
                else (texts.price_up, texts.price_down)
            )
            text = up if item.fraction > 0 else down
            return text.format(
                card=_ltr(card),
                change=_ltr(f"{abs(item.fraction):.0%}"),
                before=_money(item.before, item.currency),
                now=_money(item.amount, item.currency),
            )
        case GainMove():
            return texts.gain.format(
                card=_ltr(card),
                before=_money(item.before, item.currency),
                now=_money(item.amount, item.currency),
            )
        case AdviceChange():
            names = texts.categories
            return texts.advice.format(
                card=_ltr(card), before=names[item.before], now=names[item.now]
            )
        case TargetReached():
            text = texts.target_above if item.direction == "above" else texts.target_below
            return text.format(
                card=_ltr(card),
                target=_money(item.target, item.currency),
                now=_money(item.amount, item.currency),
            )
        case WatchReached():
            text = texts.watch_above if item.direction == "above" else texts.watch_below
            return text.format(
                card=_market_card(texts, item),
                grade=_ltr("PSA 10" if item.grade == "10" else "RAW"),
                target=_money(item.target, item.currency),
                now=_money(item.amount, item.currency),
            ) + (
                texts.watch_sales.format(
                    count=item.sales,
                    date=_ltr(item.last_sold_on.isoformat()) if item.last_sold_on else "?",
                )
                if item.sales
                else ""
            )
        case WorthThePrice():
            return texts.buy.format(
                card=_market_card(texts, item),
                now=_money(item.amount, item.currency),
                most=_money(item.most, item.currency),
                gain=_ltr(f"{item.gain:+.0%}"),
                average=_ltr(f"{item.average:+.0%}"),
            )
        case SilentSource():
            market = f" ({item.game} {item.language})" if item.game else ""
            return texts.source.format(
                name=_ltr(item.provider.upper() + market),
                date=_ltr(item.last_seen.date().isoformat()),
            )
        case HealthProblem():
            return _problem(texts, item)
        case LateBackup():
            text = {"here": texts.backup, "elsewhere": texts.offsite, "ranking": texts.ranking}[
                item.copy_kind
            ]
            return text.format(
                date=_ltr(item.last.date().isoformat()) if item.last else texts.never
            )


def _problem(texts: _Texts, item: HealthProblem) -> str:
    names = {"job": texts.workers, "discrepancy": texts.checks}.get(item.problem, {})
    return texts.health[item.problem].format(
        subject=names.get(item.subject) or _ltr(item.subject),
        date=_ltr(item.since.isoformat()) if item.since else texts.never,
    )


def _market_card(texts: _Texts, item: WorthThePrice | WatchReached) -> str:
    """It may be in no collection, so the alert itself has its name."""
    name = " ".join(filter(None, (item.name, item.number, item.version)))
    language = texts.language.get(item.language)
    return _ltr(name) + (f" ({language})" if language else "")


def _day(moment: datetime) -> str:
    return _ltr(moment.date().isoformat())


def _money(amount: Decimal, currency: Currency) -> str:
    return _ltr(f"{amount:,.2f} {currency}")


def _ltr(text: str) -> str:
    """Keeps its order inside a sentence that runs from right to left."""
    return f"\N{LEFT-TO-RIGHT ISOLATE}{text}\N{POP DIRECTIONAL ISOLATE}"
