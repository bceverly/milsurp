"""The listings a user is following, and what counts as news about one.

The catalog answers "what is on the shelves" and, since the price spectrum,
"is this a good deal". It could not answer "tell me when *that one* moves" --
the question somebody has about the rifle they have decided they want and will
not pay this week's price for. The only way to find out was to come back and
look, which is what a monitor is meant to save you.

**What counts as news is defined once, here**, rather than in the digest that
mails it and again in the page that shows it. Three things are worth an email
and the rest are not:

* it **sold**, or was de-listed -- the end of the story either way, and the one
  a watcher most needs to hear because nothing else will tell them;
* its **price moved** at all, for a watch with no target;
* its price reached a **target** the watcher set.

A watch with a target is deliberately quiet about movement away from it. The
whole point of naming a number is "do not tell me until then", and a rifle
drifting from $900 to $925 is not the thing somebody waiting for $700 asked to
hear about.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, selectinload

from ..models import Item, User, WatchedItem, as_utc, utcnow
from . import renotify


class News(str, enum.Enum):
    """Why a watched listing is in the email."""

    SOLD = "sold"
    GONE = "gone"
    BACK = "back"
    TARGET = "target"
    CHEAPER = "cheaper"
    DEARER = "dearer"


#: What each reads as. Server-side, so the digest and the watchlist page cannot
#: drift on the wording.
HEADLINES = {
    News.SOLD: "Sold",
    News.GONE: "No longer listed",
    News.BACK: "Back in stock",
    News.TARGET: "Reached your target",
    News.CHEAPER: "Price dropped",
    News.DEARER: "Price rose",
}


#: The order ``updates`` reports them in. Every ``News`` must appear: a value
#: missing here once raised KeyError and stopped the whole digest for anyone
#: watching a listing that came back in stock.
_REPORT_ORDER = {
    news: rank
    for rank, news in enumerate(
        (News.SOLD, News.GONE, News.BACK, News.TARGET, News.CHEAPER, News.DEARER)
    )
}


@dataclass(frozen=True)
class Update:
    """One watched listing with something to report."""

    watch: WatchedItem
    item: Item
    news: News

    @property
    def headline(self) -> str:
        return HEADLINES[self.news]

    @property
    def target_price(self) -> float | None:
        return self.watch.target_price

    @property
    def note(self) -> str | None:
        return self.watch.note


def for_user(session: Session, user: User) -> list[WatchedItem]:
    """Everything this user is watching, newest first."""
    return list(
        session.execute(
            select(WatchedItem)
            .options(selectinload(WatchedItem.item).selectinload(Item.site))
            .where(WatchedItem.user_id == user.id)
            .order_by(WatchedItem.created_at.desc(), WatchedItem.id.desc())
        )
        .scalars()
        .all()
    )


def watching(session: Session, user: User, item_id: int) -> WatchedItem | None:
    return session.execute(
        select(WatchedItem).where(WatchedItem.user_id == user.id, WatchedItem.item_id == item_id)
    ).scalar_one_or_none()


def news_for(watch: WatchedItem, item: Item, since: datetime) -> News | None:
    """What to say about this watched listing since ``since``. See news_about."""
    return news_about(item, since, watch.target_price)


def news_about(  # noqa: PLR0911 - one return per kind of news, which is the shape
    item: Item, since: datetime, target_price: float | None = None
) -> News | None:
    """What to say about this listing, or None for "nothing since last time".

    Also the wishlist's rule in the digest, with no target: a listing somebody
    means to buy is news when it sells, goes, returns or changes price.

    ``since`` is the digest's own watermark, so this needs no state of its own:
    a listing reports once per digest and the next one starts from where that
    finished. Storing "last notified price" here instead would be a second
    clock to keep wound, and one that disagrees with the digest's the first
    time an email fails to send.
    """
    if item.is_sold:
        return News.SOLD if _after(item.price_changed_at or item.last_seen_at, since) else None
    if not item.is_active:
        return News.GONE if _after(item.delisted_at or item.last_seen_at, since) else None
    # Back after being sold out: news to every watcher, whatever their target.
    if _after(item.restocked_at, since):
        return News.BACK

    if not _after(item.price_changed_at, since):
        return None
    if item.current_price is None:
        return None

    if target_price is not None:
        # Silent unless it has arrived. Naming a number means "do not tell me
        # until then", and a rifle drifting from $900 to $925 is not news to
        # somebody waiting for $700.
        return News.TARGET if item.current_price <= target_price else None
    if item.previous_price is None:
        return None
    if item.current_price < item.previous_price:
        return News.CHEAPER
    if item.current_price > item.previous_price:
        return News.DEARER
    return None


def _after(moment: datetime | None, since: datetime) -> bool:
    if moment is None:
        return False
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=since.tzinfo)
    return moment > since


def due_alerts(session: Session) -> dict[int, list[Update]]:
    """Every watch owed an immediate alert, by user id.

    Separate from :func:`updates` and asking a narrower question. The digest
    reports *anything* that happened since its watermark; an alert fires only
    for a target reached, and only for a watch that asked to be interrupted.

    **Its watermark is a price, not a time.** An alert runs between digests and
    so has no cutoff to work from -- without a memory of its own it would mail
    the same $650 on every scheduler tick until somebody bought the rifle. What
    it remembers is the price it last mentioned and when, and
    :mod:`app.services.renotify` decides from those whether a price is news
    again: a new low, the same low after the price went back up, or a reminder
    once the notice is older than the administrator's expiry. A rise never is.
    """
    rows = (
        session.execute(
            select(WatchedItem)
            .options(selectinload(WatchedItem.item))
            .where(
                or_(
                    and_(
                        WatchedItem.alert_immediately.is_(True),
                        WatchedItem.target_price.is_not(None),
                    ),
                    WatchedItem.alert_restock.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    now = utcnow()
    after_days = renotify.renotify_after_days(session)
    peaks = renotify.peaks_since(
        session,
        [(watch.item_id, watch.alerted_at) for watch in rows if watch.alerted_price is not None],
    )
    found: dict[int, list[Update]] = {}
    for watch in rows:
        item = watch.item
        if item is None:
            continue
        if watch.alert_restock and restock_is_due(watch, item):
            news = News.BACK
        elif watch.alert_immediately and _alert_is_due(
            watch, item, peak_since=peaks.get(watch.item_id), now=now, after_days=after_days
        ):
            news = News.TARGET
        else:
            continue
        found.setdefault(watch.user_id, []).append(Update(watch=watch, item=item, news=news))
    return found


def restock_is_due(watch: WatchedItem, item: Item) -> bool:
    """Whether this listing has come back since the watch last said so.

    "Since" is the later of the watch being made and the last back-in-stock
    alert: a listing that came back before somebody watched it is not news to
    them, and one return is one email.
    """
    if not item.is_active or item.is_sold:
        return False
    back = as_utc(item.restocked_at)
    if back is None:
        return False
    told = as_utc(watch.restock_alerted_at) or as_utc(watch.created_at)
    return told is None or back > told


def _alert_is_due(
    watch: WatchedItem,
    item: Item,
    *,
    peak_since: float | None = None,
    now: datetime | None = None,
    after_days: int = renotify.DEFAULT_RENOTIFY_AFTER_DAYS,
) -> bool:
    """Whether this watch has reached a target it has not yet reported.

    A sold or de-listed gun is not alerted about. That is a real event and the
    digest carries it, but it is not a *buying opportunity*, and interrupting
    somebody to tell them they missed one is the wrong side of useful.
    """
    if not item.is_active or item.is_sold or item.current_price is None:
        return False
    if watch.target_price is None or item.current_price > watch.target_price:
        return False
    return renotify.is_news(
        item.current_price,
        watch.alerted_price,
        watch.alerted_at,
        peak_since=peak_since,
        now=now or utcnow(),
        after_days=after_days,
    )


def mark_alerted(watch: WatchedItem, item: Item, when: datetime) -> None:
    """Record what a target alert said, so it is not said again."""
    watch.alerted_price = item.current_price
    watch.alerted_at = when


def mark_update(update: Update, when: datetime) -> None:
    """Record whichever alert this update was."""
    if update.news is News.BACK:
        update.watch.restock_alerted_at = when
    else:
        mark_alerted(update.watch, update.item, when)


def updates(session: Session, user: User, since: datetime) -> list[Update]:
    """Everything worth telling this user about their watchlist.

    Ordered by how much it matters: an ending first, then a return to stock,
    then a target reached, then ordinary movement. A watcher scanning one email
    wants the rifle that sold before the one that went up eleven dollars.
    """
    found: list[Update] = []
    for watch in for_user(session, user):
        item = watch.item
        if item is None:
            continue
        news = news_for(watch, item, since)
        if news is not None:
            found.append(Update(watch=watch, item=item, news=news))
    found.sort(key=lambda update: (_REPORT_ORDER[update.news], update.item.title or ""))
    return found
