"""What messages outside the application say, in the language of the user.

The web application has its own texts. These are here because no browser is involved.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from gradeorsell.core.money import Currency
from gradeorsell.modules.messaging.values import Message
from gradeorsell.modules.notifications.values import (
    AdviceChange,
    Details,
    GainMove,
    GradedMove,
    LateBackup,
    PriceMove,
    SilentSource,
    TargetReached,
)
from gradeorsell.modules.recommendations.rules import Category

MOST_LINES = 10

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
    source: str
    backup: str
    offsite: str
    never: str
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
        source="{name} has sent no prices since {date}. Values can be out of date.",
        backup="The server has made no backup since {date}.",
        offsite="The encrypted copy of the backups elsewhere has not worked since {date}.",
        never="it was set up",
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
        source="לא הגיעו מחירים מ־{name} מאז {date}. ייתכן שהשווי לא מעודכן.",
        backup="השרת לא יצר גיבוי מאז {date}.",
        offsite="ההעתק המוצפן של הגיבויים במקום אחר לא מצליח מאז {date}.",
        never="שהוגדר",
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
        case SilentSource():
            return texts.source.format(
                name=_ltr(item.provider.upper()), date=_ltr(item.last_seen.date().isoformat())
            )
        case LateBackup():
            text = texts.backup if item.copy_kind == "here" else texts.offsite
            return text.format(
                date=_ltr(item.last.date().isoformat()) if item.last else texts.never
            )


def _money(amount: Decimal, currency: Currency) -> str:
    return _ltr(f"{amount:,.2f} {currency}")


def _ltr(text: str) -> str:
    """Keeps its order inside a sentence that runs from right to left."""
    return f"\N{LEFT-TO-RIGHT ISOLATE}{text}\N{POP DIRECTIONAL ISOLATE}"
