"""Pydantic request/response models.

Every datetime leaves this API as ISO-8601 with an explicit ``Z``. Columns are
stored naive-but-UTC, so :func:`utc` re-attaches the timezone on the way out and
the browser has something unambiguous to convert.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    field_serializer,
    field_validator,
)

from .models import ArmoryStatus, FirearmKind


def utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _trimmed(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def _web_address(value: str | None) -> str | None:
    """A web address a page will turn into a link, or None for a blank box.

    "bobsguns.com" is taken to mean https://bobsguns.com. Anything with another
    scheme, or spaces, or no dotted host is refused -- "javascript:alert(1)"
    included, which urlsplit reads as a host and a port.
    """
    if not value:
        return None
    if "://" not in value:
        value = f"https://{value}"
    parts = urlsplit(value)
    try:
        parts.port  # noqa: B018 - raises on "javascript:alert(1)" read as host:port
        valid_port = True
    except ValueError:
        valid_port = False
    if (
        not valid_port
        or parts.scheme.lower() not in ("http", "https")
        or "." not in (parts.hostname or "")
        or any(c.isspace() for c in value)
    ):
        raise ValueError("a web address, like https://example.com")
    return value


#: An optional web address, trimmed, with a blank box read as none. Used
#: wherever somebody types one in that the app then links to: an FFL dealer's
#: site, a maker's site, a model's page on it.
WebAddress = Annotated[
    str | None,
    BeforeValidator(_trimmed),
    Field(default=None, max_length=500),
    AfterValidator(_web_address),
]


class UTCModel(BaseModel):
    """Base model that stamps every naive datetime as UTC when serializing."""

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("*", when_used="json")
    def _serialize_datetimes(self, value: Any) -> Any:
        if isinstance(value, datetime):
            aware = utc(value)
            # utc() only returns None for a None input, which isinstance
            # already excluded; the check keeps the type checker honest.
            if aware is not None:
                return aware.isoformat().replace("+00:00", "Z")
        return value


Username = Annotated[str, Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")]
#: Only a sane hard bound. The real minimum is `security.min_password_length`
#: and is enforced by security.validate_password, so the policy lives in one
#: place and a configured value of, say, 8 is not silently overridden here.
Password = Annotated[str, Field(min_length=1, max_length=1024)]


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=1024)
    #: A six-digit authenticator code, or a recovery code. Optional because the
    #: sign-in is two exchanges: the first says whether one is wanted, and only
    #: an account with two-factor turned on is asked. Sending the password
    #: again with the code is what the second exchange does.
    totp_code: str | None = Field(default=None, max_length=64)


class TwoFactorRequired(BaseModel):
    """The answer to a first exchange for an account that wants a code.

    A 200 with this shape rather than a 401, because nothing has gone wrong:
    the password was right, and the server is asking for the other half. A 401
    would be indistinguishable from a wrong password to the page and to
    anything reading the logs.
    """

    two_factor_required: bool = True
    #: Said plainly so the prompt can offer both without a second link.
    detail: str = "Enter the code from your authenticator, or a recovery code."


class SessionOut(UTCModel):
    """One sign-in, as the person who owns it sees it."""

    id: int
    user_agent: str | None = None
    ip_address: str | None = None
    created_at: datetime | None = None
    #: Whether this change can be put back. True only for an armory edit or
    #: deletion that recorded what the row held beforehand — everything logged
    #: before migration 0032 has nothing to restore, and most of what is logged
    #: here was never reversible. Computed rather than stored so the page never
    #: offers a button that would answer with an error.
    revertible: bool = False
    last_seen_at: datetime | None = None
    expires_at: datetime
    #: Whether this is the session making the request. The list is useless
    #: without it -- "which one is this browser?" is the first thing anybody
    #: asks, and signing yourself out by accident is the obvious mistake.
    current: bool = False


class AuditEventOut(UTCModel):
    """One thing somebody did."""

    id: int
    action: str
    #: Kept beside the id so a deleted account's actions still say who.
    actor_name: str | None = None
    actor_id: int | None = None
    target_type: str | None = None
    target_id: str | None = None
    target_label: str | None = None
    detail: str | None = None
    ip_address: str | None = None
    created_at: datetime | None = None
    #: Whether this change can be put back. True only for an armory edit or
    #: deletion that recorded what the row held beforehand — everything logged
    #: before migration 0032 has nothing to restore, and most of what is logged
    #: here was never reversible. Computed rather than stored so the page never
    #: offers a button that would answer with an error.
    revertible: bool = False


class TotpStart(BaseModel):
    """A freshly issued secret, shown once and never retrievable again."""

    secret: str
    #: The same secret in blocks, for reading off a screen and typing into a
    #: phone. Rendered rather than a QR code: a QR would mean a new frontend
    #: dependency for one screen, and on a phone the URI below opens the
    #: authenticator directly.
    secret_grouped: str
    otpauth_uri: str


class TotpConfirm(BaseModel):
    code: str = Field(min_length=1, max_length=16)


class TotpStatus(BaseModel):
    enabled: bool = False
    confirmed_at: datetime | None = None
    recovery_codes_left: int = 0


class RecoveryCodesOut(BaseModel):
    """Shown once, when two-factor is turned on. There is deliberately no way
    to see them again: a list of second factors retrievable by anybody already
    signed in is not a second factor."""

    codes: list[str]


class TokenResponse(UTCModel):
    #: The session also arrives as an HttpOnly cookie, and that is what the
    #: browser uses. This field stays for scripts and for the test suite, which
    #: need a way to obtain a bearer token -- there is no other.
    #:
    #: **It is the one place the raw token is still visible to script**, and
    #: worth being straight about: the sign-in response can be read by an XSS
    #: that is already running and able to intercept it. What the cookie ends
    #: is the far larger exposure, a token sitting in `sessionStorage` for the
    #: whole session where any script could read it at any moment.
    access_token: str
    # Not a credential: this is the RFC 6750 token type.
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    #: Echoed back in X-CSRF-Token on unsafe requests. Not secret -- it is in a
    #: readable cookie too. It defends by being unreadable to *other* origins.
    csrf_token: str
    expires_at: datetime
    user: "UserOut"


class ResetLinkOut(BaseModel):
    """What an administrator is told after sending a link.

    The link itself is returned **only when the mail did not go** -- a
    self-hosted deployment with no SMTP configured would otherwise have a
    button that silently does nothing. It is not a leak: an admin can already
    set the password outright, so handing them the link grants no power they
    did not have, and it is the difference between a working feature and one
    that needs an email server first.
    """

    sent: bool
    #: Where it went, so the admin can see it is the address they expected.
    email: str
    expires_at: datetime
    #: Present only when `sent` is false.
    url: str | None = None
    detail: str


class PasswordResetRedeem(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    new_password: Password


class PasswordResetCheck(BaseModel):
    """Whether a link is still good, asked before the form is shown.

    So somebody who clicks an expired link is told so, rather than typing a new
    password twice and then being refused.
    """

    valid: bool
    username: str | None = None


class PasswordConfirm(BaseModel):
    """Prove it is still you, for a change that weakens the account."""

    password: str = Field(min_length=1, max_length=1024)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: Password


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class UserOut(UTCModel):
    id: int
    username: str
    email: str
    full_name: str | None = None
    role: Literal["admin", "normal"]
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None = None

    @field_validator("role", mode="before")
    @classmethod
    def _enum_value(cls, value: Any) -> Any:
        return getattr(value, "value", value)


class UserCreate(BaseModel):
    username: Username
    email: EmailStr
    password: Password
    full_name: str | None = Field(default=None, max_length=128)
    role: Literal["admin", "normal"] = "normal"
    is_active: bool = True


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, max_length=128)
    role: Literal["admin", "normal"] | None = None
    is_active: bool | None = None
    # Admin-initiated reset; the user's own change goes through /auth/password.
    password: Password | None = None


# ---------------------------------------------------------------------------
# Sites
# ---------------------------------------------------------------------------
class SiteOut(UTCModel):
    id: int
    slug: str
    name: str
    base_url: str
    description: str | None = None
    enabled: bool
    scan_interval_minutes: int
    requires_browser: bool
    is_available: bool
    last_scan_at: datetime | None = None
    last_success_at: datetime | None = None
    next_scan_at: datetime | None = None
    # Rolled up for the at-a-glance admin list.
    item_count: int = 0
    active_item_count: int = 0
    is_scanning: bool = False
    last_run: "ScanRunOut | None" = None
    #: Seconds until this site's host may be asked for anything again, or None
    #: when it is free. Every fetching process obeys this, so a site that is
    #: resting will not be scanned by the scheduler either — which is worth
    #: saying on the page rather than leaving somebody to wonder why nothing
    #: is happening.
    resting_seconds: int | None = None
    resting_reason: str | None = None
    #: Firearm shipping as it applies -- the override where there is one, the
    #: scraper's declaration otherwise -- and where it came from.
    shipping_long_gun: float | None = None
    shipping_handgun: float | None = None
    shipping_note: str | None = None
    shipping_source: str | None = None
    shipping_overridden: bool = False
    #: Photographs this site has a URL for but no file yet, split by whether
    #: anything will try again on its own. ``photos_pending`` drains by itself
    #: as scans run; ``photos_failed`` has reached the attempt cap and needs
    #: somebody to say the cause is fixed. Two numbers because they want two
    #: different decisions.
    photos_pending: int = 0
    photos_failed: int = 0
    #: Listings whose product page has already been read, and which therefore
    #: will *not* be read again on the next scan. This is what a fix to how a
    #: page is parsed cannot reach on its own, and what "Re-read details"
    #: re-queues.
    details_fetched: int = 0
    #: Where to join this vendor's mailing list, and how, from the scraper
    #: (``SiteScraper.newsletter_url``). A URL of None comes with a note saying
    #: why there is none.
    newsletter_url: str | None = None
    newsletter_note: str = ""
    #: When their last marketing email arrived; None means never, and the card
    #: shows the signup link red.
    marketing_email_at: datetime | None = None
    #: When they asked for the subscription to be confirmed, if that is still
    #: the latest word from them: the card turns amber until real mail follows.
    confirmation_requested_at: datetime | None = None
    #: When an administrator marked that subscription confirmed by hand.
    newsletter_confirmed_at: datetime | None = None


class PhotoRunStarted(BaseModel):
    """What a manual photo drain was asked to do.

    The counts are what was waiting when the request was accepted, not what
    arrived: the fetching happens off-request, because a few hundred
    photographs from a shop that wants a second between them is not something
    to hold an HTTP connection open for.
    """

    #: None when every site was asked for.
    site_id: int | None = None
    waiting: int
    retrying: int
    message: str


class DetailRefetchMarked(BaseModel):
    """What a "read these product pages again" request actually marked."""

    site_id: int
    marked: int
    #: Still carrying a detail mark afterwards, so a capped request can say
    #: whether there is more to do.
    remaining: int
    message: str


class PlannedSiteOut(BaseModel):
    """A vendor the roadmap intends to read but nothing can scan yet.

    Deliberately not a :class:`SiteOut` with the interesting fields blank: it
    has no id, no history and nothing to enable, and giving it the shape of one
    would invite the page to offer controls that cannot work.
    """

    slug: str
    name: str
    base_url: str
    platform: str
    blocker: str


class SiteUpdate(BaseModel):
    #: An administrator's firearm shipping figures, overriding the scraper's.
    #: Sent as null to go back to the declared figure -- which is why these are
    #: told apart from "not sent" by ``model_fields_set`` in the route.
    shipping_long_gun: float | None = Field(default=None, ge=0, le=1000)
    shipping_handgun: float | None = Field(default=None, ge=0, le=1000)
    shipping_note: str | None = Field(default=None, max_length=200)
    enabled: bool | None = None
    # Five minutes is the floor: anything tighter is abusive to the vendor and
    # would overlap with the previous run on a browser-driven site.
    scan_interval_minutes: int | None = Field(default=None, ge=5, le=43_200)
    name: str | None = Field(default=None, max_length=128)
    description: str | None = None


# ---------------------------------------------------------------------------
# Manufacturers
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# The armory: models, calibers, and what an admin does to them
# ---------------------------------------------------------------------------
class CaliberOut(UTCModel):
    id: int
    name: str
    #: Every other way the trade writes the same cartridge, one per line.
    #: ".32 ACP" and "7.65mm Browning" are one round, and this is where that
    #: is said.
    aliases: str | None = None
    status: ArmoryStatus
    notes: str | None = None
    #: The listing titles a pending row was proposed from, so whoever is
    #: judging it can see what it came from.
    first_seen_in: str | None = None
    #: What it was folded into, when it was.
    merged_into: str | None = None
    #: How many listings currently carry this spelling, and how many models
    #: name it -- both are what a merge is about to move.
    item_count: int = 0
    model_count: int = 0
    #: Off takes it out of matching without deleting it. See migration 0018:
    #: deleting is not how a row gets rejected here.
    enabled: bool = True
    #: The cartridge's Wikipedia article and its bullet's diameter in inches,
    #: for the ammunition facts (app.services.ammunition).
    wikipedia_url: str | None = None
    bullet_diameter_in: float | None = None
    #: Reloading it (app.services.reloading): the primer it takes, "wikipedia"
    #: or "hand" for where that came from, and the load typed by hand.
    primer_size: str | None = None
    primer_magnum: bool | None = None
    primer_source: str | None = None
    powder_name: str | None = None
    powder_charge_gr: float | None = None
    powder_bullet_gr: float | None = None


class CaliberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    aliases: str | None = Field(default=None, max_length=4000)
    status: ArmoryStatus = ArmoryStatus.PENDING
    notes: str | None = Field(default=None, max_length=4000)
    enabled: bool = True
    wikipedia_url: WebAddress = None
    bullet_diameter_in: float | None = Field(default=None, gt=0, lt=2)


class CaliberUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    aliases: str | None = Field(default=None, max_length=4000)
    status: ArmoryStatus | None = None
    notes: str | None = Field(default=None, max_length=4000)
    enabled: bool | None = None
    wikipedia_url: WebAddress = None
    bullet_diameter_in: float | None = Field(default=None, gt=0, lt=2)
    #: The primer, by its name in app.services.reloading.PRIMER_SIZES; blank
    #: hands it back to the article. Setting it makes it the caliber's own.
    primer_size: str | None = Field(default=None, max_length=16)
    primer_magnum: bool | None = None
    #: A powder by Graf & Sons' name, from GET /api/ammunition/powders.
    powder_name: str | None = Field(default=None, max_length=128)
    powder_charge_gr: float | None = Field(default=None, gt=0, lt=1000)
    powder_bullet_gr: float | None = Field(default=None, gt=0, lt=2000)


class FirearmModelOut(UTCModel):
    id: int
    name: str
    aliases: str | None = None
    kind: FirearmKind | None = None
    #: Where the pattern comes from, spelled as the classifier spells it so
    #: that a model's answer and a title's answer land in the same bucket.
    country: str | None = None
    #: What it chambers. A list because a model built across decades is often
    #: chambered in more than one round: a Steyr M95 may be 8x50mmR or 8x56mmR.
    caliber_ids: list[int] = Field(default_factory=list)
    calibers: list[str] = Field(default_factory=list)
    #: Every firm that built one. A list because several is normal: the M1
    #: Carbine had nine, and a listing may name any of them or none.
    manufacturer_ids: list[int] = Field(default_factory=list)
    manufacturers: list[str] = Field(default_factory=list)
    wikipedia_url: str | None = None
    #: Still made. See :attr:`app.models.FirearmModel.modern_production`.
    modern_production: bool = False
    #: The model's page on its maker's site.
    maker_url: str | None = None
    #: Its one frame size, for a model only made in one. See services/frames.
    frame_size: str | None = None
    #: Its standard capacity in rounds: the full magazine, not the restricted
    #: ten. See services/capacity.
    capacity: int | None = None
    status: ArmoryStatus
    position: int
    enabled: bool
    notes: str | None = None
    first_seen_in: str | None = None
    merged_into: str | None = None
    #: How many stored listings this model currently matches.
    item_count: int = 0
    #: For a row awaiting approval only: how many listings *name* it. Such a
    #: row links nothing, so ``item_count`` is always 0 there and says nothing
    #: about whether it is worth approving; this does. Counted with the same
    #: search the browse page runs (``search.mention_search``), which is what
    #: the row's eyeball opens. None on every other row.
    mention_count: int | None = None


class FirearmModelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    aliases: str | None = Field(default=None, max_length=4000)
    kind: FirearmKind | None = None
    country: str | None = Field(default=None, max_length=64)
    caliber_ids: list[int] = Field(default_factory=list)
    manufacturer_ids: list[int] = Field(default_factory=list)
    wikipedia_url: str | None = Field(default=None, max_length=500)
    modern_production: bool = False
    maker_url: WebAddress = None
    frame_size: str | None = Field(default=None, max_length=16)
    capacity: int | None = Field(default=None, ge=1, le=100)
    status: ArmoryStatus = ArmoryStatus.PENDING
    position: int = Field(default=1000, ge=0, le=100_000)
    enabled: bool = True
    notes: str | None = Field(default=None, max_length=4000)


class FirearmModelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    aliases: str | None = Field(default=None, max_length=4000)
    kind: FirearmKind | None = None
    country: str | None = Field(default=None, max_length=64)
    caliber_ids: list[int] | None = None
    manufacturer_ids: list[int] | None = None
    wikipedia_url: str | None = Field(default=None, max_length=500)
    modern_production: bool | None = None
    #: Sent blank to clear it.
    maker_url: WebAddress = None
    #: Sent blank to clear it.
    frame_size: str | None = Field(default=None, max_length=16)
    #: Sent null to clear it.
    capacity: int | None = Field(default=None, ge=1, le=100)
    status: ArmoryStatus | None = None
    position: int | None = Field(default=None, ge=0, le=100_000)
    enabled: bool | None = None
    notes: str | None = Field(default=None, max_length=4000)


class ArmoryIds(BaseModel):
    """The rows an action applies to."""

    ids: list[int] = Field(min_length=1, max_length=500)


class ArmoryMerge(BaseModel):
    """Fold one row into another: "Mosin" into "Mosin-Nagant"."""

    source_id: int
    target_id: int


class ArmoryPrimaryName(BaseModel):
    """Which of a row's own spellings should be its name.

    Only a spelling it already has. Inventing one here would be a rename in
    disguise, and a rename has to go through the duplicate check that stops two
    rows claiming one string.
    """

    name: str = Field(min_length=1, max_length=128)


class ArmorySyncChange(BaseModel):
    """One row applying the shipped armory would add or change."""

    name: str
    action: str  # "add" | "update"
    #: For an update, the fields that differ.
    fields: list[str] = Field(default_factory=list)


class ArmorySyncPlan(BaseModel):
    """What applying the shipped armory would do, before it does it.

    Never a deletion: the page does not prune. A row the file leaves out is
    left alone, because the database is curated too and may simply be ahead.
    """

    manufacturers: list[ArmorySyncChange] = Field(default_factory=list)
    calibers: list[ArmorySyncChange] = Field(default_factory=list)
    models: list[ArmorySyncChange] = Field(default_factory=list)
    added: int = 0
    updated: int = 0


class ArmoryAction(UTCModel):
    """What an action did, in the terms the admin page reports it."""

    changed: int = 0
    #: Listings restamped as a side effect. A merge rewrites every listing
    #: carrying the old name, which is worth saying out loud.
    items_restamped: int = 0
    message: str = ""


class ArmorySummary(UTCModel):
    """How much is waiting on somebody, for the badge in the navigation."""

    models: int = 0
    calibers: int = 0
    manufacturers: int = 0

    @property
    def total(self) -> int:
        return self.models + self.calibers + self.manufacturers


class ArmoryKind(UTCModel):
    """One choice for the Kind selector, with the label to show for it."""

    value: str
    label: str
    #: Whether the browse page counts this as a handgun. Shown in the admin
    #: page so the effect of the choice is visible where it is made.
    is_handgun: bool


class CountryOut(UTCModel):
    id: int
    name: str
    aliases: str | None = None
    position: int
    enabled: bool
    notes: str | None = None
    #: How many stored listings currently carry this country. Shown so an
    #: operator disabling a rule can see what it is holding up first.
    listing_count: int = 0


class CountryIn(BaseModel):
    """A country rule as the form sends it.

    ``aliases`` is free text, one spelling per line, and is matched literally.
    Deliberately not a pattern: it comes from a form, and a regular expression
    from a form is both a way to hang the process and a way to match something
    nobody meant.
    """

    name: str = Field(min_length=1, max_length=128)
    aliases: str | None = None
    position: int = 1000
    enabled: bool = True
    notes: str | None = None


class CountryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    aliases: str | None = None
    position: int | None = None
    enabled: bool | None = None
    notes: str | None = None


class MarketBandOut(BaseModel):
    """One value of the chosen dimension, and what it costs."""

    value: str
    listings: int
    low: float
    median: float
    high: float
    currency: str
    #: How many shops the band is drawn from, and the share held by the
    #: largest. Carried because a median from one shelf is that shop's pricing
    #: and not the market's, and a page that did not say so would invite
    #: exactly the wrong conclusion.
    sites: int
    top_site_share: float
    concentrated: bool


class MarketHistoryPointOut(UTCModel):
    """One week of one band: the spread of what was being asked at its end.

    A UTCModel so the week carries its "Z": the listing page draws these on
    the same time axis as the listing's own price observations, and a naive
    timestamp is read by the browser as local time, hours off the other.
    """

    week: datetime
    listings: int
    low: float
    median: float
    high: float


class MarketHistoryOut(BaseModel):
    dimension: str
    value: str
    min_sample: int
    points: list[MarketHistoryPointOut] = Field(default_factory=list)


class ItemMarketHistoryOut(BaseModel):
    """Guns like one listing, week by week. See ``market.history_for``."""

    #: "model" or "caliber": which group "like this one" turned out to mean.
    by: str
    value: str
    min_sample: int
    points: list[MarketHistoryPointOut] = Field(default_factory=list)


class MarketOut(BaseModel):
    """What a kind of gun goes for across every dealer at once.

    See :mod:`app.services.market` for why it is a median, why it is firearms
    only, why the spread is the tenth and ninetieth percentiles rather than the
    range, and why there is no line chart.
    """

    dimension: str
    firearms_only: bool
    min_sample: int
    considered: int
    #: Groups too small to say anything about, reported rather than dropped
    #: silently: a page showing sixty bands out of a hundred and sixty owes
    #: the reader that number.
    thin_groups: int
    thin_listings: int
    bands: list[MarketBandOut]


class TurnoverRowOut(BaseModel):
    """One kind of gun, and how long its listings lasted."""

    value: str
    sold: int
    median_days: float
    fast_days: float
    slow_days: float
    sites: int
    top_site_share: float
    concentrated: bool


class TurnoverOut(BaseModel):
    """How long guns take to sell. See ``market.time_to_sell`` for what counts."""

    dimension: str
    min_sample: int
    measured: int
    floors: int
    thin_groups: int
    thin_listings: int
    rows: list[TurnoverRowOut]


class DeparturesOut(BaseModel):
    """What guns were asking when they left the shelf. See ``market.departures``.

    The bands are the quartiles of the last asking price, not the tenth and
    ninetieth percentiles the shelf bands use: these samples are small.
    """

    dimension: str
    min_sample: int
    measured: int
    marked_sold: int
    thin_groups: int
    thin_listings: int
    bands: list[MarketBandOut]


class PushSubscribeIn(BaseModel):
    """What a browser's PushSubscription serializes to.

    Taken as given and stored: these are the browser's own values, and there is
    nothing here to validate beyond their being present. The endpoint is a
    capability, so it is length-bounded rather than pattern-matched -- a push
    service may host it anywhere it likes.
    """

    endpoint: str = Field(min_length=1, max_length=1024)
    p256dh: str = Field(min_length=1, max_length=255)
    auth: str = Field(min_length=1, max_length=255)


class PushSubscriptionOut(UTCModel):
    """One of a reader's own devices.

    Deliberately without the endpoint or the keys. Nothing on a page needs
    them, and the endpoint is the only thing standing between a stranger and
    the ability to notify that device.
    """

    id: int
    user_agent: str | None = None
    created_at: datetime | None = None
    last_used_at: datetime | None = None
    #: Whether this is the subscription just created. The browser knows which
    #: of its own it is holding; the server cannot tell two apart.
    current: bool = False


class PushStatusOut(UTCModel):
    available: bool
    #: The VAPID public key, which is not a secret: every browser that
    #: subscribes is handed it. Absent when the deployment has no keys, which
    #: is how the page knows not to offer the button.
    public_key: str | None = None
    subscriptions: list[PushSubscriptionOut] = Field(default_factory=list)


class ChangeSiteOut(UTCModel):
    """One shop's week."""

    site_id: int
    slug: str
    name: str
    enabled: bool
    added: int
    sold: int
    delisted: int
    reduced: int
    active: int
    failed_scans: int
    last_success_at: datetime | None = None
    #: Nothing at all changed here. Not an error on its own, and exactly what a
    #: broken scraper looks like, which is why it is a flag and not a filter.
    silent: bool


