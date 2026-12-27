"""ORM models.

Every ``DateTime`` column in this schema stores **UTC**. Nothing here is ever
localized; the API serializes timestamps as ISO-8601 with a ``Z`` suffix and the
browser converts them to the viewer's own timezone.
"""

from __future__ import annotations

import enum
from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    FetchedValue,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    """Timezone-aware current time in UTC."""
    return datetime.now(UTC)


def as_utc(value: datetime | None) -> datetime | None:
    """Attach UTC to a naive column value so it can be compared with utcnow().

    Every datetime in this schema is UTC, but SQLite has no timezone type, so
    values read back from a column are naive while :func:`utcnow` is aware.
    Comparing the two raises ``TypeError`` — and if that happens inside a
    background loop that catches exceptions per iteration, the loop simply
    stops doing its job with nothing obviously broken. That is exactly how the
    scheduler quietly stopped running scheduled scans: the first scan of a site
    worked because ``next_scan_at`` was NULL, and every one after it compared a
    naive column against an aware now and threw.

    Use this on any column value before comparing or doing arithmetic with it.
    """
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    NORMAL = "normal"


class ScanStatus(str, enum.Enum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"  # finished, but some pages or images failed
    FAILED = "failed"
    CANCELED = "canceled"
    #: Something in the scan got no answer at all, and then none of several
    #: unrelated sites could be reached either: the connection was down, not
    #: the shop.
    #: Says nothing about the vendor, so it neither starts nor clears a
    #: failure alert, and it is retried in an hour. See app.connectivity.
    OFFLINE = "offline"


class EmailStatus(str, enum.Enum):
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"  # nothing to report, so no message was sent


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


# ---------------------------------------------------------------------------
# Users and access control
# ---------------------------------------------------------------------------
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str | None] = mapped_column(String(128))
    # Argon2id PHC string: algorithm, parameters and per-password salt included.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=16), default=UserRole.NORMAL, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Bumped whenever the password changes, which invalidates issued tokens.
    token_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)
    # What a dealer charges to receive a gun lives on the reader's FFL dealers
    # (FflDealer), and the delivered price uses the cheapest of them -- see
    # ``ffl_transfer_fee`` below. It was one number on this row until
    # 2026-10-09; migration 0061 moved each into a dealer.
    #: Holds a curio and relic license (an 03 FFL), and so receives a C&R
    #: eligible gun directly, with no dealer and no transfer fee. The
    #: wishlist charges the fee only on what is not eligible when this is set.
    has_cr_license: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Email and push the moment anything on the wishlist sells, comes down,
    #: returns or changes price. Off unless asked for. See services/wishlist.
    wishlist_alerts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: What the reader means to spend on the wishlist, for "$X left". Optional.
    wishlist_budget: Mapped[float | None] = mapped_column(Float)

    email_preference: Mapped["EmailPreference | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    #: Which hot deals to mail this reader. None means all three, which is
    #: what every account has until it says otherwise -- see HotDealPreference.
    hot_deal_preference: Mapped["HotDealPreference | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    email_logs: Mapped[list["EmailLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    #: The TOTP secret, encrypted with a key derived from the pepper. See
    #: app/totp.py: a stolen database alone must not hand over both factors.
    totp_secret: Mapped[str | None] = mapped_column(Text)
    #: Whether a code is demanded at sign-in. Separate from holding a secret,
    #: because enrollment has a middle state: a secret is issued and shown, and
    #: only a code typed back from the phone turns this on. Without that gap an
    #: enrollment abandoned halfway locks the account out.
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    totp_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)

    saved_searches: Mapped[list["SavedSearch"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    recovery_codes: Mapped[list["RecoveryCode"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    watched_items: Mapped[list["WatchedItem"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    ffl_dealers: Mapped[list["FflDealer"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", order_by="FflDealer.id"
    )

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN

    @property
    def cheapest_dealer(self) -> FflDealer | None:
        """The dealer with the lowest transfer fee, the first entered on a tie."""
        return min(self.ffl_dealers, key=lambda dealer: dealer.transfer_fee, default=None)

    @property
    def ffl_transfer_fee(self) -> float | None:
        """What a transfer costs this reader: the lowest fee among their
        dealers, so a listing can show what it costs delivered rather than what
        it costs on the shelf. None when no dealer is entered, and the page
        then says so rather than pretending the transfer is free. A C&R holder
        receiving a curio directly enters themselves at 0."""
        dealer = self.cheapest_dealer
        return dealer.transfer_fee if dealer is not None else None


# ---------------------------------------------------------------------------
# Sites and scan history
# ---------------------------------------------------------------------------
class Site(Base, TimestampMixin):
    """A vendor whose listings we crawl.

    Rows are seeded from the scraper registry at startup; the admin-editable
    fields (enabled, scan_interval_minutes) are never overwritten by that seed.
    """

    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Matches the registered scraper's slug; this is what binds a row to code.
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    scan_interval_minutes: Mapped[int] = mapped_column(Integer, default=1440, nullable=False)
    # True when the scraper drives a headless browser (Selenium) rather than
    # plain HTTP, which the admin UI surfaces as a warning.
    requires_browser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Set when the registry no longer offers a scraper for this slug.
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    last_scan_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime)
    next_scan_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    #: When the most recent marketing email from this vendor reached the
    #: notification account. Set by the inbox reader; None means none has, and
    #: the Sites card shows the signup link red so somebody joins the list.
    marketing_email_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: When an administrator said the subscription is confirmed, for a list
    #: that asked for confirmation and has sent nothing since. Mailchimp only
    #: sends a "you're confirmed" message if the list owner turned that on, so
    #: a confirmed list can stay silent until its next newsletter.
    newsletter_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: An administrator's figures for firearm shipping, overriding what the
    #: scraper declares from the shop's policy page -- for when a shop changes
    #: its charge and a release is not the way to say so. Null means "use the
    #: declared figure". See app.services.delivered.
    shipping_long_gun: Mapped[float | None] = mapped_column(Float)
    shipping_handgun: Mapped[float | None] = mapped_column(Float)
    shipping_note: Mapped[str | None] = mapped_column(String(200))

    #: When this shop's scans started failing, and whether the administrators
    #: have been told. A failure is only mailed once it has lasted the grace
    #: period, so a scan that fails and recovers on its retry says nothing.
    #: See app.services.scanalerts.
    scan_failing_since: Mapped[datetime | None] = mapped_column(DateTime)
    scan_failure_reported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    items: Mapped[list["Item"]] = relationship(back_populates="site", cascade="all, delete-orphan")
    scan_runs: Mapped[list["ScanRun"]] = relationship(
        back_populates="site",
        cascade="all, delete-orphan",
        order_by="ScanRun.started_at.desc()",
    )


class FirearmKind(str, enum.Enum):
    """What a model *is*, as a collector would name it.

    Finer than the rifle/handgun split the browse filter uses, because the
    ignition system is half of what a muzzleloader is: a flintlock pistol and
    a percussion revolver are different things to somebody who collects them,
    and both are "handgun" to the filter. :meth:`is_handgun` is where the two
    views meet, so the browse page keeps its five buttons.

    A carbine is its own form and not a short rifle. A Trapdoor Carbine and a
    Trapdoor Rifle are different guns, priced differently and collected
    separately, and the same is true either side of the cartridge era -- which
    is why the list is really *ignition* by *form* and carbine has a slot in
    each row. Without percussion_carbine a Sharps or a Burnside, of which the
    Civil War produced a great many, has nowhere to go but "rifle".

    Variants within a model -- the years, the arsenals, the marks -- are
    aliases on the model rather than kinds. "Model 1873 Trapdoor Carbine" and
    "1873 Carbine" are two ways of writing one thing; a carbine and a rifle
    are two things.
    """

    RIFLE = "rifle"
    CARBINE = "carbine"
    SHOTGUN = "shotgun"
    PISTOL = "pistol"
    REVOLVER = "revolver"
    FLINTLOCK_RIFLE = "flintlock_rifle"
    FLINTLOCK_CARBINE = "flintlock_carbine"
    FLINTLOCK_PISTOL = "flintlock_pistol"
    PERCUSSION_RIFLE = "percussion_rifle"
    PERCUSSION_CARBINE = "percussion_carbine"
    PERCUSSION_PISTOL = "percussion_pistol"
    PERCUSSION_REVOLVER = "percussion_revolver"

    @property
    def is_handgun(self) -> bool:
        return self in {
            FirearmKind.PISTOL,
            FirearmKind.REVOLVER,
            FirearmKind.FLINTLOCK_PISTOL,
            FirearmKind.PERCUSSION_PISTOL,
            FirearmKind.PERCUSSION_REVOLVER,
        }

    @property
    def is_long_gun(self) -> bool:
        return not self.is_handgun


class ArmoryStatus(str, enum.Enum):
    """Whether a reference row has been looked at by a person.

    Rows arrive two ways. An admin adds one deliberately, and it is approved
    from the start. A scan meets a name nothing in the table explains and
    proposes one, and that is *pending* until somebody says otherwise.

    A pending row is inert: it never fills in a listing's caliber and never
    decides what kind of thing a listing is. It is a question, not a fact, and
    the point of keeping it is that the question is asked once and then sits
    somewhere an admin can answer it -- rather than being asked again on every
    scan and answered by nobody.
    """

    PENDING = "pending"
    APPROVED = "approved"
    #: Kept, but folded into another row. See :attr:`Caliber.merged_into_id`.
    MERGED = "merged"


#: What a model chambers. A list for the same reason the makers are: a model
#: made across decades is often chambered in more than one round. The Steyr
#: M95 was built in 8x50mmR and rebarreled wholesale to 8x56mmR between the
#: wars, and both are correct for a rifle sold today as "an M95".
firearm_model_calibers = Table(
    "firearm_model_calibers",
    Base.metadata,
    Column(
        "firearm_model_id",
        ForeignKey("firearm_models.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("caliber_id", ForeignKey("calibers.id", ondelete="CASCADE"), primary_key=True),
)


#: Which model made which. A model has several makers far more often than the
#: one-maker-per-model table this replaces could say: the M1 Carbine was built
#: by Inland, Winchester, Rock-Ola, IBM, Underwood, Quality Hardware, National
#: Postal Meter, Standard Products and Saginaw, and a listing may name any of
#: them, or none.
firearm_model_manufacturers = Table(
    "firearm_model_manufacturers",
    Base.metadata,
    Column(
        "firearm_model_id",
        ForeignKey("firearm_models.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "manufacturer_id",
        ForeignKey("manufacturers.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


def _spellings(name: str, aliases: str | None) -> list[str]:
    """The canonical name first, then each alias line, without repeats.

    Case-insensitive on the repeat check only: what is stored is what the
    admin typed, and a spelling that differs only in case is the same string
    to every matcher in the application.
    """
    found = [name.strip()]
    for line in (aliases or "").splitlines():
        alias = line.strip()
        if alias and alias.lower() not in {item.lower() for item in found}:
            found.append(alias)
    return found


class Manufacturer(Base, TimestampMixin):
    """A maker's name, and the spellings that mean it.

    The list started life as a tuple of regular expressions in
    :mod:`app.services.classify`, which meant that recognizing one more maker
    was a code change, a review and a deploy — for a fact about the world that
    the person running the site knows and the programmer does not. It lives
    here instead so it can be edited from the admin pages.

    ``aliases`` holds the other spellings, one per line. They are matched as
    literal text on word boundaries, never as patterns: they come from a form,
    and a regular expression from a form is both a way to hang the process and
    a way to get a match nobody intended.

    ``position`` decides which rule is tried first, and it matters. "Mosin-
    Nagant" has to be tried before "Nagant" or every Mosin-Nagant in the
    catalog is filed under Nagant.
    """

    __tablename__ = "manufacturers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: The canonical spelling, and what gets written onto a listing.
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    #: Other spellings, one per line. "S&W" for Smith & Wesson, "P-08" for Luger.
    aliases: Mapped[str | None] = mapped_column(Text)
    #: Marks that name this firm only on a gun it is known to have made, one
    #: per line: the WaA factory code ``byf`` for Mauser Oberndorf on a K98k,
    #: ``SA`` for Springfield Armory on a Garand, ``SG`` for Saginaw on a
    #: carbine. Never matched on their own -- "SA" in a listing for anything
    #: else means nothing -- only inside the listings of a model this firm is
    #: linked to, by the arsenal step. See app/services/arsenals.py.
    marks: Mapped[str | None] = mapped_column(Text)
    #: Where this rule sits in the order rules are tried. Lower goes first.
    position: Mapped[int] = mapped_column(Integer, default=1000, nullable=False, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    #: A note for whoever edits this next.
    notes: Mapped[str | None] = mapped_column(Text)
    #: Where this firm is, and the *last* answer offered to a listing with no
    #: country of its own. It is a proxy for the origin of the pattern rather
    #: than a statement of it -- a Yugoslav-built M24/47 is a German pattern --
    #: so the listing's own country wins, then the model's, then this. Spelled
    #: the way the classifier spells one, for the reason a model's is: both
    #: land in the same ``items.country`` column, and "USSR" against listings
    #: read as "Russia" splits one country into two filters.
    country: Mapped[str | None] = mapped_column(String(64))
    #: The firm's own site, as an address: "https://www.taurususa.com". What a
    #: listing of one of its modern-production models searches when the model
    #: has no page of its own. Migration 0062.
    website: Mapped[str | None] = mapped_column(String(500))
    #: The firm's Wikipedia article. Kept apart from ``website``: a firm long
    #: gone -- DWM, Erfurt, Remington Rand -- has an article and no site.
    #: Migration 0063.
    wikipedia_url: Mapped[str | None] = mapped_column(String(500))

    #: A maker a scan proposed, which nobody has confirmed yet, is pending and
    #: takes no part in matching. See :class:`ArmoryStatus`.
    status: Mapped[ArmoryStatus] = mapped_column(
        Enum(ArmoryStatus, native_enum=False, length=16),
        default=ArmoryStatus.APPROVED,
        nullable=False,
        index=True,
    )
    #: Set when this maker was folded into another -- "Mosin" into
    #: "Mosin-Nagant". The row stays so listings already carrying the old name
    #: can be followed to the new one.
    merged_into_id: Mapped[int | None] = mapped_column(
        ForeignKey("manufacturers.id", ondelete="SET NULL"), index=True
    )
    #: What the merge that folded this row away took from it, as JSON, so the
    #: undo can put it back exactly. A merge is lossy in ways nothing else
    #: records: it moves this row's model and caliber links onto the target and
    #: clears its own, and it copies this row's spellings into the target's
    #: aliases. Without this, un-merging could restore the row but not what the
    #: row used to know, and the target would go on answering to a name it
    #: should have given back. Null on a row that has never been merged, and on
    #: one merged before this column existed -- see ``unmerge``, which falls
    #: back to what can be worked out from the two rows themselves.
    merge_undo: Mapped[str | None] = mapped_column(Text)
    first_seen_in: Mapped[str | None] = mapped_column(Text)

    merged_into: Mapped["Manufacturer | None"] = relationship(remote_side="Manufacturer.id")
    models: Mapped[list["ManufacturerModel"]] = relationship(
        back_populates="manufacturer",
        cascade="all, delete-orphan",
        order_by="ManufacturerModel.name",
    )
    firearm_models: Mapped[list["FirearmModel"]] = relationship(
        secondary=firearm_model_manufacturers,
        back_populates="manufacturers",
        order_by="FirearmModel.name",
    )

    @property
    def model_names(self) -> list[str]:
        return [model.name for model in self.models]

    @property
    def spellings(self) -> list[str]:
        """Every string that means this maker, canonical name first."""
        return _spellings(self.name, self.aliases)


class ManufacturerModel(Base, TimestampMixin):
    """A model this maker made: "M44" for Mosin-Nagant, "ZB37" for CZ.

    Separate from :attr:`Manufacturer.aliases`, which is the same firm spelled
    differently. A model is a different kind of fact — "the thing named this was
    made by that firm" — and dealers name the model far more often than the
    maker: "RUSSIAN M44 CARBINES" and "WW2 RUSSIAN 91/30 RIFLES" are both
    Mosin-Nagants that never say Mosin, or Nagant, anywhere.

    Kept as rows rather than as more lines in the aliases box so that a model
    has somewhere to grow: its caliber, its type, the years it was made are all
    facts about a model rather than about a firm.
    """

    __tablename__ = "manufacturer_models"
    __table_args__ = (
        UniqueConstraint("manufacturer_id", "name", name="uq_model_per_manufacturer"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    manufacturer_id: Mapped[int] = mapped_column(
        ForeignKey("manufacturers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: As a dealer writes it. Matched as literal text on word boundaries, like
    #: an alias, and never as a pattern.
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)

    manufacturer: Mapped["Manufacturer"] = relationship(back_populates="models")


class Caliber(Base, TimestampMixin):
    """A cartridge, and every way the trade writes it.

    The aliases are the whole point. A dealer writes ".32 ACP" and another
    writes "7.65mm Browning" and they are the same round; ".30-06" and
    "7.62x63mm" are the same round; "7.62x54R" and "7.62 R" and "7,62x54R" are
    the same round. Until they are one row, a filter on either shows half the
    listings and a missing caliber cannot be filled in from a model at all.

    Matched as literal text on word boundaries, like a maker's aliases, and for
    the same reason: these come from a form.
    """

    __tablename__ = "calibers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: The canonical spelling, and what gets written onto a listing.
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    #: The other spellings, one per line.
    aliases: Mapped[str | None] = mapped_column(Text)
    #: Pending by default. A row nobody has looked at is not production,
    #: whether it arrived from a scan, from the shipped armory file, or from
    #: an admin who has not finished filling it in. The column default in
    #: migration 0011 is the opposite, and deliberately: that one only ever
    #: applies to rows that existed before this table did, which were already
    #: curated.
    status: Mapped[ArmoryStatus] = mapped_column(
        Enum(ArmoryStatus, native_enum=False, length=16),
        default=ArmoryStatus.PENDING,
        nullable=False,
        index=True,
    )
    #: Off takes it out of matching without deleting it, exactly as for a model
    #: or a maker. This is how a cartridge gets *rejected*: deleting is not,
    #: because every ``propose_*`` looks a name up regardless of status, so a
    #: surviving row suppresses re-proposal and a deleted one comes back the
    #: next time a title names it. See migration 0018.
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    #: Set when this row was merged into another: ".30-06 Sprg" into ".30-06".
    #: The row stays so that a listing already carrying the old spelling can be
    #: followed to the new one, and so an admin can see what became of it.
    merged_into_id: Mapped[int | None] = mapped_column(
        ForeignKey("calibers.id", ondelete="SET NULL"), index=True
    )
    #: What the merge that folded this row away took from it, as JSON, so the
    #: undo can put it back exactly. A merge is lossy in ways nothing else
    #: records: it moves this row's model and caliber links onto the target and
    #: clears its own, and it copies this row's spellings into the target's
    #: aliases. Without this, un-merging could restore the row but not what the
    #: row used to know, and the target would go on answering to a name it
    #: should have given back. Null on a row that has never been merged, and on
    #: one merged before this column existed -- see ``unmerge``, which falls
    #: back to what can be worked out from the two rows themselves.
    merge_undo: Mapped[str | None] = mapped_column(Text)
    #: Where the name was first seen, for a pending row an admin has to judge.
    first_seen_in: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)

    merged_into: Mapped["Caliber | None"] = relationship(remote_side="Caliber.id")

    # -- What it costs to shoot (migration 0067; "Ammunition" in ROADMAP.md) --
    #: The cartridge's Wikipedia article, proposed and accepted as a maker's
    #: or a model's is (app.services.wikipedia).
    wikipedia_url: Mapped[str | None] = mapped_column(String(500))
    #: The bullet's diameter in inches, from the article's infobox or typed.
    bullet_diameter_in: Mapped[float | None] = mapped_column(Float)
    #: When the article's facts were last read. Cleared when the caliber is
    #: edited, which is what makes it due again: read once, not on a clock.
    wikipedia_read_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: What a round of factory ammunition costs: the average, across the
    #: caliber's bullet weights, of each weight's cheapest in-stock box divided
    #: by the rounds in it. No shipping, hazmat or tax.
    factory_cpr: Mapped[float | None] = mapped_column(Float)
    #: "ammo-com" or "milsurp-munitions", and the page the price came from.
    factory_source: Mapped[str | None] = mapped_column(String(32))
    factory_url: Mapped[str | None] = mapped_column(String(500))
    factory_checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Whether Lee Precision sells a die set for it: None until asked.
    lee_dies: Mapped[bool | None] = mapped_column(Boolean)
    lee_url: Mapped[str | None] = mapped_column(String(500))
    lee_checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: What a reloader pays per projectile, averaged across the weights as
    #: factory_cpr is, from Graf & Sons' bullets by diameter; the link is to
    #: the cheapest of them.
    projectile_cost: Mapped[float | None] = mapped_column(Float)
    projectile_url: Mapped[str | None] = mapped_column(String(500))
    projectile_checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Reloading one round (app.services.reloading, 2026-10-14). The primer it
    #: takes -- read from its article, or set by hand, which a re-read keeps --
    #: and the load its administrator entered: a powder by Graf & Sons' name,
    #: its charge in grains, and the bullet weight the load is for.
    primer_size: Mapped[str | None] = mapped_column(String(16))
    primer_magnum: Mapped[bool | None] = mapped_column(Boolean)
    primer_source: Mapped[str | None] = mapped_column(String(16))
    powder_name: Mapped[str | None] = mapped_column(String(128))
    powder_charge_gr: Mapped[float | None] = mapped_column(Float)
    powder_bullet_gr: Mapped[float | None] = mapped_column(Float)
    #: And what each costs today, per round, read with the bullets.
    brass_cost: Mapped[float | None] = mapped_column(Float)
    brass_url: Mapped[str | None] = mapped_column(String(500))
    brass_checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    primer_cost: Mapped[float | None] = mapped_column(Float)
    primer_url: Mapped[str | None] = mapped_column(String(500))
    powder_cost: Mapped[float | None] = mapped_column(Float)
    powder_url: Mapped[str | None] = mapped_column(String(500))

    bullet_weights: Mapped[list["CaliberBulletWeight"]] = relationship(
        back_populates="caliber",
        cascade="all, delete-orphan",
        order_by="CaliberBulletWeight.grains",
    )

    @property
    def spellings(self) -> list[str]:
        """Every string that means this cartridge, canonical name first."""
        return _spellings(self.name, self.aliases)


class AccessoryOffer(Base):
    """A magazine or speedloader for sale, and the guns its store says it fits.

    Kept apart from ``items`` on purpose: an accessory store's catalog runs to
    tens of thousands of products, which as listings would swamp the browse
    page's Types and counts. Only what fits a gun somebody owns is kept, and
    it is shown on the collection's "For your guns" page. ``fits`` is the
    store's own list, one gun per line, as it wrote them; the armory's matcher
    decides which owned guns each line names. See app.services.fitting;
    migration 0086.
    """

    __tablename__ = "accessory_offers"
    __table_args__ = (
        UniqueConstraint("source", "external_key", name="uq_accessory_offers_source_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: The store it came from, as app.services.fitting names them.
    source: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    external_key: Mapped[str] = mapped_column(String(128), nullable=False)
    #: "magazine" or "speedloader": what shelf it goes on.
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    price: Mapped[float | None] = mapped_column(Float)
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(1000))
    maker: Mapped[str | None] = mapped_column(String(128))
    fits: Mapped[str | None] = mapped_column(Text)
    refreshed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ReloadingSupply(Base):
    """A powder or a kind of primer, and its cheapest price at Graf & Sons.

    ``unit_price`` is per pound for a powder and per primer for a primer; the
    name is the powder's ("Hodgdon H322") or the primer's kind ("Large rifle
    magnum"). Kept between reads so a load edited by hand is priced at once,
    and a powder out of stock stays in the dropdown, marked so. See
    app.services.reloading; migration 0076.
    """

    __tablename__ = "reloading_supplies"
    __table_args__ = (UniqueConstraint("kind", "name", name="uq_reloading_supplies_kind_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    unit_price: Mapped[float | None] = mapped_column(Float)
    url: Mapped[str | None] = mapped_column(String(500))
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime)


class CaliberBulletWeight(Base):
    """One weight of bullet a cartridge is loaded with, and what it costs.

    One caliber, many weights: 7.62x54R is loaded at 150, 174 and 181 grains,
    among others. From the cartridge's Wikipedia infobox, or typed by an
    armory editor. Each weight carries its own cheapest factory round and
    cheapest projectile, which the caliber's figures average.
    """

    __tablename__ = "caliber_bullet_weights"
    __table_args__ = (UniqueConstraint("caliber_id", "grains", name="uq_caliber_bullet_weight"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    caliber_id: Mapped[int] = mapped_column(
        ForeignKey("calibers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    grains: Mapped[float] = mapped_column(Float, nullable=False)
    #: "wikipedia" or "manual". A refresh of the article replaces its own.
    source: Mapped[str] = mapped_column(String(16), default="wikipedia", nullable=False)
    factory_cpr: Mapped[float | None] = mapped_column(Float)
    projectile_cost: Mapped[float | None] = mapped_column(Float)

    caliber: Mapped[Caliber] = relationship(back_populates="bullet_weights")


class AmmoSetting(Base):
    """How often the caliber data is refreshed, and how the last refresh went.

    One row, like the hot-deal and backup settings. Ammunition prices move
    slowly, so the choice is daily, weekly (the default) or every two weeks;
    "Refresh now" sets ``requested_at`` (and ``requested_parts``, for one part of
    it) and the scheduler starts the refresh on its next tick.
    """

    __tablename__ = "ammo_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    refresh_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Which parts were asked for ("wikipedia,reloading,prices"; migration
    #: 0070); None or empty with ``requested_at`` set is all of them.
    requested_parts: Mapped[str | None] = mapped_column(String(64))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: The parts the last refresh covered, and when the last one covering all
    #: of them ran -- which is what the schedule counts from.
    last_parts: Mapped[str | None] = mapped_column(String(64))
    last_full_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_status: Mapped[str | None] = mapped_column(String(16))
    last_error: Mapped[str | None] = mapped_column(String(500))
    #: What the last refresh did, in a sentence.
    last_summary: Mapped[str | None] = mapped_column(String(500))
    last_seconds: Mapped[float | None] = mapped_column(Float)
    #: While a run is going (2026-10-16): when it started, and what it is on
    #: now -- "Bud's Gun Shop: Sig Sauer (2 of 34 makers)" -- so Site settings
    #: can say it is running and how far it has got. Cleared when it ends; a
    #: run the service restarted under is marked interrupted on the next start.
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    progress: Mapped[str | None] = mapped_column(String(200))


class ManufacturerJob(Base):
    """One of the reads of the manufacturers' own sites, asked for on Site
    settings, and how its last run went (migration 0073).

    "variants" is app.services.makersites -- each model's versions, with MSRP
    and UPC, from the readers built for that -- and "pages" is
    app.services.makerpages, each model's own page. Neither runs on a clock:
    an MSRP changes about once a year, and both arrive as suggestions somebody
    has to decide. "barrels" (2026-10-14) asks no site: it re-reads every
    stored gun's barrel (app.services.barrels). The Site settings button sets
    ``requested_at``; the scheduler starts the run on its next minute.
    """

    __tablename__ = "manufacturer_jobs"

    name: Mapped[str] = mapped_column(String(16), primary_key=True)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_status: Mapped[str | None] = mapped_column(String(16))
    last_summary: Mapped[str | None] = mapped_column(String(500))
    last_seconds: Mapped[float | None] = mapped_column(Float)
    #: While a run is going (2026-10-16): when it started, and what it is on
    #: now -- "Bud's Gun Shop: Sig Sauer (2 of 34 makers)" -- so Site settings
    #: can say it is running and how far it has got. Cleared when it ends; a
    #: run the service restarted under is marked interrupted on the next start.
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    progress: Mapped[str | None] = mapped_column(String(200))


class FirearmModel(Base, TimestampMixin):
    """A model of gun: what it is called, who made it, and what it chambers.

    This is the canonical list the rest of the application asks. A listing that
    matches a model here takes that model's kind and, when its own caliber
    could not be read, that model's caliber -- which is the whole reason for
    the table. "RUSSIAN M44 CARBINES" says neither Mosin-Nagant nor 7.62x54R
    and is both.

    It replaces ``manufacturer_models``, which could only give a model one
    maker. That was wrong for most of the interesting ones and it forced a
    second rule on top: a model two makers claimed was dropped from matching
    entirely, because picking whichever row came first would have been an
    accident of ordering. Here both makers are simply on the model, and the
    model still identifies the gun.
    """

    __tablename__ = "firearm_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: As the trade names it: "M1 Carbine", "Model 1873 Trapdoor", "K98k".
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    #: Other spellings, one per line. "M1 Carbine" is also "US M1 Carbine",
    #: ".30 M1 Carbine" and "Carbine, Cal .30, M1".
    aliases: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[FirearmKind | None] = mapped_column(
        Enum(FirearmKind, native_enum=False, length=32), index=True
    )

    #: Where the pattern comes from: "Russia" for a Mosin-Nagant, whoever
    #: happened to build the individual rifle.
    #:
    #: A property of the *design*, not of the gun in front of you, and the
    #: distinction is the whole reason this is worth storing. A K98k assembled
    #: in Brno after the war is a German pattern made in Czechoslovakia; a
    #: listing that says so keeps what it says, because the armory only ever
    #: fills a blank here. What it answers is the case where nobody says
    #: anything at all -- "M1 GARANDS, EXC" names no country and is American,
    #: and until this existed the browse page's country filter simply had no
    #: opinion about it.
    #:
    #: Spelled the way :data:`app.services.classify.COUNTRY_PATTERNS` spells
    #: it, because the same column holds both and a filter offering both
    #: "Russia" and "USSR" would split one country in two.
    country: Mapped[str | None] = mapped_column(String(64), index=True)

    #: Pending by default, for the reason given on :class:`Caliber`.
    status: Mapped[ArmoryStatus] = mapped_column(
        Enum(ArmoryStatus, native_enum=False, length=16),
        default=ArmoryStatus.PENDING,
        nullable=False,
        index=True,
    )
    merged_into_id: Mapped[int | None] = mapped_column(
        ForeignKey("firearm_models.id", ondelete="SET NULL"), index=True
    )
    #: What the merge that folded this row away took from it, as JSON, so the
    #: undo can put it back exactly. A merge is lossy in ways nothing else
    #: records: it moves this row's model and caliber links onto the target and
    #: clears its own, and it copies this row's spellings into the target's
    #: aliases. Without this, un-merging could restore the row but not what the
    #: row used to know, and the target would go on answering to a name it
    #: should have given back. Null on a row that has never been merged, and on
    #: one merged before this column existed -- see ``unmerge``, which falls
    #: back to what can be worked out from the two rows themselves.
    merge_undo: Mapped[str | None] = mapped_column(Text)
    #: Lower is tried first, for the same reason it is on Manufacturer:
    #: "Mosin-Nagant M44" has to be tried before "M44".
    position: Mapped[int] = mapped_column(Integer, default=1000, nullable=False, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    #: Where to read about it. Optional, and expected to stay that way for a
    #: long tail of models nobody has written an article about -- but for the
    #: ones that have it, it is the fastest way for whoever is approving a
    #: pending row to check what they are approving.
    #:
    #: Stored as the whole URL rather than an article title. Wikipedia is the
    #: obvious source and not the only one: a milsurp reference site or a
    #: collector's association page is often better on a variant, and a column
    #: called wikipedia_url that holds one of those would be a lie.
    wikipedia_url: Mapped[str | None] = mapped_column(String(500))
    #: Still made: a new one can be bought and the maker describes it. Every
    #: part of the new-gun work -- the maker's page, variants, MSRP, new prices
    #: -- reads only these, which keeps it off a catalog of guns that stopped
    #: being made a century ago. Migration 0062.
    modern_production: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: The model's own page on its maker's site, when somebody has found it.
    #: Without one a listing links to a search of the maker's site instead --
    #: see Manufacturer.website.
    maker_url: Mapped[str | None] = mapped_column(String(500))
    #: The frame size of a model only ever made in one (a Glock 19 is a
    #: Compact, a Model 10 a K-frame), given to each listing of it that does
    #: not state its own. Blank for a model made in several, whose variants
    #: carry theirs. See app.services.frames; 2026-10-14.
    frame_size: Mapped[str | None] = mapped_column(String(16))
    #: Its standard capacity, in rounds: the full magazine, not the
    #: restricted-state ten, or the cylinder. Given to each listing of it that
    #: states none. Read from its listings by migration 0080, typed after.
    #: See app.services.capacity; 2026-10-16.
    capacity: Mapped[int | None] = mapped_column(Integer)
    #: The listing title a pending row was proposed from, so an admin judging
    #: it can see what it came from without going hunting.
    first_seen_in: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)

    calibers: Mapped[list["Caliber"]] = relationship(
        secondary=firearm_model_calibers,
        order_by="Caliber.name",
    )
    #: The versions a buyer chooses between. See ModelVariant.
    variants: Mapped[list["ModelVariant"]] = relationship(
        back_populates="model", cascade="all, delete-orphan", order_by="ModelVariant.label"
    )
    #: Its published serial-to-date tables. See SerialRange.
    serial_ranges: Mapped[list["SerialRange"]] = relationship(
        back_populates="model",
        cascade="all, delete-orphan",
        order_by="(SerialRange.manufacturer_id, SerialRange.prefix, SerialRange.suffix, SerialRange.serial_low)",
    )
    merged_into: Mapped["FirearmModel | None"] = relationship(remote_side="FirearmModel.id")
    manufacturers: Mapped[list["Manufacturer"]] = relationship(
        secondary=firearm_model_manufacturers,
        back_populates="firearm_models",
        order_by="Manufacturer.name",
    )

    @property
    def spellings(self) -> list[str]:
        return _spellings(self.name, self.aliases)

    @property
    def manufacturer_names(self) -> list[str]:
        return [maker.name for maker in self.manufacturers]

    @property
    def caliber_names(self) -> list[str]:
        return [cartridge.name for cartridge in self.calibers]

    @property
    def only_caliber(self) -> str | None:
        """The cartridge, when there is exactly one and so no choice to make.

        With several, the model genuinely does not say which one a particular
        rifle is -- an M95 may be 8x50mmR or 8x56mmR -- so it says nothing
        rather than picking. Same rule as :attr:`manufacturers`, and for the
        same reason: a guess dressed as a fact is worse than a blank.
        """
        return self.calibers[0].name if len(self.calibers) == 1 else None


class ScanRun(Base):
    """One execution of one site's scraper."""

    __tablename__ = "scan_runs"
    __table_args__ = (Index("ix_scan_runs_site_started", "site_id", "started_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Which process is running this, so another one can tell a live scan from
    #: a row left behind by a crash. A scan used to claim a site in a
    #: process-local dictionary, which meant the CLI and the web application
    #: could not see each other's runs: both would scan the same vendor at the
    #: same time, at twice the agreed request rate, and both got 429ed for it.
    owner_host: Mapped[str | None] = mapped_column(String(128))
    owner_pid: Mapped[int | None] = mapped_column(Integer)

    status: Mapped[ScanStatus] = mapped_column(
        Enum(ScanStatus, native_enum=False, length=16),
        default=ScanStatus.RUNNING,
        nullable=False,
        index=True,
    )
    # "scheduled" | "manual" | "cli"
    trigger: Mapped[str] = mapped_column(String(16), default="scheduled", nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False, index=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    duration_seconds: Mapped[float | None] = mapped_column(Float)

    items_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_new: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_delisted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    price_changes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    price_drops: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    images_downloaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    error_message: Mapped[str | None] = mapped_column(Text)
    # Human-readable progress log, shown when drilling into a scan.
    log: Mapped[str | None] = mapped_column(Text)

    site: Mapped["Site"] = relationship(back_populates="scan_runs")
    prices: Mapped[list["PriceHistory"]] = relationship(back_populates="scan_run")


# ---------------------------------------------------------------------------
# Inventory
# ---------------------------------------------------------------------------
class Item(Base, TimestampMixin):
    """A single firearm (or accessory) listing on a vendor site."""

    __tablename__ = "items"
    __table_args__ = (
        # The scraper's stable per-site key drives idempotent upserts, so a
        # re-scrape updates rows in place instead of duplicating them.
        UniqueConstraint("site_id", "external_key", name="uq_item_site_key"),
        Index("ix_items_site_active", "site_id", "is_active"),
        Index("ix_items_first_seen", "first_seen_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_key: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)

    title: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    description: Mapped[str | None] = mapped_column(Text)
    # Vendor's own section, e.g. "Antiques", "Hand Select", "rifle".
    category: Mapped[str | None] = mapped_column(String(64), index=True)

    caliber: Mapped[str | None] = mapped_column(String(64), index=True)
    country: Mapped[str | None] = mapped_column(String(64), index=True)
    manufacturer: Mapped[str | None] = mapped_column(String(128), index=True)
    condition: Mapped[str | None] = mapped_column(String(64))
    #: What *the vendor* says this is -- "Pistol", "Rifle", "Revolver",
    #: "Shotgun" -- where they say it per listing rather than only by section.
    #: Read by ``classify.enrich`` and outranking its heuristics, because a
    #: dealer looking at the gun beats a pattern reading its title: 1,051
    #: Simpson listings typed as neither rifle nor handgun on titles like
    #: "ERFURT 1918 MILITARY", every one of them marked Pistol.
    #:
    #: Null means the vendor said nothing, which Simpson also use for their
    #: accessories -- so a blank here is an answer, not a gap.
    stated_kind: Mapped[str | None] = mapped_column(String(32))
    #: New (True), used (False), or not known (None): app.services.newness,
    #: from the shop's own filing, what the shop sells, and on a shop that sells
    #: both, the title's words. 2026-10-20.
    is_new: Mapped[bool | None] = mapped_column(Boolean, index=True)

    # --- where each derived field's value came from -------------------------
    #
    # `vendor`, `derived` or `catalog`, written beside the value by whichever
    # step set it. NULL means nobody knows, which is every row stored before
    # this was added, and is treated exactly like `vendor` -- protected.
    #
    # Without these, `reclassify --recompute` could not tell a caliber the
    # rules guessed from one the dealer printed, and scoped to nothing but the
    # caliber it changed 3,187 of 11,038 listings, 2,251 of them to nothing at
    # all. See app/services/provenance.py for the full account.
    #
    # Not indexed: nothing filters on them, and four low-cardinality indexes on
    # the widest table in the schema would cost every scan's writes to make one
    # maintenance command marginally faster.
    #: The six searched fields concatenated, maintained by the database itself
    #: (a generated column on PostgreSQL, the same on SQLite) so nothing in the
    #: application can forget to update it. Indexed for substring search --
    #: pg_trgm on PostgreSQL, an FTS5 trigram table on SQLite. See migration
    #: 0034 for why one document rather than six indexes, and why the fields are
    #: joined by a newline.
    #:
    #: Never written by this application. `FetchedValue` is what says so: it
    #: keeps the column out of every INSERT and UPDATE, which a generated
    #: column refuses outright -- "cannot INSERT into generated column" on
    #: SQLite, and 239 failing tests the first time this was mapped as an
    #: ordinary column.
    search_document: Mapped[str | None] = mapped_column(
        Text, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    caliber_source: Mapped[str | None] = mapped_column(String(16))
    country_source: Mapped[str | None] = mapped_column(String(16))
    condition_source: Mapped[str | None] = mapped_column(String(16))
    manufacturer_source: Mapped[str | None] = mapped_column(String(16))
    #: The finer kind, resolved once and stored: "revolver", "carbine",
    #: "percussion_pistol". One of :class:`FirearmKind`'s values.
    #:
    #: The browse filter's five buckets partition the catalog and answer "what
    #: am I looking at"; this answers "show me the revolvers", which they
    #: cannot -- a flintlock pistol and a percussion revolver are both
    #: "handgun" there. Resolved from the linked model's kind first, because it
    #: is curated and the finer of the two, then from :attr:`stated_kind`.
    #:
    #: Null means neither source had an answer, which is a state rather than a
    #: gap: 24% of the firearms in this catalog are in it.
    kind: Mapped[str | None] = mapped_column(String(32), index=True)
    #: Which armory model this listing matched, when one did.
    #:
    #: A foreign key rather than the name in text, unlike the maker and the
    #: caliber beside it. Those are free strings a vendor may have supplied;
    #: this is only ever set from a row somebody vouched for, so it can point
    #: at that row and carry everything on it -- the kind, the makers, the
    #: reference link -- rather than duplicating any of it.
    #:
    #: SET NULL rather than CASCADE: deleting a model from the armory is a
    #: statement about the armory, not a reason to delete a $4,000 rifle.
    firearm_model_id: Mapped[int | None] = mapped_column(
        ForeignKey("firearm_models.id", ondelete="SET NULL"), index=True
    )
    #: When the watchlist poller last re-read this listing's own page.
    #:
    #: Not ``last_seen_at``, which is when a *scan* last met it. This is the
    #: poller's own rotation marker: oldest first, so a watchlist longer than
    #: one pass is read round-robin rather than the same head of it forever.
    #: Set even when the shop published no price this could read, or an
    #: unreadable page would be asked for first on every pass.
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_rifle: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_pistol: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Separate flags rather than one "kind", because a listing can be several
    #: of these at once: a parts kit is a firearm minus its serialized part, so
    #: "ENFIELD NO1 MK2 PARTS KITS" is a handgun and a parts kit both.
    is_bayonet: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_parts_kit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: A department trade-in. Sits *alongside* is_rifle/is_pistol rather than
    #: replacing them -- a PD Trade Glock is still a handgun, and everything
    #: except the browse filter should keep getting that answer. Read off the
    #: vendor's section; see classify._is_police_surplus.
    is_police_surplus: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    #: A compact or subcompact pistol, or a small revolver, in a carry
    #: cartridge. Beside is_pistol like is_police_surplus, and outranks it in
    #: the browse filter and the hot-deals buckets. See app/services/carry.py.
    is_concealed_carry: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    #: A percussion or flintlock gun, original or reproduction. Beside the
    #: other two, and outranks both in the browse filter and the hot-deals
    #: buckets. See app/services/blackpowder.py.
    is_black_powder: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    #: A suppressor or silencer, not a part for one. Never also a gun, so it
    #: needs no ranking against the others. See app/services/suppressors.py.
    is_suppressor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    #: The barrel length (app.services.barrels) and the finish the title
    #: states -- '3" MATTE', "4in Stainless" (app.services.variants) -- and
    #: the variant of the listing's model they narrow it to, when they narrow
    #: it to exactly one.
    #: ``variant_id`` is kept by the application rather than a foreign key:
    #: adding one to ``items`` means a SQLite rebuild its generated column does
    #: not survive (migration 0064). Deleting a variant clears it.
    barrel_inches: Mapped[float | None] = mapped_column(Float, index=True)
    finish: Mapped[str | None] = mapped_column(String(32))
    variant_id: Mapped[int | None] = mapped_column(Integer, index=True)
    #: Whether the muzzle is threaded: True, False where the listing says it
    #: is not, None where it says nothing. With ``barrel_inches``, read for
    #: every firearm since 2026-10-13 from the title and description, and the
    #: words each came from kept in ``barrel_quotes`` ("length", "threaded").
    #: See app.services.barrels.
    barrel_threaded: Mapped[bool | None] = mapped_column(Boolean, index=True)
    barrel_quotes: Mapped[dict[str, str] | None] = mapped_column(JSON)
    #: A handgun's frame size (app.services.frames): what the listing says,
    #: with the words in ``frame_quote``, or else its model's, with no quote.
    frame_size: Mapped[str | None] = mapped_column(String(16), index=True)
    frame_quote: Mapped[str | None] = mapped_column(String(200))
    #: How many rounds it holds (app.services.capacity, 2026-10-16): what the
    #: listing says, with the words in ``capacity_quote``, or else its model's
    #: standard capacity, with no quote.
    capacity: Mapped[int | None] = mapped_column(Integer, index=True)
    capacity_quote: Mapped[str | None] = mapped_column(String(200))
    #: When it was made (app.services.serials, 2026-10-15). The serial the
    #: listing labels as one, and the number in it -- a range, for a partly
    #: hidden "10550xx". Then the years it was made: as the listing states
    #: them ("stated", the words in ``made_quote``), found in a published
    #: serial table ("table", the range and its source in ``made_quote``;
    #: 2026-10-19), or placed by its serial among the listings that state
    #: theirs ("serial", the two it fell between in ``made_quote``).
    serial: Mapped[str | None] = mapped_column(String(32))
    serial_low: Mapped[int | None] = mapped_column(Integer)
    serial_high: Mapped[int | None] = mapped_column(Integer)
    made_from: Mapped[int | None] = mapped_column(Integer, index=True)
    made_to: Mapped[int | None] = mapped_column(Integer)
    made_source: Mapped[str | None] = mapped_column(String(16))
    made_quote: Mapped[str | None] = mapped_column(String(200))

    is_sold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    #: When a scan (or the watchlist poller) first saw this listing marked
    #: sold. Cleared if the shop restocks it. The time-to-sell figures on the
    #: Market page are built from this and ``first_seen_at``; nothing before
    #: migration 0039 recorded it, so it only exists for sales seen since.
    sold_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    #: When a scan last saw it come back after being sold out. What a watch's
    #: "tell me when it is back" asks about: at CMP a grade reappearing is the
    #: whole event. Set only by a scan, which is the authority on stock.
    restocked_at: Mapped[datetime | None] = mapped_column(DateTime)
    # False once the listing stops appearing in a scan (de-listed).
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    #: When a scraper last supplied this listing's *complete* record — the
    #: detail page, with its description and full gallery.
    #:
    #: This is what tells a scraper whether it still owes a detail fetch, and it
    #: has to be an explicit fact rather than an inference. Guessing it from
    #: "does the row have any photos yet" got Royal Tiger badly wrong: an
    #: interrupted scan left 210 listings holding photo *rows* with no files, a
    #: later scan read that as "already complete", skipped every detail page,
    #: and the catalog-grid thumbnail then replaced galleries of six and seven
    #: photos with one.
    detail_fetched_at: Mapped[datetime | None] = mapped_column(DateTime)
    delisted_at: Mapped[datetime | None] = mapped_column(DateTime)
    # When the vendor says the listing was posted, when the site tells us.
    posted_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Denormalized from price_history so list queries stay a single scan.
    current_price: Mapped[float | None] = mapped_column(Float, index=True)
    previous_price: Mapped[float | None] = mapped_column(Float)
    lowest_price: Mapped[float | None] = mapped_column(Float)
    highest_price: Mapped[float | None] = mapped_column(Float)
    price_changed_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)

    # -- curio and relic eligibility, stored as evidence rather than a verdict
    #
    # The ATF's first limb is a *rolling* fifty years, so "eligible" is a fact
    # about today and not about the gun: something made in 1977 is not eligible
    # now and is in 2027. A column holding the answer would be wrong within the
    # year with nothing having changed, so these two hold the evidence and the
    # answer is computed from them -- see app.services.curio.
    #
    #: The vendor's own assertion. True where they called it a C&R, False where
    #: they said it is not, None where they were silent. It outranks the year:
    #: they are looking at the gun and at its proof marks.
    cr_stated: Mapped[bool | None] = mapped_column(Boolean)
    #: A manufacture year believed good enough to judge on. Indexed because the
    #: browse filter compares it against a cut-off on every query.
    #:
    #: Deliberately *not* every four-digit number in the text. A year in a
    #: milsurp title is usually a pattern -- "M1911A1" is 1911 whether the gun
    #: was made in 1943 or last year -- so curio.read() takes one only when it
    #: is not in a designation context and does not appear in the name of the
    #: armory model the listing matched.
    manufacture_year: Mapped[int | None] = mapped_column(Integer, index=True)
    #: Which of the three sources answered, so a page can show its working
    #: instead of asserting a conclusion about a regulated purchase.
    cr_evidence: Mapped[str | None] = mapped_column(String(16))
    #: The shop's own word on antique status (made in 1898 or earlier): True
    #: where it calls the gun an antique, False where it says it is not, None
    #: where it is silent. The verdict is derived from this and the year
    #: evidence above -- see app.services.antique. 2026-12-03.
    antique_stated: Mapped[bool | None] = mapped_column(Boolean)

    # -- what a collector checks first, read out of the vendor's own words
    #
    # Each is True, False or None: the vendor said so, said the opposite, or
    # said nothing. See app.services.traits, which also explains why a quote of
    # the words each was read from is kept beside them.
    #
    #: An importer's mark on the gun. False is "no import marks", which is the
    #: one collectors pay for.
    import_marked: Mapped[bool | None] = mapped_column(Boolean)
    #: True for "all matching", False for any stated mismatch -- a non-matching
    #: bolt, "matching except the magazine", a force-matched floorplate.
    numbers_match: Mapped[bool | None] = mapped_column(Boolean)
    #: True for a refinished or arsenal-refurbished metal finish, False where
    #: the vendor called it original. The stock's finish is not this question.
    refinished: Mapped[bool | None] = mapped_column(Boolean)
    #: How much of the original finish remains, where the vendor put a number
    #: on it: "retains about 93-94% of its original finish" is 93.
    finish_percent: Mapped[int | None] = mapped_column(Integer)
    #: The vendor's words for each reading, keyed "import", "numbers", "finish".
    trait_quotes: Mapped[dict[str, str] | None] = mapped_column(JSON)
    #: The whole gun's condition where the vendor stated it -- "overall
    #: condition is very good" -- on one scale: like_new, excellent, very_good,
    #: good, fair, poor. Not read from ``condition``, which is the *bore*.
    condition_grade: Mapped[str | None] = mapped_column(String(16), index=True)

    site: Mapped["Site"] = relationship(back_populates="items")
    firearm_model: Mapped["FirearmModel | None"] = relationship()
    photos: Mapped[list["ItemPhoto"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", order_by="ItemPhoto.position"
    )
    prices: Mapped[list["PriceHistory"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        order_by="PriceHistory.observed_at.desc()",
    )

    @property
    def price_drop_amount(self) -> float | None:
        if self.previous_price is None or self.current_price is None:
            return None
        delta = self.previous_price - self.current_price
        return delta if delta > 0 else None


class ItemPhoto(Base):
    """A photo stored on disk in the secure image directory.

    Each photo is kept at two resolutions, both generated locally while the scan
    runs: the original download (``filename``) and a down-sized thumbnail
    (``thumb_filename``). List views ask for the thumbnail so a grid of fifty
    listings stays light on a phone; the detail view asks for the full image.
    """

    __tablename__ = "item_photos"
    __table_args__ = (
        UniqueConstraint("item_id", "source_url", name="uq_photo_item_source"),
        # The photos still waiting to download, and only those: a few hundred
        # rows among a hundred thousand. Every pass of the download queue and
        # every backlog count asks for exactly these, and without this read
        # the whole table to find them -- 71,871 sequential scans on
        # production by 2026-10-03. See migration 0056.
        Index(
            "ix_item_photos_pending",
            "item_id",
            postgresql_where=text("filename IS NULL"),
            sqlite_where=text("filename IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Path relative to the configured image root, e.g. "royal-tiger/12/ab34.jpg".
    # Photos are never served as static files; they go through an authenticated
    # API endpoint that resolves this against the image root.
    filename: Mapped[str | None] = mapped_column(String(512))
    #: Down-sized copy, generated on our side during the scan.
    thumb_filename: Mapped[str | None] = mapped_column(String(512))
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(64))
    bytes: Mapped[int | None] = mapped_column(Integer)
    thumb_bytes: Mapped[int | None] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: How many times this photo has been asked for and not arrived.
    #:
    #: A queued photo is a row with no ``filename``, so without a counter a URL
    #: that can never succeed is indistinguishable from one that has not been
    #: reached yet — and gets retried on every scan forever. The queue is
    #: ordered by this, so a dead row drifts to the back rather than occupying
    #: the per-scan budget ahead of photos that would work.
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Why the last attempt failed, for whoever is wondering where the picture
    #: went. Cleared on success.
    last_error: Mapped[str | None] = mapped_column(Text)

    item: Mapped["Item"] = relationship(back_populates="photos")


class HostCooldown(Base):
    """A host that has told us to go away, and when it becomes polite to ask again.

    Per *host* rather than per site, because that is the unit a rate limiter
    actually works on: a vendor's pages and their uploads directory are usually
    the same host, and the CDN in front of both is the thing counting. A
    refused *photograph* is recorded under ``<host> (photos)`` instead, and
    holds back only photo downloads; see :mod:`app.services.cooldown`.

    Shared through the database because nothing else is shared. The scheduler,
    the CLI and a `make photos` run are separate processes, and a limit learned
    in one of them used to be unlearned the moment it exited.
    """

    __tablename__ = "host_cooldowns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    host: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    #: When it becomes reasonable to ask this host for something again.
    until: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    #: Consecutive refusals, which is what makes the wait grow. Reset by a
    #: request that succeeds.
    refusals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255))
    first_refused_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_refused_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Set when this pause is a whole platform resting rather than this host
    #: refusing on its own account: "Shopify" when two Shopify shops answered
    #: 429 within a day. See :mod:`app.services.platform_rest`. A success does
    #: not lift such a pause early, the scheduler does not start scans into
    #: it, and the canary does not report the shop.
    platform: Mapped[str | None] = mapped_column(String(32))


class ReferenceGeneration(Base):
    """One counter, moved on by every change to the reference tables.

    How a process learns that another one -- a command-line edit, a script --
    changed the armory, makers, countries, designations or classifier words
    it holds compiled in memory. See :mod:`app.services.refgen`. Migration
    0088; always the one row, id 1.
    """

    __tablename__ = "reference_generation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    generation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    changed_at: Mapped[datetime | None] = mapped_column(DateTime)


class PlatformRefusal(Base):
    """The last time a shop on a hosted platform answered 429.

    One row per host, overwritten by each refusal. This is the evidence
    :mod:`app.services.platform_rest` counts: two hosts on the same platform
    inside a day is the platform limiting this address, not one shop limiting
    us, and that is when every shop on it rests for a week.
    """

    __tablename__ = "platform_refusals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    host: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    refused_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class BackupSetting(Base, TimestampMixin):
    """How often the database is snapshotted, and how many are kept.

    **One row, id 1.** A schedule is a property of the installation, not of a
    user, and there is nothing to key it by.

    These three settings used to live in config.yaml. They moved here because
    an administrator is the person who should decide how often a backup is
    taken and how many to keep, and editing a YAML file on the server and
    restarting is not a thing an administrator should have to do to change a
    retention window. What stayed in config.yaml is ``backups.directory``:
    where files land on disk is an operator's decision about the machine, not
    an administrator's about policy, and a text box that can point the writer
    at any path is a worse idea than an unchangeable default.

    The values in config.yaml seed this row the first time it is created, so a
    deployment that had configured them keeps what it had.
    """

    __tablename__ = "backup_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Hours between snapshots. Measured against the newest file on disk rather
    #: than against a timer, so a process that restarts twice a day still
    #: produces one backup a day. See services.backup.is_due.
    interval_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    #: How many to keep. The oldest beyond this are deleted after each run.
    keep: Mapped[int] = mapped_column(Integer, default=10, nullable=False)

    #: What happened last time, so the admin page can say so without reading a
    #: log. Set by both the scheduler and the "Back up now" button.
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_status: Mapped[str | None] = mapped_column(String(16))
    last_error: Mapped[str | None] = mapped_column(String(500))
    last_bytes: Mapped[int | None] = mapped_column(Integer)


class PriceHistory(Base):
    """Every price observation, so a listing's price over time is queryable.

    A row is written only when the observed price differs from the last one for
    that item, keeping the table proportional to real changes rather than to the
    number of scans.
    """

    __tablename__ = "price_history"
    __table_args__ = (Index("ix_price_item_observed", "item_id", "observed_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scan_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("scan_runs.id", ondelete="SET NULL"), index=True
    )
    price: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False, index=True
    )

    #: Where the price came from when it was not a scan: "email" for a listing
    #: an email named and the inbox reader re-read, "watch" for the watchlist
    #: poll. None for a scan. Lets the price bands tell a short sale apart.
    source: Mapped[str | None] = mapped_column(String(16))
    item: Mapped["Item"] = relationship(back_populates="prices")
    scan_run: Mapped["ScanRun | None"] = relationship(back_populates="prices")


# ---------------------------------------------------------------------------
# Email digests
# ---------------------------------------------------------------------------
class SavedSearch(Base, TimestampMixin):
    """A named set of browse filters, optionally mailed every digest.

    **The query is stored as the browse page's own query string**, not as a
    column per filter. The filter set has grown four times already and a column
    each would mean a migration each time; this way "run this search" is a
    redirect and nothing more. It is canonicalized on the way in -- sorted,
    with the paging parameters dropped -- so two searches built by the same
    clicks in a different order are one search.

    It is *validated* on the way in too, by the same code the browse endpoint
    uses. A saved search is run unattended, and a row that has rotted into an
    unknown parameter would otherwise mail an empty result with nobody to see
    the error.
    """

    __tablename__ = "saved_searches"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_saved_search_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    query: Mapped[str] = mapped_column(String(2000), nullable=False, default="")
    #: Also inside ``query``; kept here so the list page can show it and the
    #: digest can order by it without re-parsing.
    sort: Mapped[str] = mapped_column(String(32), nullable=False, default="price_asc")

    email_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    #: How many listings the email carries. The cap is on the *email* only:
    #: running the search from its own page returns everything it matches.
    email_item_limit: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    last_emailed_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: "Tell me the moment one appears." A want list is a saved search with
    #: this on and a price ceiling in its query: each listing that comes to
    #: match it -- newly listed, reduced, or back in stock -- is mailed and
    #: pushed once, on the scheduler's next tick, rather than waiting for the
    #: digest. See app.services.wantlist.
    alert_instantly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: When the alert was last switched on. Only what changed after this is
    #: news: the listings already matching are the ones the search page shows,
    #: and switching the alert on must not mail forty of them at once.
    alert_since: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="saved_searches")


class CollectionItem(Base, TimestampMixin):
    """A gun somebody owns, for keeping track of it and what it is worth.

    Everything but the title is optional: a collection is entered from memory
    as often as from receipts. The model is matched from the title the way a
    scan matches a listing, so a row values itself against the market without
    anybody picking from a list of eleven hundred patterns.

    **No serial number.** It is the one field that turns a list of things
    somebody owns into a record of which guns are in which house, and this
    application has no reason to hold it. The notes are theirs to write in.
    """

    __tablename__ = "collection_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    #: Matched from the title, or cleared by the owner when the match is wrong.
    #: SET NULL for the reason a listing's is: deleting a model from the armory
    #: is a statement about the armory, not about anybody's rifle.
    firearm_model_id: Mapped[int | None] = mapped_column(
        ForeignKey("firearm_models.id", ondelete="SET NULL"), index=True
    )
    #: The owner said the match was wrong. Kept so a later edit of the title
    #: does not quietly put it back.
    model_declined: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    caliber: Mapped[str | None] = mapped_column(String(64))
    manufacturer: Mapped[str | None] = mapped_column(String(128))
    #: The owner's own grade, on the common scale -- see app.services.traits.
    #: What lets the valuation compare like with like.
    condition_grade: Mapped[str | None] = mapped_column(String(16))
    acquired_on: Mapped[date | None] = mapped_column(Date)
    paid: Mapped[float | None] = mapped_column(Float)
    acquired_from: Mapped[str | None] = mapped_column(String(128))
    #: The listing it was bought from, when it was bought through here.
    item_id: Mapped[int | None] = mapped_column(ForeignKey("items.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)

    firearm_model: Mapped["FirearmModel | None"] = relationship()


class CollectionValuation(Base):
    """What one owned gun was worth on one day, so worth can be charted.

    Recorded for every row of a reader's collection on the same day, once a
    week (see app.services.collection.snapshot_due), so the totals line up by
    date: a chart of the sum is a chart of the collection, not of whichever
    rows happened to be valued that day. A row the market cannot price is
    simply absent from that day's snapshot.
    """

    __tablename__ = "collection_valuations"
    __table_args__ = (
        UniqueConstraint("collection_item_id", "recorded_on", name="uq_collection_valuation_day"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    collection_item_id: Mapped[int] = mapped_column(
        ForeignKey("collection_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    estimate: Mapped[float] = mapped_column(Float, nullable=False)
    #: "left" or "shelf", as the valuation said that day.
    basis: Mapped[str] = mapped_column(String(8), nullable=False)


class FflDealer(Base, TimestampMixin):
    """A dealer who will receive a gun for this reader, and what they charge.

    Entered by hand. A reader may list several -- the shop down the road, the
    one by work, a kitchen-table FFL -- and every delivered price is worked
    out at the cheapest of them (User.ffl_transfer_fee).
    """

    __tablename__ = "ffl_dealers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str | None] = mapped_column(String(500))
    url: Mapped[str | None] = mapped_column(String(500))
    transfer_fee: Mapped[float] = mapped_column(Float, nullable=False)

    user: Mapped[User] = relationship(back_populates="ffl_dealers")


class ModelVariant(Base, TimestampMixin):
    """One version of a model as a buyer chooses it: caliber, barrel, finish.

    A model is a design -- "Taurus Tracker" -- and a variant is a product
    within it: the 4" black .44 Magnum, UPC 725327351238, MSRP $X. Barrel
    lengths and finishes live here rather than on the model so the model stays
    one row for the filter, the valuations and the price spectrum, while a
    listing that says "4" STAINLESS" can be matched to the one it is. Pending
    until approved, like every other armory row; written by hand or proposed
    from a maker's own site (``source``). Slice 2 of "New-gun prices" in
    ROADMAP.md; migration 0064.
    """

    __tablename__ = "model_variants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_id: Mapped[int] = mapped_column(
        ForeignKey("firearm_models.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: What it is called on the page: "Tracker .44 Magnum 4\" Matte Black".
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    caliber_id: Mapped[int | None] = mapped_column(ForeignKey("calibers.id", ondelete="SET NULL"))
    barrel_inches: Mapped[float | None] = mapped_column(Float)
    #: One of variants.FINISHES: "Blued", "Stainless", "Black" ...
    finish: Mapped[str | None] = mapped_column(String(32))
    #: Its frame size, in app.services.frames' vocabulary ("Compact",
    #: "K-frame"), read from its label or typed in its dialog. 2026-10-14.
    frame_size: Mapped[str | None] = mapped_column(String(16))
    upc: Mapped[str | None] = mapped_column(String(20), index=True)
    #: The maker's own part or model number: "2-440041TKR".
    maker_part: Mapped[str | None] = mapped_column(String(64))
    msrp: Mapped[float | None] = mapped_column(Float)
    maker_url: Mapped[str | None] = mapped_column(String(500))
    #: "hand", or where a pass found it: "maker-site".
    source: Mapped[str] = mapped_column(String(16), default="hand", nullable=False)
    status: Mapped[ArmoryStatus] = mapped_column(
        Enum(ArmoryStatus, native_enum=False, length=16),
        default=ArmoryStatus.PENDING,
        nullable=False,
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    #: What it costs new today: the lowest in-stock price gun.deals lists for
    #: its UPC, across how many stores, from which page, asked when. Slice 4 of
    #: "New-gun prices" (app/services/newprices.py); migration 0065.
    new_price: Mapped[float | None] = mapped_column(Float)
    new_stores: Mapped[int | None] = mapped_column(Integer)
    new_price_url: Mapped[str | None] = mapped_column(String(500))
    new_price_checked_at: Mapped[datetime | None] = mapped_column(DateTime)

    model: Mapped[FirearmModel] = relationship(back_populates="variants")
    caliber: Mapped["Caliber | None"] = relationship()


class SerialRange(Base, TimestampMixin):
    """One range of a published serial-to-date table: a model's serials from
    one maker, from ``serial_low`` to ``serial_high``, made in these years.

    Asked for on 2026-10-15 and built on 2026-10-19 ("Serial tables" in
    ROADMAP.md): the M1 Garand's Springfield and Winchester numbers, the M1
    Carbine's contractor blocks, the 1903's and the 1911's. Shipped in the
    armory file under each model, like its variants, and edited on the
    Armory's Serial tables tab. A serial found in a range is dated by it,
    ahead of the estimate from other listings (app.services.serials).

    ``source`` is where the range was read, and is required: a table typed
    from memory is worse than none, because it is believed.
    """

    __tablename__ = "serial_ranges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_id: Mapped[int] = mapped_column(
        ForeignKey("firearm_models.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Whose numbers these are; none for a model only one maker numbered. The
    #: Garand's Winchester and Springfield ranges overlap.
    manufacturer_id: Mapped[int | None] = mapped_column(
        ForeignKey("manufacturers.id", ondelete="CASCADE")
    )
    #: Letters in front of the number, where a block is lettered: Walther's
    #: "BC" is not its "AG". Empty for none.
    prefix: Mapped[str] = mapped_column(String(8), default="", nullable=False)
    #: Letters after it: Colt's post-war Single Action Army runs "…SA", and a
    #: Python's "…E" block is not its plain one. Empty for none.
    suffix: Mapped[str] = mapped_column(String(8), default="", nullable=False)
    serial_low: Mapped[int] = mapped_column(Integer, nullable=False)
    serial_high: Mapped[int] = mapped_column(Integer, nullable=False)
    year_from: Mapped[int] = mapped_column(Integer, nullable=False)
    year_to: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(500), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)

    model: Mapped[FirearmModel] = relationship(back_populates="serial_ranges")
    manufacturer: Mapped["Manufacturer | None"] = relationship()


class ReferenceProposal(Base, TimestampMixin):
    """A Wikipedia article proposed for a maker, model or caliber that has none
    -- or, with ``field="maker_page"``, a model's page on its maker's site.

    Written by ``cli.py armory wikipedia`` (``app.services.wikipedia``) and
    decided on the Armory page: accepting one writes its address onto the row,
    rejecting one keeps it here so the same article is never proposed again.
    ``confident`` is the pass's own judgment -- the article's title names the
    row and the article sits in a firearm category -- and is what "accept all
    confident" takes; it is a label, not a decision.
    """

    __tablename__ = "reference_proposals"
    __table_args__ = (
        UniqueConstraint("target_type", "target_id", "url", name="uq_reference_proposal"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: "model", "manufacturer" or "caliber".
    target_type: Mapped[str] = mapped_column(String(16), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    confident: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Why it was proposed, in a phrase: "title matches; in Category:Rifles of Russia".
    reason: Mapped[str | None] = mapped_column(String(500))
    #: "pending", "accepted" or "rejected".
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)
    #: What accepting it writes: "wikipedia" (the row's ``wikipedia_url``) or
    #: "maker_page" (a model's ``maker_url``; app.services.makerpages). Migration 0071.
    field: Mapped[str] = mapped_column(
        String(16), default="wikipedia", server_default="wikipedia", nullable=False
    )


class WishlistItem(Base):
    """A listing somebody means to buy, for adding up what it would cost.

    Not the watchlist. A watch follows a listing's price and says when it
    moves; a wishlist entry is a plan, and the wishlist page adds up what the
    plan costs delivered -- price, shipping, transfer -- and sets it against
    what each gun is worth. One listing is on a reader's wishlist once.
    """

    __tablename__ = "wishlist_items"
    __table_args__ = (UniqueConstraint("user_id", "item_id", name="uq_wishlist_item"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    #: The asking price on the day it was added, for "down $50 since you added it".
    price_when_added: Mapped[float | None] = mapped_column(Float)
    #: What the last wishlist alert said: the price and whether it was for
    #: sale, sold or gone. Set when the entry is made and again when alerts
    #: are switched on, so an alert reports a change rather than the backlog.
    told_price: Mapped[float | None] = mapped_column(Float)
    told_state: Mapped[str | None] = mapped_column(String(16))
    told_at: Mapped[datetime | None] = mapped_column(DateTime)

    item: Mapped["Item"] = relationship()


class SavedSearchAlert(Base):
    """One listing a want-list alert has told somebody about.

    What makes the alert once per listing: a rifle that drops from $1,450 to
    $1,380 to $1,350 under a $1,400 ceiling is one piece of news, not two. The
    listing matching is the event, not each thing that happens to it after.
    """

    __tablename__ = "saved_search_alerts"
    __table_args__ = (UniqueConstraint("saved_search_id", "item_id", name="uq_saved_search_alert"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    saved_search_id: Mapped[int] = mapped_column(
        ForeignKey("saved_searches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alerted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Country(Base, TimestampMixin):
    """A country of origin, and the spellings that mean it.

    Same story as :class:`Manufacturer`: the list began as regular expressions
    in :mod:`app.services.classify`, so teaching it that "Ishapore" means India
    was a code change for a fact about the world the operator knows and the
    programmer does not.

    ``aliases`` are matched as literal text on word boundaries, never as
    patterns -- they come from a form, and a regular expression from a form is
    both a way to hang the process and a way to match something nobody meant.

    ``position`` decides which rule is tried first. It matters here for the
    same reason it does for makers: a title reading "Czechoslovakian" must be
    tried before one reading "Czech" or every one of them files under the
    shorter name.
    """

    __tablename__ = "countries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    aliases: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=1000, nullable=False, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)


class CaliberDesignation(Base, TimestampMixin):
    """A rifle designation, and the caliber it implies.

    Forty-eight regular expressions in :mod:`app.services.classify`, which is
    where a dealer's shorthand -- "K31", "vz.24", "Type 99" -- was turned into
    a cartridge. Knowing that a Mauser ES340 is a .22 trainer is a fact about
    rifles, not about software, and it belonged where the person who knows it
    can type it.

    ``spellings`` and ``requires`` are both newline-separated lists of literal
    text, never patterns, for the reason :class:`Country` gives: a regular
    expression typed into a form is both a way to hang the process and a way to
    match something nobody meant. The row matches when **any** spelling appears
    and -- if ``requires`` is filled -- when any of *those* appears as well,
    anywhere in the text. That second list is how the original expressed
    "Mauser and 8mm in the same listing"; the co-occurrence rules are the ones
    that cannot be written as a phrase.

    ``whole_word`` is the difference between "walther pp", which is meant to
    catch a Walther PPK, and "ak", which must not catch Krakow. The original
    table drew this line with ``\\b`` on some rules and not others, and the
    column is that same decision made visible.

    ``position`` is load-bearing and more so than for countries: these rules
    are tried **in order** and the first match wins, because several of them
    are "these two words co-occur" rules that match most of a description.
    Scored on specificity instead, ``swiss`` + ``rifle`` beat ``vetterli`` and
    relabeled five Vetterli and Peabody rifles that state their own caliber.
    """

    __tablename__ = "caliber_designations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    caliber: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    spellings: Mapped[str] = mapped_column(Text, nullable=False)
    requires: Mapped[str | None] = mapped_column(Text)
    whole_word: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=1000, nullable=False, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)


class ClassifierKeyword(Base, TimestampMixin):
    """A word that decides whether a listing is a part or a gun.

    Three lists in one table, because they are read together and in a fixed
    order -- two vetoes, then the words themselves:

    * ``accessory`` says the listing is a part.
    * ``promotional`` says the part is being thrown in with a gun. "Mosin-Nagant
      w/ free bayonet" is a rifle.
    * ``firearm`` says the listing names a gun whatever else it mentions.

    ``match`` is ``word``, ``suffix`` or ``substring``, and the distinction has
    a scar behind it. The accessory words were substring tests, and one of them
    was quietly wrong for every Springfield in the catalog: "spring" is inside
    "Springfield", so a Springfield Model 1903 was an accessory and never got a
    caliber -- 23 of the 28 in the database. They are ``word`` now. ``suffix``
    is the single deliberate exception, for "scope": an optic is named by what
    it is on the end of, and a telescope, a periscope and a riflescope are all
    the same kind of thing.

    The two veto lists stay ``substring``, faithfully. "gun" reaching "shotgun"
    and "handgun" is the point of writing it that way.
    """

    __tablename__ = "classifier_keywords"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    keyword: Mapped[str] = mapped_column(String(64), nullable=False)
    match: Mapped[str] = mapped_column(String(16), default="word", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)


class PushSubscription(Base, TimestampMixin):
    """One browser, on one device, that has agreed to be notified.

    Not one per user: a person reads this on a phone and a desktop and expects
    both to buzz, and a browser that has been reinstalled is a new subscription
    rather than an edit to an old one.

    **The endpoint is the capability.** Anyone holding it can send that browser
    a notification -- there is no second credential -- so it is unique, it is
    never shown on a page, and it is the thing that makes this table worth the
    same care as the sessions table.

    ``p256dh`` and ``auth`` are the browser's half of the encryption: the
    public key it generated and a shared secret, both base64url. The server
    holds no private key belonging to a subscription and never could, which is
    why a stolen database cannot read a message that has already been sent.
    """

    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Long: a push endpoint is a URL with an opaque identifier in it, and some
    #: services run to several hundred characters.
    endpoint: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    p256dh: Mapped[str] = mapped_column(String(255), nullable=False)
    auth: Mapped[str] = mapped_column(String(255), nullable=False)
    #: What the browser called itself when it subscribed, so somebody looking
    #: at a list of their own devices can tell which is which. Truncated and
    #: scrubbed on the way in; it is a string from a client.
    user_agent: Mapped[str | None] = mapped_column(String(255))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Consecutive failures. A push service that has stopped answering for a
    #: subscription is usually telling us it is dead, and 404/410 says so
    #: outright -- but a run of ordinary errors means the same thing eventually,
    #: and a subscription nobody prunes is a message sent into nothing forever.
    failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped[User] = relationship()


class ItemOverride(Base, TimestampMixin):
    """What a person decided about one listing, outranking every rule.

    Everything this application knows beyond the vendor's own words is derived
    and recomputed on every scan. That is what lets a rule fix reach eleven
    thousand rows at once, and it is exactly what makes a correction by hand
    impossible: the next scan derives the old answer again.

    A row here is applied last -- after the vendor's fields, after the
    heuristics, after the armory -- so it wins whatever they conclude. Only the
    columns somebody actually set are honored: NULL means "no opinion", never
    "blank it", because an override is a correction and not a second source of
    truth.

    In its own table rather than as columns on :class:`Item`, so that
    ``reclassify --recompute`` -- whose whole job is to rebuild derived fields
    -- cannot mistake an override for one of them.
    """

    __tablename__ = "item_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    caliber: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(String(150), nullable=True)
    model: Mapped[str | None] = mapped_column(String(150), nullable=True)
    kind: Mapped[str | None] = mapped_column(String(40), nullable=True)
    #: Why. An override with no reason is one nobody can safely undo later.
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    set_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    set_by_name: Mapped[str | None] = mapped_column(String(150), nullable=True)

    item: Mapped[Item] = relationship("Item")


class UserSession(Base, TimestampMixin):
    """One sign-in, so that one sign-in can be ended.

    The token stayed stateless for a long time and that was the right default:
    no lookup, no shared state, nothing to keep in step. What it could not do
    was answer "where am I signed in?" or "end that one". The only revocation
    was ``User.token_version``, which retires *every* token at once -- fine for
    a password change, useless for closing the laptop you left at work without
    also signing yourself out of your phone.

    The token now carries this row's id and the row can be marked revoked. The
    cost is one primary-key lookup per request, beside the one that already
    loads the user.
    """

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Somebody else's string, so it arrives scrubbed and truncated.
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    user: Mapped[User] = relationship("User")

    @property
    def is_live(self) -> bool:
        # as_utc because every datetime column here is naive UTC by convention
        # and utcnow() is aware; comparing the two directly raises.
        expires = as_utc(self.expires_at)
        return self.revoked_at is None and expires is not None and expires > utcnow()


class AuditEvent(Base, TimestampMixin):
    """Something an administrator did, kept where it can be read back.

    Failed sign-ins were already logged. What happened *after* somebody got in
    was not: creating an account, changing a role, disabling a site are all
    decisions somebody made, and a log file that scrolls and rotates is not
    where you go to find out who.

    **The actor is kept twice, as an id and as a name.** The foreign key is
    ``SET NULL`` so deleting an account cannot erase what it did, and the name
    survives beside it -- because the row most worth reading is usually the one
    written by somebody who is no longer here.

    Append-only by convention: nothing in the application updates or deletes
    one. A log somebody can edit answers a different question from the one it
    appears to.
    """

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    detail: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    #: What the row held before this change, as JSON, for the events that can
    #: be undone. NULL on everything else -- most of what is logged here is not
    #: reversible, and a sign-in has no "before".
    #:
    #: Unstructured on purpose: the shape differs per target, and a column per
    #: field would be a schema change every time an editable field is added,
    #: for a value nothing ever queries. Written by the endpoint that knows the
    #: shape, read by the one that reverses it, opaque to everything between.
    before_state: Mapped[str | None] = mapped_column(Text, nullable=True)

    actor: Mapped[User | None] = relationship("User")


class PasswordResetToken(Base, TimestampMixin):
    """A one-time link an administrator sends to somebody who cannot get in.

    **Issued by an admin, not requested by a stranger.** The roadmap parked
    self-service reset for a specific reason -- it needs an unauthenticated
    endpoint that issues tokens to anybody who names an address -- and this
    keeps that half authenticated. Only redeeming is open, and redeeming needs
    a token nobody can guess.

    It is not new power. An admin can already set another account's password
    outright through ``PATCH /api/users/{id}``; what this changes is that the
    admin never learns the new one and the person choosing it is the person who
    will use it.

    Hashed at rest with the same Argon2 the passwords use, because for as long
    as it is live the token *is* the password.
    """

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Which administrator sent it. Kept because "who reset this account and
    #: when" is the first question after an account behaves oddly, and SET NULL
    #: rather than CASCADE so deleting an admin does not erase that answer.
    issued_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    user: Mapped["User"] = relationship(foreign_keys=[user_id])


class RecoveryCode(Base, TimestampMixin):
    """One single-use code for signing in without the authenticator.

    A phone is lost, replaced or wiped, and a second factor with no way round
    it is a lockout waiting to happen. Ten of these are issued when two-factor
    is turned on, shown once, and each works exactly once.

    **Hashed, with the same Argon2 the passwords use.** They are password-
    equivalent -- one of them alone is the whole second factor -- so storing
    them in the clear would undo most of what the second factor is for.

    Used ones are kept rather than deleted, so "you have three left" is
    answerable and a code arriving twice can be told from a code that never
    existed.
    """

    __tablename__ = "recovery_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="recovery_codes")


class WatchedItem(Base, TimestampMixin):
    """One listing a user is following.

    The catalog answers "what is on the shelves" and, since the price spectrum,
    "is this a good deal". It could not answer "tell me when *that one* moves",
    which is the question somebody has about the rifle they have decided they
    want and will not pay this week's price for. Until now the only way to find
    out was to come back and look.

    **A row per (user, listing), and nothing about the listing copied onto it.**
    The price, the title and whether it has sold all live on the item and change
    under it; duplicating any of them here would create a second version of the
    truth whose only job is to go stale. What this table holds is the fact that
    somebody cares, and the one number that is theirs rather than the vendor's.

    Deleted with the user and with the listing. A de-listed gun keeps its row --
    that is the interesting case, not a reason to forget -- because a scan
    marks a listing inactive rather than removing it. Only a genuine delete
    cascades, and nothing in the application does that to an item.
    """

    __tablename__ = "watched_items"
    __table_args__ = (UniqueConstraint("user_id", "item_id", name="uq_watched_item"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: "Tell me if it drops below this." NULL means any movement is worth
    #: hearing about, which is the sensible default for a gun somebody is
    #: merely following rather than waiting on.
    target_price: Mapped[float | None] = mapped_column(Float)
    #: Why this one, in the watcher's own words. Optional, and never shown to
    #: anybody else: a watchlist of forty rifles is unreadable without it.
    note: Mapped[str | None] = mapped_column(String(200))
    #: Mail me the moment it reaches the target, rather than in the next
    #: digest. Off by default: an alert is an interruption, and somebody who
    #: has not asked for one has not asked to be interrupted.
    alert_immediately: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    #: The price this watch was last alerted about, and the watermark the alert
    #: runs on.
    #:
    #: The digest has ``last_digest_cutoff`` to tell it what is new. An alert
    #: fires between digests and so has no such clock -- without one it would
    #: mail the same $650 every five minutes until somebody bought the rifle.
    #: A *price* rather than a timestamp, because the question an alert asks is
    #: "is this a number I have not told you about", and a vendor who reverts a
    #: price and drops it again has genuinely done something worth a second
    #: email.
    #: Mail me the moment it is back in stock. Independent of a target: for a
    #: sold-out CMP grade there is no price to wait for, only its return.
    alert_restock: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: When the last back-in-stock alert went out, so one return is one email.
    restock_alerted_at: Mapped[datetime | None] = mapped_column(DateTime)
    alerted_price: Mapped[float | None] = mapped_column(Float)
    alerted_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="watched_items")
    item: Mapped["Item"] = relationship()


class EmailPreference(Base, TimestampMixin):
    """Per-user digest settings."""

    __tablename__ = "email_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    frequency_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)

    include_new_items: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Hard per-site cap so a big scan cannot produce a hundred-item email.
    new_items_per_site_limit: Mapped[int] = mapped_column(Integer, default=10, nullable=False)

    include_price_drops: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    price_drops_per_site_limit: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    # Ignore trivial markdowns below this dollar amount.
    minimum_price_drop: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Don't email when there is nothing new to say.
    skip_when_empty: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # IANA name used only to render times inside the email body, where there is
    # no browser to do the conversion. Storage stays UTC.
    #: NULL means "never chosen", so the UI can offer the browser's own zone
    #: rather than silently defaulting everyone to UTC. Readers fall back to
    #: UTC; only an explicit choice is stored.
    display_timezone: Mapped[str | None] = mapped_column(String(64))

    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    next_send_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    # Watermark: items first seen after this point are "new" in the next digest.
    last_digest_cutoff: Mapped[datetime | None] = mapped_column(DateTime)
    #: The monthly market report: what got cheaper, scarcer and sold fastest.
    #: Opt-in, and independent of the digest -- see services/marketreport.py.
    market_report: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: When this reader was last sent one, so a month gets one.
    market_report_sent_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="email_preference")
    sites: Mapped[list["EmailPreferenceSite"]] = relationship(
        back_populates="preference", cascade="all, delete-orphan"
    )

    @property
    def site_ids(self) -> list[int]:
        return [link.site_id for link in self.sites]


class EmailPreferenceSite(Base):
    """Which sites a user wants included in their digest.

    No rows for a preference means every enabled site is included.
    """

    __tablename__ = "email_preference_sites"
    __table_args__ = (UniqueConstraint("preference_id", "site_id", name="uq_pref_site"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    preference_id: Mapped[int] = mapped_column(
        ForeignKey("email_preferences.id", ondelete="CASCADE"), nullable=False, index=True
    )
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True
    )

    preference: Mapped["EmailPreference"] = relationship(back_populates="sites")
    site: Mapped["Site"] = relationship()


class EmailLog(Base):
    """Record of every digest attempt, for the admin's delivery view."""

    __tablename__ = "email_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[EmailStatus] = mapped_column(
        Enum(EmailStatus, native_enum=False, length=16), nullable=False, index=True
    )
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    subject: Mapped[str | None] = mapped_column(String(512))
    new_item_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    price_drop_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)

    #: What was actually sent. Both parts, because they answer different
    #: questions: the HTML is the message as it arrived, and the text is the
    #: one worth reading in a table or searching through.
    #:
    #: NULL on a row written before this was recorded, and on a SKIPPED row
    #: where no message was ever built.
    body_html: Mapped[str | None] = mapped_column(Text)
    body_text: Mapped[str | None] = mapped_column(Text)

    user: Mapped["User"] = relationship(back_populates="email_logs")


class HotDealSetting(Base, TimestampMixin):
    """What counts as a hot deal, and how often the catalog is re-read for them.

    **One row, id 1**, for the same reason :class:`BackupSetting` has one: this
    is a property of the installation, and there is nothing to key it by.

    Every threshold here was measured against the live catalog rather than
    picked, and the defaults are what that measurement said. Of 9,323 active
    priced listings, 4,092 have at least three peers of the same model and
    cartridge; ranking those purely by how far below their peers they sit puts
    a $25 ``GERMAN LUGER P.08 PISTOL SEAR`` at the top of the page, because a
    sear matched to the Luger model sits in a group of complete Lugers and
    reads as 99% below the median. The discount *ceiling* is what keeps the
    parts, the replicas and the wrecks out, and it is the reason this is four
    numbers rather than one. See :mod:`app.services.hotdeals`.
    """

    __tablename__ = "hot_deal_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    #: Hours between passes over the catalog. Measured from ``last_run_at``
    #: rather than from a timer, so a process that restarts twice a day still
    #: refreshes on its own cadence -- the same argument backups make.
    interval_hours: Mapped[int] = mapped_column(Integer, default=8, nullable=False)

    #: How many of its peers a listing must undercut, as a percentage. This is
    #: ``PricePosition.cheaper_than``, which is the statistic the listing page
    #: already prints, so a deal here and "cheaper than 84% of them" there are
    #: the same sentence.
    min_cheaper_than: Mapped[int] = mapped_column(Integer, default=80, nullable=False)

    #: How far below the group's median the price must be, as a percentage.
    #: The floor keeps out the merely-slightly-cheaper: in a group whose
    #: prices all sit within a few dollars, the cheapest undercuts every one
    #: of them and is not a deal.
    min_discount_percent: Mapped[int] = mapped_column(Integer, default=20, nullable=False)

    #: ...and the ceiling, which is the one that does the real work. Measured:
    #: between 20% and 65% below the median the listings are guns, and good
    #: ones -- an FN 150 Match at $395 against a $595 median, a Walther PPK at
    #: $1,750 against $2,750. Past about 65% they stop being the same object as
    #: their peers: a magazine, a bolt, a frame, a non-firing miniature, a
    #: sporterized wreck. No threshold tells those apart from a bargain,
    #: because they are not mispriced -- they are mismatched.
    max_discount_percent: Mapped[int] = mapped_column(Integer, default=65, nullable=False)

    #: How many different shops the peer group must span. One dealer's shelf is
    #: that dealer's pricing and not a market -- the same finding the Market
    #: page reports as `concentrated` -- so a listing undercutting only its own
    #: shop's other copies is an internal price spread rather than a deal.
    min_vendors: Mapped[int] = mapped_column(Integer, default=2, nullable=False)

    #: The second signal (asked for 2026-10-11): how far under its variant's
    #: new price a listing must be to count, as a percentage. Only a listing
    #: linked to exactly one variant with a known new price is asked, and the
    #: ceiling above still applies -- a part matched to a gun is not 90% under
    #: new either.
    min_under_new_percent: Mapped[int] = mapped_column(
        Integer, default=25, server_default="25", nullable=False
    )

    #: Days after which a price we already mailed somebody about may be mailed
    #: again as a reminder; 0 means never. Covers hot-deal emails *and*
    #: watchlist target alerts, so one setting answers "how long do we stay
    #: quiet about the same price". See :mod:`app.services.renotify`: without
    #: an expiry, one old email could keep a listing silent forever.
    renotify_after_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    #: What happened last time, so the page can say so without reading a log.
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_status: Mapped[str | None] = mapped_column(String(16))
    last_error: Mapped[str | None] = mapped_column(String(500))
    #: How many deals the last pass found, and how many listings it considered.
    last_deal_count: Mapped[int | None] = mapped_column(Integer)
    last_considered: Mapped[int | None] = mapped_column(Integer)
    last_seconds: Mapped[float | None] = mapped_column(Float)


class HotDeal(Base):
    """One listing that is currently cheap for what it is.

    **A cache with a clock, not a record.** Every row is rebuilt from scratch
    by each pass, so nothing here is a fact worth keeping -- it is the answer
    to a question that takes a minute to compute and is asked by every page
    load. ``first_listed_at`` is the exception and is carried across a rebuild:
    "new since you last looked" needs to survive the recompute that finds the
    same deal again.

    Keyed by item, one row per listing. The bucket is stored rather than
    derived on read so the three filters are an indexed column rather than a
    boolean expression over four flags.
    """

    __tablename__ = "hot_deals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    #: rifle | pistol | police_surplus | concealed_carry | black_powder. The browse filter's
    #: own buckets, from
    #: :data:`app.services.search.KINDS`, so the two pages cannot disagree
    #: about where a police trade-in Glock belongs.
    bucket: Mapped[str] = mapped_column(String(20), nullable=False, index=True)

    #: The price this deal was computed from. Compared against the listing's
    #: live price to tell a stale row from a current one, and it is what an
    #: alert's watermark is measured against -- see :class:`HotDealNotice`.
    price: Mapped[float] = mapped_column(Float, nullable=False)
    #: The peer figures. None on a deal found only against the new price, whose
    #: group may be too small for a median (migration 0066).
    median_price: Mapped[float | None] = mapped_column(Float)
    #: How far below the median, as a percentage. The sort key for the page:
    #: the whole point is "show me the best ones first".
    discount_percent: Mapped[float | None] = mapped_column(Float, index=True)
    #: How many peers this undercuts, as a percentage.
    cheaper_than: Mapped[int | None] = mapped_column(Integer)
    peer_count: Mapped[int | None] = mapped_column(Integer)
    vendor_count: Mapped[int | None] = mapped_column(Integer)
    #: The listing's variant's lowest new price, and how far under it the
    #: listing is, when it is linked to one whose new price is known.
    new_price: Mapped[float | None] = mapped_column(Float)
    under_new_percent: Mapped[float | None] = mapped_column(Float)

    #: How many identical offers this row stands for: the same gun, at the
    #: same shop, at the same price. One, for nearly all of them.
    #:
    #: Dealers buy surplus by the crate and list it one rifle at a time. A
    #: shop with nine W+F Bern K11s at $295 has nine genuinely cheap rifles
    #: and one thing to tell somebody, and without this the page opened with
    #: nine identical rows -- measured, on the catalog as it stands: 216
    #: qualifying listings are 163 distinct offers.
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    #: When this listing first became a deal, carried across rebuilds.
    first_listed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    #: When the pass that wrote this row ran.
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    item: Mapped["Item"] = relationship()


class HotDealPreference(Base, TimestampMixin):
    """Which hot deals one reader wants mailed, and whether they want any.

    **No row means subscribed to all five**, which is how every existing
    account gets the feature without a backfill and how every new one gets it
    without a signup step. A row exists only once somebody has changed
    something. The same shape ``EmailPreferenceSite`` uses for "no rows means
    every site".

    Separate from :class:`EmailPreference` rather than four more columns on it.
    That row answers "send me a digest on a schedule" and carries a schedule's
    worth of machinery -- a frequency, a watermark, a next-send time. This
    answers "tell me when something is cheap", has no schedule of its own, and
    fires when the pass that finds them finishes. Somebody with digests off has
    still asked for these.
    """

    __tablename__ = "hot_deal_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    include_rifles: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    include_handguns: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    include_police_surplus: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    include_concealed_carry: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    include_black_powder: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    include_suppressors: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    #: Only deals that match at least one of this reader's saved searches.
    #: Off by default, so turning the feature on changes nothing for anybody
    #: until they ask. The categories above still apply on top of it.
    match_saved_searches: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="hot_deal_preference")


class InboxSetting(Base, TimestampMixin):
    """The vendor-mailing-list reader's switch, cadence and last result.

    One row, like the hot-deal and backup settings. The notification account
    is subscribed to the mailing lists of the shops we read; this says whether
    and how often its inbox is checked for their mail. See
    :mod:`app.services.inbox`.
    """

    __tablename__ = "inbox_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: Off until an administrator turns it on: reading a mailbox is not
    #: something an install should start doing by itself.
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Hours between checks, measured from ``last_run_at``. Mailing lists send
    #: a few times a week, so every couple of hours is prompt enough.
    interval_hours: Mapped[int] = mapped_column(Integer, default=2, nullable=False)

    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_status: Mapped[str | None] = mapped_column(String(16))
    last_error: Mapped[str | None] = mapped_column(String(500))
    #: How many messages the last check looked at, and how many were new mail
    #: from a shop we read. Without them a wrong password and a quiet week look
    #: the same.
    last_looked_at: Mapped[int | None] = mapped_column(Integer)
    last_recorded: Mapped[int | None] = mapped_column(Integer)


class VendorEmail(Base):
    """One marketing email from a shop we read, recorded once.

    Keyed by the message's own ``Message-ID``, so a message seen again on the
    next check -- the search window overlaps on purpose -- is not recorded
    twice. **Only vendor mail is stored.** The notification account is shared
    (replies to "request access" land there too), and anything not from a
    shop we read is looked at and left alone.

    The body is not stored yet. Following an email's links to the listings it
    names is the next step (ROADMAP, "Vendor mailing lists", bite 2).
    """

    __tablename__ = "vendor_emails"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    message_id: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    site_id: Mapped[int | None] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), index=True
    )
    from_address: Mapped[str] = mapped_column(String(320), nullable=False)
    subject: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    #: A "please confirm your subscription" request rather than marketing.
    #: Recorded, but it does not count as the list working: until real mail
    #: follows, the Sites card asks for the confirmation instead of going
    #: green.
    asks_to_confirm: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: When the vendor sent it, from its Date header; when we recorded it.
    received_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    #: When its links were followed; None until then. An email recorded before
    #: link-following existed is picked up by the next check, whose search
    #: window overlaps.
    links_read_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: The email's text, capped, for reading coupon codes and end dates later
    #: (ROADMAP, "Vendor mailing lists", bite 3). Vendor marketing only.
    body_text: Mapped[str | None] = mapped_column(Text)
    #: When its text was read for an offer; None until then (see offers.py).
    offers_read_at: Mapped[datetime | None] = mapped_column(DateTime)

    site: Mapped["Site | None"] = relationship()
    links: Mapped[list["VendorEmailLink"]] = relationship(
        back_populates="email", cascade="all, delete-orphan"
    )


class VendorOffer(Base):
    """A discount a vendor's email offered: what, with which code, until when.

    Read from the email's text (see :mod:`app.services.offers`), because none
    of it is on a product page. **Never applied to a price** -- a price you
    get only at checkout with a code is not the shelf price. Shown beside the
    shop's listings while it lasts; a ``personal`` one (a welcome code sent to
    the notification account) only to administrators.
    """

    __tablename__ = "vendor_offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email_id: Mapped[int] = mapped_column(
        ForeignKey("vendor_emails.id", ondelete="CASCADE"), nullable=False, index=True
    )
    discount: Mapped[str | None] = mapped_column(String(80))
    code: Mapped[str | None] = mapped_column(String(40))
    terms: Mapped[str | None] = mapped_column(String(200))
    personal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: When the email said it ends; None when it did not say.
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: When it stops being shown: ``ends_at``, or a fortnight after the email.
    shown_until: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    #: When the shop was re-scanned after ``ends_at``, so a sale price that has
    #: ended is not shown as current until the next daily scan.
    ended_checked_at: Mapped[datetime | None] = mapped_column(DateTime)

    site: Mapped["Site"] = relationship()
    email: Mapped["VendorEmail"] = relationship()


class VendorEmailLink(Base):
    """One link in a vendor's email, and where following it led.

    Kept for every link that was not footer, so the page can say what an email
    pointed at and -- per shop -- whether its mailing service's links have ever
    been followed successfully. A shop whose mail has arrived but none of whose
    links resolved is one to look at; one that has sent nothing yet is simply
    waiting.
    """

    __tablename__ = "vendor_email_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email_id: Mapped[int] = mapped_column(
        ForeignKey("vendor_emails.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: The link as the email had it (a tracker's address, usually).
    link: Mapped[str] = mapped_column(String(2048), nullable=False)
    text: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    #: Where it led on the shop's site, cleaned of tracking parameters.
    url: Mapped[str | None] = mapped_column(String(2048))
    #: direct, decoded, resolved -- or offsite, subscription, failed.
    how: Mapped[str] = mapped_column(String(16), nullable=False)
    #: The listing it names, when we hold it.
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("items.id", ondelete="SET NULL"), index=True
    )
    #: What re-reading that listing found: "changed", "same", "sold",
    #: "unreadable", "failed"; None when nothing was re-read.
    outcome: Mapped[str | None] = mapped_column(String(16))

    email: Mapped["VendorEmail"] = relationship(back_populates="links")
    item: Mapped["Item | None"] = relationship()


class FlyerNotice(Base):
    """A flyer somebody has already been told about.

    Hunter's Lodge publish their stock as one scanned advertisement at a time,
    and a new one is news the day it goes up. This is the memory that makes
    that email go out **once per flyer**: a re-scan of the same flyer, a
    recovery re-read after an interrupted scan, or a reader-side retry must not
    mail it again. Keyed by the flyer's signature -- its Wix media id and issue
    name -- which is also the prefix of every listing key read from it.
    """

    __tablename__ = "flyer_notices"
    __table_args__ = (UniqueConstraint("site_id", "signature", name="uq_flyer_notice"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    signature: Mapped[str] = mapped_column(String(255), nullable=False)
    #: How many listings the email carried, and how many readers it went to.
    listings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recipients: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: The scan read the flyer with warnings, and the email said so.
    partial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class HotDealNotice(Base):
    """One deal this reader has already been told about, and at what price.

    **The watermark is a price, not a time**, which is the whole of what makes
    the next email different from the last one. Without a memory of its own,
    every pass would mail the same hundred listings; with a timestamp, a
    listing that dropped again after we mentioned it would read as "already
    told you about that one". A price gets both right, and it is the same
    reasoning -- and the same shape -- as ``WatchedItem.alerted_price``.

    So a price change clears the notice by contradicting it rather than by
    deleting it: the row still says "$1,750 was mentioned", the listing now
    says $1,500, and the two disagreeing is exactly the signal to mail again.
    """

    __tablename__ = "hot_deal_notices"
    __table_args__ = (UniqueConstraint("user_id", "item_id", name="uq_hot_deal_notice"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: The price this reader was told about.
    price: Mapped[float] = mapped_column(Float, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    user: Mapped["User"] = relationship()
    item: Mapped["Item"] = relationship()