class ChangeHighlightOut(UTCModel):
    """One listing worth a line, with the reason it earned one."""

    item_id: int
    title: str
    site_name: str
    url: str
    currency: str
    price: float | None = None
    was: float | None = None
    drop: float | None = None
    drop_percent: float | None = None


class ChangesOut(UTCModel):
    """A week in review of the catalog.

    Not the per-user digest: no preferences are applied and every signed-in
    user sees the same answer. See :mod:`app.services.changes`.
    """

    since: datetime
    until: datetime
    days: int
    added: int
    sold: int
    delisted: int
    reduced: int
    active_now: int
    total_reduction: float
    sites: list[ChangeSiteOut]
    biggest_drops: list[ChangeHighlightOut]
    arrivals: list[ChangeHighlightOut]
    new_calibers: list[str]
    new_countries: list[str]
    new_manufacturers: list[str]


class CaliberDesignationOut(UTCModel):
    id: int
    caliber: str
    spellings: str
    requires: str | None = None
    whole_word: bool
    position: int
    enabled: bool
    notes: str | None = None
    #: How many stored listings currently carry this caliber -- from any rule,
    #: not only this one. Shown so an operator disabling a rule can see the
    #: size of what it sits in front of.
    listing_count: int = 0


class CaliberDesignationIn(BaseModel):
    """A designation rule as the form sends it.

    ``spellings`` and ``requires`` are free text, one spelling per line,
    matched literally. Not patterns, for the reason :class:`CountryIn` gives.
    The rule matches when any spelling appears **and**, if ``requires`` is
    filled, when any of those appears as well -- which is how the table says
    "Mauser and 8mm in the same listing".
    """

    caliber: str = Field(min_length=1, max_length=64)
    spellings: str = Field(min_length=1)
    requires: str | None = None
    whole_word: bool = True
    position: int = 1000
    enabled: bool = True
    notes: str | None = None


class CaliberDesignationUpdate(BaseModel):
    caliber: str | None = Field(default=None, min_length=1, max_length=64)
    spellings: str | None = Field(default=None, min_length=1)
    requires: str | None = None
    whole_word: bool | None = None
    position: int | None = None
    enabled: bool | None = None
    notes: str | None = None


class ClassifierKeywordOut(UTCModel):
    id: int
    kind: str
    keyword: str
    match: str
    enabled: bool
    notes: str | None = None


class ClassifierKeywordIn(BaseModel):
    """A word that decides whether a listing is a part or a gun.

    ``kind`` picks which of the three lists it joins and ``match`` how hard it
    looks: ``word`` on boundaries, ``suffix`` for an optic — which is named by
    what it is on the end of, so telescope and riflescope both count — and
    ``substring`` anywhere at all, which is what the two veto lists have always
    done and why "gun" reaches "shotgun".
    """

    kind: Literal["accessory", "promotional", "firearm"] = "accessory"
    keyword: str = Field(min_length=2, max_length=64)
    match: Literal["word", "suffix", "substring"] = "word"
    enabled: bool = True
    notes: str | None = None


class ClassifierKeywordUpdate(BaseModel):
    kind: Literal["accessory", "promotional", "firearm"] | None = None
    keyword: str | None = Field(default=None, min_length=2, max_length=64)
    match: Literal["word", "suffix", "substring"] | None = None
    enabled: bool | None = None
    notes: str | None = None


class ManufacturerOut(UTCModel):
    id: int
    name: str
    aliases: str | None = None
    #: How many models the armory says this firm built. The models themselves
    #: are rows there, each carrying all of its makers, rather than a block of
    #: text on the maker — which is what let "M1 Carbine" belong to nine firms
    #: without becoming nine M1 Carbines.
    model_count: int = 0
    #: Codes that name this firm only on its own models -- see
    #: :attr:`app.models.Manufacturer.marks`.
    marks: str | None = None
    position: int
    enabled: bool
    notes: str | None = None
    #: Awaiting approval or in production, exactly as for a model or a caliber.
    #:
    #: This was missing, and the admin page reads it: with no status in the
    #: payload every one of the fifty-one makers drew the "Awaiting approval"
    #: chip -- which is the fallback for a status it does not recognize -- and
    #: promoting them changed nothing visible, because they were approved
    #: already and the next payload still carried no status.
    status: ArmoryStatus = ArmoryStatus.APPROVED
    #: What it was folded into, when it was.
    merged_into: str | None = None
    #: The listing titles a pending row was proposed from.
    first_seen_in: str | None = None
    #: How many listings currently carry this name, so the admin page can show
    #: what an edit is about to affect.
    item_count: int = 0
    #: Where the firm is. The last and weakest answer to a listing with no
    #: country of its own -- see :attr:`app.models.Manufacturer.country`.
    country: str | None = None
    #: The firm's own site.
    website: str | None = None
    #: The firm's Wikipedia article.
    wikipedia_url: str | None = None


class ManufacturerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    #: Approved by default, and deliberately unlike a caliber or a model.
    #:
    #: Those arrive pending because filling a form in is not the same as having
    #: checked it. A maker is different in one respect that decides it: saving
    #: one **re-files every listing it can reach and reports how many moved**,
    #: which is the whole point of the page. A pending maker matches nothing,
    #: so defaulting this to pending would make that number always zero and the
    #: feature silently useless.
    #:
    #: A maker a *scan* proposes is another matter and does arrive pending --
    #: see :func:`app.services.armory.propose_manufacturer`.
    status: ArmoryStatus = ArmoryStatus.APPROVED
    #: Other spellings, one per line. Matched as literal text, never as a
    #: pattern -- see app/services/manufacturers.py.
    aliases: str | None = Field(default=None, max_length=4000)
    #: Codes that name this firm only on a model it is linked to, one per
    #: line: ``byf`` on a K98k, ``SA`` on a Garand. See app/services/arsenals.py.
    marks: str | None = Field(default=None, max_length=4000)
    position: int = Field(default=1000, ge=0, le=100_000)
    enabled: bool = True
    notes: str | None = Field(default=None, max_length=4000)
    country: str | None = Field(default=None, max_length=64)
    website: WebAddress = None
    wikipedia_url: WebAddress = None


class ManufacturerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    aliases: str | None = Field(default=None, max_length=4000)
    #: Codes that name this firm only on a model it is linked to, one per
    #: line: ``byf`` on a K98k, ``SA`` on a Garand. See app/services/arsenals.py.
    marks: str | None = Field(default=None, max_length=4000)

    status: ArmoryStatus | None = None
    position: int | None = Field(default=None, ge=0, le=100_000)
    enabled: bool | None = None
    notes: str | None = Field(default=None, max_length=4000)
    country: str | None = Field(default=None, max_length=64)
    #: Sent blank to clear it.
    website: WebAddress = None
    #: Sent blank to clear it.
    wikipedia_url: WebAddress = None


class VariantOut(BaseModel):
    """One version of a model, as a buyer chooses it. See models.ModelVariant."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    model_id: int
    #: The model's name, for the Armory's Variants tab, which lists every
    #: model's together (2026-10-14).
    model_name: str | None = None
    label: str
    caliber_id: int | None = None
    caliber: str | None = None
    barrel_inches: float | None = None
    finish: str | None = None
    frame_size: str | None = None
    upc: str | None = None
    maker_part: str | None = None
    msrp: float | None = None
    maker_url: str | None = None
    source: str = "hand"
    status: ArmoryStatus
    enabled: bool = True
    #: Today's lowest in-stock price new, from gun.deals; see services/newprices.
    new_price: float | None = None
    new_stores: int | None = None
    new_price_url: str | None = None


class VariantIn(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    caliber_id: int | None = None
    barrel_inches: float | None = Field(default=None, gt=0, le=40)
    #: One of the vocabulary in services/variants.FINISHES; anything else is
    #: read into it ("matte black" is Black) or refused.
    finish: str | None = Field(default=None, max_length=32)
    #: One of services/frames.SIZES; anything else is read into it or refused.
    frame_size: str | None = Field(default=None, max_length=16)
    upc: str | None = Field(default=None, pattern=r"^\d{8,14}$")
    maker_part: str | None = Field(default=None, max_length=64)
    msrp: float | None = Field(default=None, ge=0, le=1_000_000)
    maker_url: WebAddress = None
    status: ArmoryStatus = ArmoryStatus.PENDING
    enabled: bool = True


class VariantUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=200)
    caliber_id: int | None = None
    barrel_inches: float | None = Field(default=None, gt=0, le=40)
    finish: str | None = Field(default=None, max_length=32)
    frame_size: str | None = Field(default=None, max_length=16)
    upc: str | None = Field(default=None, pattern=r"^\d{8,14}$")
    maker_part: str | None = Field(default=None, max_length=64)
    msrp: float | None = Field(default=None, ge=0, le=1_000_000)
    maker_url: WebAddress = None
    status: ArmoryStatus | None = None
    enabled: bool | None = None


class SerialRangeOut(BaseModel):
    """One range of a published serial table. See models.SerialRange."""

    id: int
    model_id: int
    model_name: str
    manufacturer_id: int | None = None
    maker: str | None = None
    prefix: str = ""
    suffix: str = ""
    serial_low: int
    serial_high: int
    year_from: int
    year_to: int
    source: str
    note: str | None = None


class SerialRangeIn(BaseModel):
    model_id: int
    #: None for a model only one maker numbered.
    manufacturer_id: int | None = None
    prefix: str = Field(default="", max_length=8, pattern=r"^[A-Za-z]*$")
    suffix: str = Field(default="", max_length=8, pattern=r"^[A-Za-z]*$")
    serial_low: int = Field(ge=0, le=999_999_999)
    serial_high: int = Field(ge=0, le=999_999_999)
    year_from: int = Field(ge=1700, le=2100)
    year_to: int = Field(ge=1700, le=2100)
    #: Where the range was read: a page's address, or a book and its page.
    #: Required -- a table typed from memory is worse than none.
    source: str = Field(min_length=3, max_length=500)
    note: str | None = Field(default=None, max_length=2000)


class SerialRangeUpdate(BaseModel):
    model_id: int | None = None
    manufacturer_id: int | None = None
    prefix: str | None = Field(default=None, max_length=8, pattern=r"^[A-Za-z]*$")
    suffix: str | None = Field(default=None, max_length=8, pattern=r"^[A-Za-z]*$")
    serial_low: int | None = Field(default=None, ge=0, le=999_999_999)
    serial_high: int | None = Field(default=None, ge=0, le=999_999_999)
    year_from: int | None = Field(default=None, ge=1700, le=2100)
    year_to: int | None = Field(default=None, ge=1700, le=2100)
    source: str | None = Field(default=None, min_length=3, max_length=500)
    note: str | None = Field(default=None, max_length=2000)


class VariantBrief(BaseModel):
    """A variant as a listing shows it."""

    id: int
    label: str
    msrp: float | None = None
    maker_url: str | None = None
    upc: str | None = None
    frame_size: str | None = None
    #: What it costs new today, across how many stores, and where that was read.
    new_price: float | None = None
    new_stores: int | None = None
    new_price_url: str | None = None


class ReferenceProposalOut(BaseModel):
    """A Wikipedia article proposed for a maker or model. See services/wikipedia."""

    id: int
    #: "model" or "manufacturer".
    target_type: str
    target_id: int
    target_name: str
    url: str
    title: str
    #: The article's title names the row and it sits in a firearm category.
    confident: bool
    reason: str | None = None
    #: "wikipedia", or "maker_page" for a model's page on its manufacturer's site.
    field: str = "wikipedia"
    #: "pending", "accepted" or "rejected".
    status: str = "pending"


class ReferenceDecision(BaseModel):
    changed: int
    message: str


class ArmoryWrite(UTCModel):
    """What an armory edit did, including what it cost the catalog.

    An edit here is not confined to the row it touches. Approving a model, or
    adding an alias to a cartridge, re-matches every listing whose text mentions
    any of the spellings involved -- which is the point of the armory, and is
    also several hundred listings changing while the admin looks at one dialog.

    So the count travels back with the row. The maker endpoints have reported
    theirs since they were written; calibers and models computed the same
    number and dropped it on the floor, so the two most consequential edits on
    the page were the two that said nothing.
    """

    caliber: CaliberOut | None = None
    model: FirearmModelOut | None = None
    #: Listings re-matched as a result: their armory model link, their caliber,
    #: or both. Not the whole classification -- country, maker and kind are
    #: settled elsewhere and `reclassify` remains the way to rebuild those.
    listings_changed: int = 0


class ManufacturerWrite(UTCModel):
    """What an edit did, including what it cost the catalog."""

    manufacturer: ManufacturerOut | None = None
    #: Listings whose maker changed as a result. Reported because an edit to
    #: one row can silently rewrite hundreds of listings.
    listings_changed: int = 0


# ---------------------------------------------------------------------------
# Scans
# ---------------------------------------------------------------------------
class ScanRunOut(UTCModel):
    id: int
    site_id: int
    status: Literal["running", "success", "partial", "failed", "canceled"]
    trigger: str
    started_at: datetime
    finished_at: datetime | None = None
    duration_seconds: float | None = None
    items_found: int
    items_new: int
    items_updated: int
    items_delisted: int
    price_changes: int
    price_drops: int
    images_downloaded: int
    error_message: str | None = None
    #: Whether this run held back from de-listing more than the site's usual
    #: share (scan_service._shrink_warning), so the Sites page can offer to
    #: scan again and accept it (2026-10-19).
    delist_held_back: bool = False

    @field_validator("status", mode="before")
    @classmethod
    def _enum_value(cls, value: Any) -> Any:
        return getattr(value, "value", value)


class ScanRunDetail(ScanRunOut):
    log: str | None = None
    site_name: str | None = None


class ScanStartResponse(BaseModel):
    scan_run_id: int
    site_id: int
    message: str


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------
class PricePointOut(UTCModel):
    price: float
    currency: str
    observed_at: datetime
    #: "email" or "watch" when the price did not come from a scan.
    source: str | None = None


class PhotoOut(BaseModel):
    id: int
    position: int
    # Paths to the authenticated image endpoint; never filesystem paths.
    url: str
    thumbnail_url: str | None = None
    #: At most 1600 pixels on the long edge, for the listing page's main
    #: photo; ``url`` is the original, for the full-size viewer.
    display_url: str | None = None
    width: int | None = None
    height: int | None = None


class ItemOut(UTCModel):
    #: On this reader's wishlist. Sent with every listing, the detail page and
    #: the browse cards alike, so the cart renders in its true state on first
    #: paint.
    wishlisted: bool = False
    #: Curio and relic, worked out when the record is built rather than stored.
    #: The fifty-year boundary rolls, so a stored answer would be wrong within
    #: the year; ``cr_evidence`` says which of the three sources answered, so a
    #: page can show its working instead of asserting a conclusion about a
    #: regulated purchase. See app.services.curio.
    curio: str | None = None
    #: The same wording the browse facet uses, sent rather than mapped in the
    #: browser: "Not eligible by age" is doing careful work -- the other limbs
    #: of the definition are invisible here -- and two copies of that sentence
    #: is two chances for one of them to become "Not C&R".
    curio_label: str | None = None
    curio_evidence: str | None = None
    #: Antique -- made in 1898 or earlier -- derived the same way, from the
    #: shop's word and the year evidence: antique, not_antique or unknown, and
    #: None for anything not a firearm. See app.services.antique.
    antique: str | None = None
    antique_label: str | None = None
    antique_evidence: str | None = None
    manufacture_year: int | None = None

    #: What a collector checks first, read out of the vendor's words: True,
    #: False or None each. Only sent for a firearm. See app.services.traits.
    import_marked: bool | None = None
    numbers_match: bool | None = None
    refinished: bool | None = None
    finish_percent: int | None = None
    #: The vendor's words for each of the above, and for the grade below,
    #: keyed "import", "numbers", "finish", "condition" -- so the page quotes
    #: rather than asserts.
    trait_quotes: dict[str, str] | None = None
    #: The whole gun's stated condition on one scale, and its label.
    condition_grade: str | None = None
    condition_grade_label: str | None = None
    #: The barrel: its length in inches and whether its muzzle is threaded
    #: (True, False, or None where nothing was said), with the vendor's words
    #: for each keyed "length" and "threaded". Firearms only. See
    #: app.services.barrels.
    barrel_inches: float | None = None
    barrel_threaded: bool | None = None
    barrel_quotes: dict[str, str] | None = None
    #: A handgun's frame size (app.services.frames), and the listing's words
    #: for it -- none where it came from the model's armory row.
    frame_size: str | None = None
    frame_quote: str | None = None
    #: How many rounds it holds (services/capacity): the listing's words in
    #: ``capacity_quote``, or none where it is its model's standard capacity.
    capacity: int | None = None
    capacity_quote: str | None = None
    #: New (True) or used (False), or not known (app.services.newness).
    is_new: bool | None = None
    #: When it was made (app.services.serials): the serial the listing gives,
    #: and the years -- "stated" in its words, or "serial", placed among the
    #: listings that state theirs. ``made_quote`` is the words, or the two
    #: listings it fell between.
    serial: str | None = None
    made_from: int | None = None
    made_to: int | None = None
    made_source: str | None = None
    made_quote: str | None = None

    #: What it costs at the reader's dealer: the price, the shop's firearm
    #: shipping and the reader's transfer fee. Firearms only; each part None
    #: where nobody stated it, and ``delivered_complete`` False when either is
    #: missing, so the total is shown as a floor. See services/delivered.py.
    shipping: float | None = None
    transfer_fee: float | None = None
    #: The dealer that fee is from: the cheapest of the reader's.
    transfer_dealer: str | None = None
    delivered_price: float | None = None
    delivered_complete: bool = False
    shipping_note: str | None = None

    id: int
    site_id: int
    site_name: str | None = None
    #: What to show for a listing with no price, when its shop has words of
    #: its own ("View on site for price"); None means the page's default.
    unpriced_label: str | None = None
    url: str
    title: str
    category: str | None = None
    caliber: str | None = None
    country: str | None = None
    manufacturer: str | None = None
    condition: str | None = None
    #: The armory model this listing matched, when one did. The name to show,
    #: and the id because that is what a filter on it uses — a model renamed
    #: in the armory keeps its listings, which a name filter would not.
    model: str | None = None
    firearm_model_id: int | None = None
    is_rifle: bool
    is_pistol: bool
    is_bayonet: bool = False
    is_parts_kit: bool = False
    is_police_surplus: bool = False
    is_concealed_carry: bool = False
    is_black_powder: bool = False
    is_suppressor: bool = False
    is_sold: bool
    is_active: bool
    current_price: float | None = None
    previous_price: float | None = None
    lowest_price: float | None = None
    currency: str
    first_seen_at: datetime
    last_seen_at: datetime
    price_changed_at: datetime | None = None
    delisted_at: datetime | None = None
    thumbnail_url: str | None = None
    price_drop: float | None = None
    #: The opening of the description, for the list view.
    #:
    #: Truncated here rather than in the browser: a page of 192 listings would
    #: otherwise carry 192 full descriptions, some of them a dealer's several
    #: paragraphs, to render two lines each.
    blurb: str | None = None


class OfferOut(UTCModel):
    """A discount the shop's email offered, shown beside its listings."""

    discount: str | None = None
    code: str | None = None
    terms: str | None = None
    #: A welcome code sent to the notification account. Only an administrator
    #: is ever sent one of these.
    personal: bool = False
    ends_at: datetime | None = None
    shown_until: datetime
    #: When the email came, and its subject, for "as their email of … said".
    received_at: datetime
    subject: str


class MakerLinkOut(BaseModel):
    """One click from a listing to what its maker says about the gun."""

    url: str
    #: "page" -- the model's own page -- or "search", a search of the maker's site.
    kind: Literal["page", "search"]
    maker: str | None = None
    site: str | None = None


class ItemDetail(ItemOut):
    description: str | None = None
    #: What guns like this one were asking when they left the shelf -- the same
    #: armory model, or the same caliber without one -- or None below the
    #: minimum sample. See ``market.departures_for``.
    departures: "MarketBandOut | None" = None
    #: Which of the two it was drawn from: "model" or "caliber".
    departures_by: str | None = None
    #: How this shop cuts prices, when it has done so often enough to say --
    #: "will it drop?". See services/scorecards.py.
    markdown_habit: "ListingHabitOut | None" = None
    #: What the shop's emails offer right now (see services/offers.py).
    offers: list["OfferOut"] = Field(default_factory=list)
    photos: list[PhotoOut] = Field(default_factory=list)
    price_history: list[PricePointOut] = Field(default_factory=list)
    #: What the armory knows about the matched model, for the facts panel.
    #: Absent when nothing matched, which is most listings on most days.
    model_kind: str | None = None
    model_makers: list[str] = Field(default_factory=list)
    model_calibers: list[str] = Field(default_factory=list)
    model_reference_url: str | None = None
    #: Where the pattern is from, as the armory row states it. Not the same
    #: question as the listing's own ``country`` beside it, which is where
    #: this particular gun is said to be from -- so both are shown, and a
    #: disagreement between them is information rather than a bug.
    model_country: str | None = None
    #: Where the maker describes this gun, for a model still in production:
    #: its own page, or a search of the maker's site. See services/makerlink.
    maker_link: MakerLinkOut | None = None
    #: The Wikipedia article of the maker the listing names, where the armory
    #: has one. The model's is ``model_reference_url``.
    maker_wikipedia_url: str | None = None
    #: The finish the title states, read by services/variants. The barrel is
    #: on ItemOut.
    finish: str | None = None
    #: The variant of the model those narrow the listing to, when exactly one;
    #: otherwise the ones it could be, for a model in modern production.
    variant: VariantBrief | None = None
    variant_candidates: list[VariantBrief] = Field(default_factory=list)

    #: Whether *this* reader is watching it, and on what terms. Carried on the
    #: detail response rather than fetched separately: the star has to render
    #: in its true state on first paint, and a second request to find that out
    #: shows an empty star for a moment on a listing somebody is watching --
    #: which reads as having lost the watch.
    watched: bool = False
    watch_target_price: float | None = None
    watch_note: str | None = None
    watch_alert_immediately: bool = False
    watch_alert_restock: bool = False
    #: Whether a person has vouched for the row. A pending row decided nothing
    #: about this listing, and saying so is the difference between "the armory
    #: thinks" and "the armory has been asked and not answered".
    model_status: str | None = None
    #: What the row says it chambers, separately from what this listing does.
    #: A model with several says nothing about which this one is, and the
    #: panel showing both is how that stops looking like a contradiction.
    model_notes: str | None = None

    #: Where each derived field's value came from: `vendor`, `derived`,
    #: `catalog`, or absent when nobody recorded it. A dict rather than four
    #: more fields because it is read as a unit and the page renders it in one
    #: loop; adding a fifth derived field should not need a schema change here.
    #:
    #: Shown because it is the difference between a caliber worth correcting
    #: and one worth trusting. A value the shop published is the dealer's, with
    #: the gun in front of them; one the rules read out of a title is a guess
    #: this application made, and the person deciding whether to override it
    #: cannot tell which without being told.
    sources: dict[str, str] = Field(default_factory=dict)


class SimilarListingOut(BaseModel):
    """One listing worth looking at beside the one on screen, and why.

    The reason travels with the row rather than grouping the response into
    sections: the page shows one list, and a row that cannot say why it is
    there is a recommendation the reader has to take on trust.
    """

    item: ItemOut
    #: The band it came in on -- "same_gun", "same_model", and so on.
    rung: str
    #: What to print for that band. Server-side, so the page and the service
    #: cannot drift on the wording the way two copies of a label do.
    label: str


class PricePositionOut(BaseModel):
    """Where one listing sits among the others of the same gun.

    The bar this draws is scaled by *rank*, not by price: surplus prices are
    skewed hard enough that a dollar axis puts nine listings in ten in its
    leftmost tenth. See services/pricing.py for the measurements.
    """

    count: int
    vendors: int
    low: float
    high: float
    q1: float
    median: float
    q3: float
    price: float
    #: How many peers this listing undercuts, as a percentage -- the ones
    #: dearer than it. A statistic, for the sentence; not where the marker
    #: goes. See services/pricing.py.
    cheaper_than: int
    #: Where the marker goes, 0 to 100: the rank across the whole bar, so the
    #: cheapest sits hard left and the dearest hard right.
    position: float
    model: str | None = None
    manufacturer: str | None = None
    caliber: str | None = None


class FacetValue(BaseModel):
    value: str
    label: str | None = None
    count: int
    #: Which question a value answers, where one facet holds several: the
    #: collector traits are three pairs -- import marks, numbers, finish -- and
    #: the rail draws a heading over each.
    group: str | None = None


class ItemOverrideIn(BaseModel):
    """A correction to one listing.

    Every field optional, and an omitted one means "leave this as it is" while
    an empty one means "stop overriding this". The distinction matters: a form
    that posted every box on every save would assert an opinion about fields
    nobody touched.
    """

    caliber: str | None = None
    country: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    kind: str | None = None
    note: str | None = None


class ItemOverrideOut(UTCModel):
    caliber: str | None = None
    country: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    kind: str | None = None
    note: str | None = None
    #: Kept beside the id so the record survives the account being deleted.
    set_by_name: str | None = None
    updated_at: datetime | None = None


class PriceBucketOut(BaseModel):
    """One column of the price histogram."""

    #: The bucket's own span, so the client draws and labels it without
    #: re-deriving boundaries the server already chose.
    low: float
    high: float
    count: int


class PriceDistributionOut(BaseModel):
    """What the current results cost, as a shape rather than two numbers.

    The rail's price filter had no way to say what a sensible range even was,
    so the reader had to guess and then correct. This is what it guesses from.

    **Log-spaced buckets**, which is not a flourish: this catalog runs from a
    $20 magazine to a $750,000 Gatling gun, and on a linear axis every listing
    but a handful lands in the first column. A histogram nobody can read is a
    worse answer than no histogram.
    """

    #: The cheapest and dearest listing in the current results.
    low: float
    high: float
    #: Where the bulk is. The slider opens here rather than at the extremes,
    #: because one $750,000 listing should not decide the default view.
    typical_low: float
    typical_high: float
    buckets: list[PriceBucketOut] = Field(default_factory=list)
    #: Listings with no price at all — "call for price" is common in the trade.
    #: Counted so that narrowing the range can say what it is setting aside.
    unpriced: int = 0


class ItemFacets(BaseModel):
    sites: list[FacetValue] = Field(default_factory=list)
    categories: list[FacetValue] = Field(default_factory=list)
    #: The armory models the current results match. A filter on this is a
    #: filter on a fact somebody vouched for, rather than on a string a vendor
    #: happened to type — which is the whole difference from the others.
    models: list[FacetValue] = Field(default_factory=list)
    calibers: list[FacetValue] = Field(default_factory=list)
    countries: list[FacetValue] = Field(default_factory=list)
    manufacturers: list[FacetValue] = Field(default_factory=list)
    #: One entry per Type, plus an empty-string entry for "Anything". Counted
    #: over every other filter but not over the Type itself, so each says what
    #: choosing it would show rather than what the current choice already did.
    kinds: list[FacetValue] = Field(default_factory=list)
    #: The finer kind — revolver, carbine, percussion pistol. A second question
    #: from ``kinds``: that one picks which of the five buckets a listing is in,
    #: this one narrows within it. See Item.kind.
    forms: list[FacetValue] = Field(default_factory=list)
    #: Curio and relic, counted the way ``kinds`` is -- over every other filter
    #: but not over this one, so each entry says what choosing it would show.
    #: Three states that partition the catalog, so there is no "Anything" row:
    #: clearing the filter is what "any" means here.
    curio: list[FacetValue] = Field(default_factory=list)
    #: Antique (made in 1898 or earlier), counted the way ``curio`` is.
    antique: list[FacetValue] = Field(default_factory=list)
    #: Import marks, numbers and finish, each value carrying its ``group``.
    #: Counted over the current results, like the multi-select facets.
    traits: list[FacetValue] = Field(default_factory=list)
    #: The whole gun's stated condition, best first rather than busiest first,
    #: with an "Unknown" row for the listings that state none.
    grades: list[FacetValue] = Field(default_factory=list)
    #: A handgun's frame size (services/frames), 2026-10-16.
    frames: list[FacetValue] = Field(default_factory=list)
    #: The price shape of the current results. Absent when nothing in them has
    #: a price, which is a real state on a catalog full of "call for price".
    prices: PriceDistributionOut | None = None
    total: int = 0


class ItemPage(BaseModel):
    items: list[ItemOut]
    total: int
    page: int
    per_page: int
    pages: int
    facets: ItemFacets | None = None


# ---------------------------------------------------------------------------
# Email preferences
# ---------------------------------------------------------------------------
class EmailPreferenceOut(UTCModel):
    enabled: bool
    frequency_hours: int
    include_new_items: bool
    new_items_per_site_limit: int
    include_price_drops: bool
    price_drops_per_site_limit: int
    minimum_price_drop: float
    skip_when_empty: bool
    #: None means the user has never chosen one, so the UI is free to offer
    #: the browser's own zone. Digest rendering falls back to UTC.
    display_timezone: str | None
    site_ids: list[int] = Field(default_factory=list)
    last_sent_at: datetime | None = None
    next_send_at: datetime | None = None
    #: The monthly market report, and when it last went.
    market_report: bool = False
    market_report_sent_at: datetime | None = None


class EmailPreferenceUpdate(BaseModel):
    enabled: bool | None = None
    frequency_hours: int | None = Field(default=None, ge=1, le=8760)
    include_new_items: bool | None = None
    # Capped at 100: the point of the limit is to keep the email readable.
    new_items_per_site_limit: int | None = Field(default=None, ge=1, le=100)
    include_price_drops: bool | None = None
    price_drops_per_site_limit: int | None = Field(default=None, ge=1, le=100)
    minimum_price_drop: float | None = Field(default=None, ge=0, le=1_000_000)
    skip_when_empty: bool | None = None
    display_timezone: str | None = Field(default=None, max_length=64)
    # None leaves the selection alone; an empty list means "every site".
    site_ids: list[int] | None = None
    market_report: bool | None = None


#: What the email-limit dropdown offers, and the only values accepted.
#:
#: A fixed set rather than any number in a range: the control that sets it is a
#: select box, and a value it does not offer is one it cannot then show back --
#: it would render blank, which reads as "unset" for something that is very
#: much set. Nothing else in the application can write this field, so closing
#: the set here closes it everywhere.
#:
#: Mirrored by LIMITS in frontend/src/pages/SavedSearches.jsx.
SAVED_SEARCH_LIMITS = (5, 10, 20, 30, 50, 100)
SavedSearchLimit = Literal[5, 10, 20, 30, 50, 100]


class WatchCreate(BaseModel):
    """Starting to watch a listing, or changing the terms of one.

    Both fields optional: starring with no target is the common case -- "keep
    an eye on this" -- and a target is the stronger statement somebody makes
    when they have decided what they will pay.
    """

    target_price: float | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=200)
    #: Mail me the moment it reaches the target rather than in the next digest.
    #: Meaningless without a target, and ignored when there is none.
    alert_immediately: bool = False
    #: Mail me the moment it is back in stock. Needs no target.
    alert_restock: bool = False


class WatchOut(UTCModel):
    """One watched listing, with the listing itself along for the ride.

    The item is nested rather than flattened: a watchlist row shows a price, a
    photo and a vendor, all of which are the *item's* and all of which change
    under the watch. Copying them up would be a second version of the truth.
    """

    id: int
    item: ItemOut
    target_price: float | None = None
    note: str | None = None
    alert_immediately: bool = False
    alert_restock: bool = False
    restock_alerted_at: datetime | None = None
    #: When this watch last triggered an immediate alert, so the page can say
    #: so rather than leaving somebody wondering whether it works.
    alerted_at: datetime | None = None
    created_at: datetime
    #: What the digest would say about it right now, or null for "nothing since
    #: your last email". Computed from the same rule the digest uses, so the
    #: page and the email cannot disagree about what counts as news.
    headline: str | None = None


class SavedSearchOut(UTCModel):
    id: int
    name: str
    #: The browse page's own query string, canonical. The UI navigates to
    #: ``/?<query>`` to run it, which is why nothing here needs to describe
    #: the filters themselves.
    query: str
    sort: str
    email_enabled: bool
    email_item_limit: int
    last_emailed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    #: How many listings it matches right now — the whole result set, not the
    #: email's capped view of it.
    match_count: int = 0
    #: "Tell me the moment one appears" -- a want list. See services/wantlist.
    alert_instantly: bool = False
    alert_since: datetime | None = None
    #: The price ceiling in its query, if it has one: what a want list calls
    #: its target. Read out of the query rather than stored twice.
    target_price: float | None = None


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    query: str = Field(default="", max_length=2000)
    email_enabled: bool = False
    email_item_limit: SavedSearchLimit = 10
    alert_instantly: bool = False


class SavedSearchUpdate(BaseModel):
    """Every field optional: the list page toggles email without resending the
    query, and the browse page re-saves a query without touching the email."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    query: str | None = Field(default=None, max_length=2000)
    email_enabled: bool | None = None
    email_item_limit: SavedSearchLimit | None = None
    alert_instantly: bool | None = None


class EmailLogOut(UTCModel):
    id: int
    user_id: int
    username: str | None = None
    status: Literal["sent", "failed", "skipped"]
    sent_at: datetime
    subject: str | None = None
    new_item_count: int
    price_drop_count: int
    error_message: str | None = None
    #: Whether the message itself was kept, so the list can offer to show it
    #: without carrying fifty rendered digests to draw a table.
    has_body: bool = False

    @field_validator("status", mode="before")
    @classmethod
    def _enum_value(cls, value: Any) -> Any:
        return getattr(value, "value", value)


class EmailBodyOut(UTCModel):
    """One message, as it was sent."""

    id: int
    sent_at: datetime
    subject: str | None = None
    body_html: str | None = None
    body_text: str | None = None


# ---------------------------------------------------------------------------
# System
# ---------------------------------------------------------------------------
class PolicyOut(BaseModel):
    """Rules the UI needs so it can validate before hitting the server."""

    password_min_length: int
    password_require_uppercase: bool = False
    password_require_lowercase: bool = False
    password_require_numeric: bool = False
    password_require_special: bool = False
    #: The active rules as readable phrases, derived server-side so the text
    #: shown to the user can never drift from what is actually enforced.
    password_requirements: list[str] = Field(default_factory=list)


class HealthOut(BaseModel):
    status: Literal["ok"]
    version: str
    mode: str
    server_time: str


class BackupSettingsOut(UTCModel):
    """UTCModel, not BaseModel: these columns are naive-but-UTC like every
    other datetime here, and without the serializer they reach the browser with
    no timezone at all -- which Date.parse reads as *local*, putting "last run"
    hours out on the very page whose job is to say when the last run was."""

    enabled: bool
    interval_hours: int
    keep: int
    last_run_at: datetime | None = None
    last_status: str | None = None
    last_error: str | None = None
    last_bytes: int | None = None


class BackupSettingsUpdate(BaseModel):
    """Every field optional: the page sends the one that changed."""

    enabled: bool | None = None
    interval_hours: int | None = None
    keep: int | None = None


class BackupSnapshotOut(BaseModel):
    name: str
    bytes: int
    taken_at: str
    #: Per file, not per configuration: a backup directory outlives a move
    #: between engines and afterwards holds both kinds.
    engine: str
    restore_hint: str


class BackupStateOut(BaseModel):
    settings: BackupSettingsOut
    #: Where they land. Shown, not editable -- see api/backups.py.
    directory: str
    engine: str
    restore_hint: str
    snapshots: list[BackupSnapshotOut]
    total_bytes: int
    #: The choices the page offers, so the two ends cannot disagree about them.
    interval_choices: list[int]
    keep_choices: list[int]


class SystemStatusOut(BaseModel):
    version: str
    mode: str
    config_path: str | None
    #: Where the data is. A file path under SQLite, a "postgresql://user@host:port/name" DSN under PostgreSQL.
    database_path: str
    database_engine: str = "sqlite"
    images_path: str
    image_bytes: int
    email_enabled: bool
    scheduler: dict[str, Any]
    counts: dict[str, int]


TokenResponse.model_rebuild()
SiteOut.model_rebuild()


# ---------------------------------------------------------------------------
# Hot deals
# ---------------------------------------------------------------------------
class HotDealOut(UTCModel):
    """One listing that is cheap for what it is, with the evidence attached.

    The listing travels whole, as an ``ItemOut``, so the page can render a
    deal with the same card it renders a search result with. What is added is
    the *measurement* -- and all of it is added, rather than only the headline
    percentage, because a discount with nothing behind it is a marketing claim
    and this one has a peer count and a vendor count behind it.
    """

    item: ItemOut
    bucket: str
    bucket_label: str
    #: The deal in one phrase, the same as the email's: "38% below the usual
    #: price", or "27% under the price new" for one found only against new.
    headline: str = ""
    price: float
    #: The peer figures; None on a deal found only against the new price.
    median_price: float | None = None
    discount_percent: float | None = None
    cheaper_than: int | None = None
    peer_count: int | None = None
    vendor_count: int | None = None
    #: The listing's variant's lowest new price, and how far under it.
    new_price: float | None = None
    under_new_percent: float | None = None
    #: How many identical offers this row stands for -- the same gun, at the
    #: same shop, at the same price. One, for nearly all of them.
    duplicate_count: int
    first_listed_at: datetime


class HotDealSettingsOut(UTCModel):
    """UTCModel for the same reason BackupSettingsOut is: these datetimes are
    naive-but-UTC, and without the serializer "last run" reaches the browser
    with no zone and is read as local."""

    enabled: bool
    interval_hours: int
    min_cheaper_than: int
    min_discount_percent: int
    max_discount_percent: int
    min_vendors: int
    min_under_new_percent: int = 25
    renotify_after_days: int = 30
    last_run_at: datetime | None = None
    last_status: str | None = None
    last_error: str | None = None
    last_deal_count: int | None = None
    last_considered: int | None = None
    last_seconds: float | None = None


class HotDealSettingsUpdate(BaseModel):
    """Every field optional: the page sends the one that changed."""

    enabled: bool | None = None
    interval_hours: int | None = None
    min_cheaper_than: int | None = None
    min_discount_percent: int | None = None
    max_discount_percent: int | None = None
    min_vendors: int | None = None
    min_under_new_percent: int | None = None
    renotify_after_days: int | None = None


class HotDealPreferenceOut(BaseModel):
    """One reader's subscription.

    Always populated, even where no row exists -- the absence *is* the default
    and means all five categories, so a page that had to distinguish the two
    would be reading a storage detail. See models.HotDealPreference.
    """

    enabled: bool
    include_rifles: bool
    include_handguns: bool
    include_police_surplus: bool
    include_concealed_carry: bool = True
    include_black_powder: bool = True
    include_suppressors: bool = True
    match_saved_searches: bool = False
    #: How many saved searches this reader has, so the page can say what the
    #: switch above would narrow to -- and warn when the answer is nothing.
    saved_searches: int = 0
    last_sent_at: datetime | None = None


class HotDealPreferenceUpdate(BaseModel):
    enabled: bool | None = None
    include_rifles: bool | None = None
    include_handguns: bool | None = None
    include_police_surplus: bool | None = None
    include_concealed_carry: bool | None = None
    include_black_powder: bool | None = None
    include_suppressors: bool | None = None
    match_saved_searches: bool | None = None


class HotDealsOut(BaseModel):
    """The page's whole answer: the deals, the tabs, and who is subscribed."""

    bucket: str | None = None
    deals: list[HotDealOut]
    #: How many each filter holds, so the tabs can carry counts without three
    #: more requests.
    counts: dict[str, int]
    labels: dict[str, str]
    #: The order the filters are offered in, decided server-side so the page
    #: and the email cannot disagree about it.
    buckets: list[str]
    #: Which order these deals came back in, echoed for the same reason
    #: ``bucket`` is: the page renders what it was given rather than what it
    #: believes it asked for.
    sort: str
    #: The orders on offer and what to call them, on the same server-decides
    #: footing as ``buckets`` and ``labels``.
    sorts: list[str]
    sort_labels: dict[str, str]
    preference: HotDealPreferenceOut
    #: Present for administrators only; None for everybody else, which is what
    #: the page keys the settings panel off rather than re-deriving the role.
    settings: HotDealSettingsOut | None = None
    interval_choices: list[int] | None = None


class InboxSettingsOut(UTCModel):
    """The vendor-mailing-list reader. UTCModel for its datetimes, as the
    hot-deal and backup settings are."""

    enabled: bool
    interval_hours: int
    last_run_at: datetime | None = None
    last_status: str | None = None
    last_error: str | None = None
    last_looked_at: int | None = None
    last_recorded: int | None = None


class InboxSettingsUpdate(BaseModel):
    enabled: bool | None = None
    interval_hours: int | None = None


class EmailListingOut(BaseModel):
    """A listing an email named, and what re-reading it found."""

    item_id: int
    title: str
    outcome: str | None = None


class VendorEmailOut(UTCModel):
    site_id: int | None = None
    site_name: str | None = None
    from_address: str
    subject: str
    asks_to_confirm: bool
    received_at: datetime
    #: Links that reached the shop's site; None until its links were read.
    links_followed: int | None = None
    #: The offer read from it, in words: "5% off, code X, until Oct 26".
    offer: str | None = None
    listings: list[EmailListingOut] = []


class ShopLinkStatusOut(BaseModel):
    """Whether a shop's marketing email has been followed onto its site."""

    site_id: int
    site_name: str
    #: "followed", "unresolved" (mail read, no link reached the shop), or
    #: "waiting" (no newsletter read yet).
    state: str
    emails: int
    followed: int
    services: list[str]


class InboxStateOut(BaseModel):
    settings: InboxSettingsOut
    #: Whether config.yaml has an account to sign in with at all.
    configured: bool
    #: A check is running now; the page polls until it is not.
    checking: bool = False
    #: Which mailbox is read, for the page to say so. No password, ever.
    account: str
    interval_choices: list[int]
    recent: list[VendorEmailOut]
    #: Every shop with a mailing list, and whether its mail has been followed.
    shops: list[ShopLinkStatusOut] = []


class CostPreferenceOut(BaseModel):
    """What a reader pays on top of a listing, for the delivered price."""

    #: The lowest fee among the reader's FFL dealers; set there, not here.
    ffl_transfer_fee: float | None = None
    #: Holds a C&R license, so a C&R-eligible gun comes with no transfer fee.
    #: The wishlist reads it; the delivered price on a listing does not, since
    #: it is shown before anybody has said which guns they mean to buy.
    has_cr_license: bool = False


class CostPreferenceIn(BaseModel):
    #: Left out, it is left as it was. The transfer fee is no longer set here
    #: but on the reader's FFL dealers, and a fee sent by an older client is
    #: ignored.
    has_cr_license: bool | None = None


class FflDealerIn(BaseModel):
    """A dealer as the reader types it in."""

    name: str = Field(min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    url: WebAddress = None
    transfer_fee: float = Field(ge=0, le=1000)

    @field_validator("name", "address", mode="before")
    @classmethod
    def _trimmed(cls, value: object) -> object:
        return _trimmed(value)

    @field_validator("address")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return value or None


class FflDealerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str | None = None
    url: str | None = None
    transfer_fee: float
    #: The cheapest, whose fee every delivered price uses.
    lowest: bool = False


# ---------------------------------------------------------------------------
# The collection
# ---------------------------------------------------------------------------
CollectionGrade = Literal["like_new", "excellent", "very_good", "good", "fair", "poor"]


class CollectionItemIn(BaseModel):
    """A gun somebody owns. Only the title is required; see CollectionItem."""

    title: str = Field(min_length=1, max_length=200)
    #: The armory model, chosen by the owner. Omitted, it is matched from the
    #: title the way a listing is.
    firearm_model_id: int | None = None
    caliber: str | None = Field(default=None, max_length=64)
    manufacturer: str | None = Field(default=None, max_length=128)
    condition_grade: CollectionGrade | None = None
    acquired_on: date | None = None
    paid: float | None = Field(default=None, ge=0, le=10_000_000)
    acquired_from: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=4000)


class CollectionItemUpdate(BaseModel):
    """Every field optional; a field sent as null is cleared."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    caliber: str | None = Field(default=None, max_length=64)
    manufacturer: str | None = Field(default=None, max_length=128)
    condition_grade: CollectionGrade | None = None
    acquired_on: date | None = None
    paid: float | None = Field(default=None, ge=0, le=10_000_000)
    acquired_from: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=4000)
    #: "That is not the right model": clears the match and keeps it cleared.
    #: False lets the title be matched again.
    model_declined: bool | None = None
    #: The owner choosing the model outright. Null clears it, as declining does.
    firearm_model_id: int | None = None


class CollectionValuationOut(BaseModel):
    estimate: float
    #: "left" (what the model was asking when it left the shelf) or "shelf"
    #: (what it is asking now).
    basis: str
    like_for_like: bool
    shelf: MarketBandOut | None = None
    departed: MarketBandOut | None = None


class CollectionItemOut(UTCModel):
    id: int
    title: str
    firearm_model_id: int | None = None
    model: str | None = None
    model_declined: bool = False
    caliber: str | None = None
    manufacturer: str | None = None
    condition_grade: str | None = None
    condition_grade_label: str | None = None
    acquired_on: date | None = None
    paid: float | None = None
    acquired_from: str | None = None
    item_id: int | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    valuation: CollectionValuationOut | None = None


class CollectionTotalsOut(BaseModel):
    count: int
    paid: float
    paid_count: int
    value: float
    valued_count: int
    compared_count: int
    compared_paid: float
    compared_value: float


class CollectionOut(BaseModel):
    items: list[CollectionItemOut]
    totals: CollectionTotalsOut
    #: The collection's worth at each weekly snapshot, oldest first.
    history: list["CollectionHistoryPoint"] = Field(default_factory=list)


class ComparableOut(UTCModel):
    """One listing behind a collection row's value."""

    item_id: int
    title: str
    site_name: str | None = None
    price: float | None = None
    currency: str = "USD"
    condition_grade_label: str | None = None
    #: When it left the shelf, and whether the shop marked it sold rather than
    #: taking it down. Absent for a listing still for sale.
    left_at: datetime | None = None
    marked_sold: bool = False


class ComparablesOut(BaseModel):
    """The listings a collection row is valued against, chosen as the value was."""

    model: str | None = None
    #: The condition both lists were narrowed to, or None for the whole model.
    grade_label: str | None = None
    valuation: CollectionValuationOut | None = None
    departed: list[ComparableOut] = Field(default_factory=list)
    shelf: list[ComparableOut] = Field(default_factory=list)
    #: The cap on each list; a longer list is summarized by its band.
    limit: int = 50


class ModelChoiceOut(BaseModel):
    """An armory model somebody can say their gun is."""

    id: int
    name: str
    kind: str | None = None
    country: str | None = None


class CollectionHistoryPoint(BaseModel):
    """The collection's worth on one snapshot day."""

    day: date
    value: float
    #: How many of the guns the market could price that day.
    guns: int


class AccessoryOfferOut(BaseModel):
    """A magazine or speedloader its store says fits an owned gun.
    See services/fitting.py."""

    source: str
    kind: str
    title: str
    url: str
    price: float | None = None
    in_stock: bool = True
    image_url: str | None = None


class ShopLinkOut(BaseModel):
    store: str
    url: str


class ShopShelfOut(BaseModel):
    """One kind of accessory for an owned gun, and the stores' own searches for
    it. See services/shoplinks.py."""

    label: str
    query: str
    links: list[ShopLinkOut] = Field(default_factory=list)


class FitsOut(BaseModel):
    """What is for sale that fits one owned gun. See services/foryourguns.py."""

    row_id: int
    title: str
    model: str | None = None
    calibers: list[str] = Field(default_factory=list)
    ammo: list[ItemOut] = Field(default_factory=list)
    ammo_total: int = 0
    accessories: list[ItemOut] = Field(default_factory=list)
    accessories_total: int = 0
    #: Links to the stores' own search for what this gun takes, shelf by shelf.
    shop_links: list[ShopShelfOut] = Field(default_factory=list)
    #: Magazines and speedloaders whose stores say they fit this gun.
    offers: list[AccessoryOfferOut] = Field(default_factory=list)
    offers_total: int = 0


class HabitOut(BaseModel):
    """How a shop cuts prices. See services/scorecards.py."""

    drops: int
    median_day: float
    median_pct: float
    share: float


class ScorecardOut(BaseModel):
    site_id: int
    name: str
    slug: str
    guns_for_sale: int
    new_this_week: int
    arrivals_by_weekday: list[int]
    busiest_day: str | None = None
    price_vs_market: float | None = None
    compared: int = 0
    sell_days: float | None = None
    sold_measured: int = 0
    left_last_30_days: int = 0
    habit: HabitOut | None = None


class ListingHabitOut(HabitOut):
    """A shop's habit, shown on one of its listings with how long it has been up."""

    site_name: str | None = None
    listed_days: int | None = None


class NameChoiceOut(BaseModel):
    """A caliber or a maker, as the armory spells it."""

    name: str
    country: str | None = None


# ---------------------------------------------------------------------------
# The wishlist
# ---------------------------------------------------------------------------
class WishlistLineOut(UTCModel):
    """One wished-for listing, priced to the door and set against its worth."""

    #: The listing itself, as the browse page sends it.
    item: ItemOut
    added_at: datetime
    #: Still for sale; a line that is not stays listed but out of the totals.
    for_sale: bool
    price: float | None = None
    shipping: float | None = None
    shipping_note: str | None = None
    #: eligible, not_eligible or unknown; null for anything not a firearm.
    curio: str | None = None
    fee: float | None = None
    fee_waived: bool = False
    fee_missing: bool = False
    total: float | None = None
    complete: bool = False
    valuation: CollectionValuationOut | None = None
    profit: float | None = None
    #: The asking price when it was added, and how far it has moved since.
    price_when_added: float | None = None
    since_added: float | None = None


class WishlistTotalsOut(BaseModel):
    count: int
    for_sale: int
    cost: float
    cost_complete: bool
    unpriced: int
    value: float
    valued: int
    compared: int
    compared_cost: float
    compared_value: float
    profit: float


class WishlistOut(BaseModel):
    lines: list[WishlistLineOut]
    totals: WishlistTotalsOut
    ffl_transfer_fee: float | None = None
    #: The dealer that fee is from: the cheapest of the reader's.
    ffl_dealer: str | None = None
    has_cr_license: bool = False
    wishlist_alerts: bool = False
    budget: float | None = None


class WishlistSettingsIn(BaseModel):
    """Either or both. A field left out is left as it was; a budget sent as
    null is cleared."""

    alerts: bool | None = None
    budget: float | None = Field(default=None, ge=0, le=10_000_000)


class BulletWeightOut(BaseModel):
    """One weight of bullet a cartridge is loaded with, and its cheapest prices."""

    model_config = ConfigDict(from_attributes=True)

    grains: float
    source: str
    #: Dollars per round of the cheapest factory box at this weight.
    factory_cpr: float | None = None
    #: Dollars per projectile of the cheapest box of bullets at this weight.
    projectile_cost: float | None = None


class AmmunitionOut(UTCModel):
    """Everything known about what it costs to shoot a caliber.

    The Ammunition information panel, on the Armory page and on a listing.
    Each figure carries its source and date; None is "not known", which the
    panel says rather than leaving a blank.
    """

    caliber_id: int
    caliber: str
    wikipedia_url: str | None = None
    bullet_diameter_in: float | None = None
    bullet_weights: list[BulletWeightOut] = Field(default_factory=list)
    #: Dollars per round: the average of each weight's cheapest box.
    factory_cpr: float | None = None
    #: "ammo-com" or "milsurp-munitions".
    factory_source: str | None = None
    factory_url: str | None = None
    factory_checked_at: datetime | None = None
    lee_dies: bool | None = None
    lee_url: str | None = None
    lee_checked_at: datetime | None = None
    projectile_cost: float | None = None
    projectile_url: str | None = None
    projectile_checked_at: datetime | None = None
    #: Reloading one round (app.services.reloading). The primer the cartridge
    #: takes, and whether it came from its article or was set by hand.
    primer_size: str | None = None
    primer_magnum: bool | None = None
    primer_source: str | None = None
    #: The load typed by hand: a powder, its charge, the bullet it is for.
    powder_name: str | None = None
    powder_charge_gr: float | None = None
    powder_bullet_gr: float | None = None
    #: Dollars per round for each part, linked to where it was priced.
    brass_cost: float | None = None
    brass_url: str | None = None
    brass_checked_at: datetime | None = None
    primer_cost: float | None = None
    primer_url: str | None = None
    powder_cost: float | None = None
    powder_url: str | None = None
    #: The powder's price per pound, and whether Graf & Sons has it now.
    powder_per_pound: float | None = None
    powder_in_stock: bool | None = None
    #: The bullet the load is for, or the average bullet; and the four summed,
    #: None until all four are known.
    bullet_cost: float | None = None
    reload_cost: float | None = None


class PowderOut(BaseModel):
    """A powder Graf & Sons sells, or has: the reloading load's dropdown."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    #: Dollars per pound, the cheapest way it is sold.
    unit_price: float | None = None
    url: str | None = None
    in_stock: bool = True


class AmmoSettingsOut(UTCModel):
    """How often the caliber data is refreshed, and how the last refresh went."""

    model_config = ConfigDict(from_attributes=True)

    refresh_days: int
    #: The frequencies offered, days to label: daily, weekly, every 2 weeks.
    choices: dict[int, str] = Field(default_factory=dict)
    requested_at: datetime | None = None
    #: "wikipedia,reloading,prices", or some of them.
    requested_parts: str | None = None
    last_run_at: datetime | None = None
    last_parts: str | None = None
    last_full_at: datetime | None = None
    last_status: str | None = None
    last_error: str | None = None
    last_summary: str | None = None
    last_seconds: float | None = None
    #: Set while a refresh is running, with what it is on now.
    started_at: datetime | None = None
    progress: str | None = None


class ManufacturerJobOut(UTCModel):
    """One read of the manufacturers' own sites: "variants" or "pages"."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    requested_at: datetime | None = None
    last_run_at: datetime | None = None
    #: "ok", "warning" (finished, but some of it could not be read), "failed"
    #: or "interrupted" (the service restarted under it).
    last_status: str | None = None
    last_summary: str | None = None
    last_seconds: float | None = None
    #: Set while it runs (2026-10-16), with what it is on now.
    started_at: datetime | None = None
    progress: str | None = None


class AmmoSettingsUpdate(BaseModel):
    refresh_days: int


class AmmoRefreshIn(BaseModel):
    """Which parts of the caliber data to refresh; none named is all of them."""

    parts: list[str] = Field(default_factory=list, max_length=3)
