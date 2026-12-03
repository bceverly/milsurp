/**
 * Inventory browser: keyword search, faceted filters, and a responsive grid.
 *
 * Filter state lives in the URL query string rather than component state, so a
 * filtered view can be bookmarked, shared, and survives the back button.
 */
import {
  Fragment,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { Link, useLocation, useNavigationType } from "react-router-dom";
import { api } from "../api.js";
import { useDebounced, useOptimisticSearchParams, useTitle } from "../hooks.js";
import PriceRange from "../components/PriceRange.jsx";
import BarrelFilter, { barrelText } from "../components/BarrelFilter.jsx";
import CapacityFilter, { capacityText } from "../components/CapacityFilter.jsx";
import YearMadeFilter, { yearMadeText } from "../components/YearMadeFilter.jsx";
import { formatMoney, formatRelative, timeTitle } from "../format.js";
import AuthImage from "../components/AuthImage.jsx";
import WishButton from "../components/WishButton.jsx";
import {
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Filter as FilterIcon,
  Grid as GridIcon,
  List as ListIcon,
  Search as SearchIcon,
  Sparkle,
  TrendDown,
  X,
} from "../components/Icons.jsx";

/**
 * "Save this search" — a name, and the filters currently in the URL.
 *
 * The query it saves is the URL's, minus paging: `page` and `per_page` say how
 * much is shown at a time, not which listings match, so two searches that
 * differ only in those are one search. The API canonicalizes and validates
 * what arrives here, so this does not have to.
 */
function SaveSearch({ params }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  // Off by default: a saved search is a question, and turning it into an
  // interruption is a choice worth making on purpose.
  const [alert, setAlert] = useState(false);
  const [state, setState] = useState(null);
  const [busy, setBusy] = useState(false);

  const query = useMemo(() => {
    const next = new URLSearchParams(params);
    for (const drop of ["page", "per_page", "view"]) next.delete(drop);
    return next.toString();
  }, [params]);

  async function save(event) {
    event.preventDefault();
    if (!name.trim() || busy) return;
    setBusy(true);
    setState(null);
    try {
      await api.createSavedSearch({ name: name.trim(), query, alert_instantly: alert });
      setState({ ok: true, message: `Saved as “${name.trim()}”.` });
      setName("");
      setOpen(false);
    } catch (error) {
      setState({ ok: false, message: error.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="save-search">
      <button
        type="button"
        className="btn btn--secondary"
        onClick={() => {
          setOpen((was) => !was);
          setState(null);
        }}
        aria-expanded={open}
      >
        <Bookmark size={15} /> Save this search
      </button>

      {open && (
        <form className="save-search__form" onSubmit={save}>
          <label className="visually-hidden" htmlFor="save-search-name">
            Name for this search
          </label>
          <input
            id="save-search-name"
            className="input"
            placeholder="Mosins under $400"
            value={name}
            maxLength={80}
            autoFocus
            onChange={(event) => setName(event.target.value)}
          />
          <label className="save-search__alert">
            <input
              type="checkbox"
              checked={alert}
              onChange={(event) => setAlert(event.target.checked)}
            />
            Alert me the moment a new one appears
          </label>
          <button
            type="submit"
            className="btn btn--primary"
            disabled={!name.trim() || busy}
          >
            {busy ? "Saving…" : "Save"}
          </button>
        </form>
      )}

      {state && (
        <p
          className={state.ok ? "alert alert--success" : "alert alert--error"}
          role="status"
        >
          {state.message}
          {state.ok && (
            <>
              {" "}
              <Link to="/saved-searches">Manage saved searches</Link>
            </>
          )}
        </p>
      )}
    </div>
  );
}

//: The orders somebody reaches for: cheapest first, the default everywhere a
//: list of listings is sorted, then what is new and what just got cheaper.
//: Oldest and alphabetical are for finding one listing again, and sit at the
//: end.
const SORTS = [
  { value: "price_asc", label: "Price: low to high" },
  { value: "price_desc", label: "Price: high to low" },
  { value: "newest", label: "Newest first" },
  { value: "price_drop", label: "Recently reduced" },
  { value: "oldest", label: "Oldest first" },
  { value: "title", label: "Title A–Z" },
];

const AVAILABILITY = [
  { value: "available", label: "Available" },
  { value: "sold", label: "Sold" },
  { value: "delisted", label: "De-listed" },
  //: Either of the two above, having been seen for sale first: what the
  //: Market and the collection call "left the shelf", and where a valuation's
  //: link lands.
  { value: "left", label: "Sold or taken down" },
  { value: "all", label: "Everything" },
];

//: One at a time. These read as a single question — "what am I looking for?" —
//: and a set of checkboxes invited the answer "rifles and handguns and parts",
//: which is the same as asking nothing.
//: Guns first, then what is nearly a gun, then everything else -- the order
//: Hot deals uses for the same three gun buckets.
const KINDS = [
  { value: "", label: "Anything" },
  { value: "rifle", label: "Rifles" },
  { value: "pistol", label: "Handguns" },
  //: Compact and subcompact pistols and small revolvers in a carry cartridge.
  //: Taken out of Handguns and Police surplus, so a traded-in Glock 19 is
  //: counted once, here. See app/services/carry.py.
  { value: "concealed_carry", label: "Concealed carry" },
  //: Percussion and flintlock guns, originals and reproductions. Outranks the
  //: other gun Types, so each is counted once. See app/services/blackpowder.py.
  { value: "black_powder", label: "Black powder" },
  //: Suppressors and silencers, not the parts that go on one -- those stay
  //: under Other. Never a gun, so nothing to rank. See app/services/suppressors.py.
  { value: "suppressor", label: "Suppressors" },
  //: Its own Type rather than scattered through Rifles and Handguns. A
  //: department trade-in is a different thing to be looking for, and the
  //: vendors sell them as their own named sections, so the catalog can say so.
  { value: "police_surplus", label: "Police surplus" },
  { value: "parts_kit", label: "Parts kits" },
  { value: "bayonet", label: "Bayonets" },
  { value: "other", label: "Other parts & accessories" },
];

//: Price reduced sits under Availability because that is the question it
//: answers — what state is this listing in — rather than what kind of thing it
//: is. It is a radio for the same reason the rest of that group is.
const PRICE_STATE = [
  { value: "", label: "Any price" },
  { value: "true", label: "Price reduced" },
];

const PER_PAGE_CHOICES = [24, 48, 96, 192];
const DEFAULT_PER_PAGE = 48;

const VIEWS = [
  { value: "grid", label: "Cards" },
  { value: "list", label: "List" },
];

/** Multi-select facets, keyed by the query parameter the API expects.
 *
 *  Ordered the way somebody narrows a search out loud: what kind of thing,
 *  then whose, then which of their models, then the cartridge. Site and
 *  country are the coarse ones and sit at the bottom, where they are a second
 *  thought rather than the first thing in the way.
 */
const FACETS = [
  // First, and ahead of Form for once. Three values, and for a collector
  // working to their own C&R license it is not one filter among several —
  // it is the question of whether a listing is reachable at all. "Not known"
  // is offered alongside the other two on purpose: a third of the catalog
  // says nothing either way, and hiding those would quietly answer a legal
  // question this application is in no position to answer.
  { param: "curio", facet: "curio", title: "C&R" },
  // Beside it, for the other question about what a collector may buy and how
  // it ships: made in 1898 or earlier. "Not known" is offered for the reason
  // it is under C&R (app/services/antique.py).
  { param: "antique", facet: "antique", title: "Antique" },
  // Then, because it is the coarsest cut and the shortest list: a dozen
  // values against several hundred makers. The five Type buttons cannot
  // express it — a flintlock pistol and a percussion revolver are both
  // "Handguns" up there — so this is where a search that starts "show me the
  // revolvers" begins.
  { param: "form", facet: "forms", title: "Form" },
  { param: "manufacturer", facet: "manufacturers", title: "Manufacturer" },
  // Backed by a fact somebody vouched for in the armory, rather than a string
  // a vendor happened to type — which is why it filters by id.
  { param: "model", facet: "models", title: "Model" },
  { param: "caliber", facet: "calibers", title: "Caliber" },
  // A handgun's frame size: Full size, Compact ... or a revolver's K-frame.
  // As the listing states it, or its model's (2026-10-16).
  { param: "frame", facet: "frames", title: "Frame size" },
  // Then the things that decide what a particular gun is worth rather than
  // which gun it is: the vendor's own word for its condition, and the three
  // details a collector checks first. Both come from the listing's prose,
  // and the listing page quotes the words each was read from.
  { param: "grade", facet: "grades", title: "Condition" },
  { param: "trait", facet: "traits", title: "Collector details" },
  { param: "site_id", facet: "sites", title: "Site" },
  { param: "country", facet: "countries", title: "Country" },
];

/** Category, retired from the rail.
 *
 *  It is the vendor's own section name, which means it answers "where on their
 *  site was this?" rather than anything about the gun — and with 28 vendors it
 *  had grown to a list of near-duplicates ("Rifles", "Military Longarms",
 *  "Curio & Relic") that says less than Form or Caliber does.
 *
 *  The parameter still works: the API accepts it, a saved search may carry it,
 *  and a link with `?category=` still filters. It is kept in the chip list so
 *  such a filter stays visible and removable rather than narrowing the results
 *  from somewhere nobody can see.
 */
const RETIRED_FACETS = [{ param: "category", facet: "categories", title: "Category" }];

/** A facet that remembers whether you closed it.
 *
 *  Availability and Type were written as `<details open>` with the attribute
 *  hard-coded, which makes React the owner of it: closing one is a DOM change
 *  React does not know about, and the next render can put it back. Holding the
 *  state here means a collapse sticks, and the rail can be shortened to the
 *  two or three filters somebody is actually using.
 *
 *  Folded by default, like every other facet, which open only when something
 *  in them is chosen. A rail of eight facets all standing open is a page of
 *  scrolling before the first listing.
 */
function Collapsible({ title, defaultOpen = false, children }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <details
      className="facet"
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="facet__summary">{title}</summary>
      <div className="facet__options">{children}</div>
    </details>
  );
}

//: Below this a facet is short enough to read, and a search box in front of it
//: is furniture. Above it, "Show all 40" is a wall of names.
const FACET_SEARCH_FROM = 8;

/** The parameter that removes a facet's values rather than choosing them:
 *  `not_caliber` is everything but the calibers ticked. See EXCLUDABLE in
 *  app/services/search.py. */
const removing = (param) => `not_${param}`;

function FacetGroup({ title, options, selected, removed = [], onToggle, onModeChange }) {
  const [expanded, setExpanded] = useState(false);
  const [needle, setNeedle] = useState("");
  // Removing is the facet's mode while anything is removed, and can be
  // switched on before anything is ticked -- which is how it starts.
  const [removeMode, setRemoveMode] = useState(removed.length > 0);
  useEffect(() => {
    if (removed.length > 0) setRemoveMode(true);
  }, [removed.length]);
  if (!options?.length) return null;
  const ticked = removeMode ? removed : selected;

  // Filtering happens here rather than on the server: the facet list is
  // already in hand, and a round trip per keystroke to narrow a list of forty
  // names would be slower than reading them.
  const term = needle.trim().toLowerCase();
  const matching = term
    ? options.filter((option) =>
        `${option.label || ""} ${option.value}`.toLowerCase().includes(term),
      )
    : options;

  // Show the top eight; the long tail is behind "Show all" so the rail stays
  // scannable when a facet has fifty values. A search shows everything it
  // matched -- hiding results behind "Show all" is the opposite of what
  // somebody typing a name wants.
  const visible = expanded || term ? matching : matching.slice(0, 8);
  const searchable = options.length >= FACET_SEARCH_FROM;

  return (
    <details
      className={`facet${removeMode ? " facet--removing" : ""}`}
      open={selected.length > 0 || removed.length > 0}
    >
      <summary className="facet__summary">
        {title}
        {ticked.length > 0 && (
          <span className={`facet__count${removeMode ? " facet__count--removing" : ""}`}>
            {removeMode ? `−${ticked.length}` : ticked.length}
          </span>
        )}
      </summary>
      <div className="facet__options">
        {/* Everything BUT what is ticked, asked for on 2026-10-11 to take a
            pile of one cheap gun off the page. Switching moves whatever is
            ticked across, so a choice becomes a removal and back. */}
        <label className="facet__remove">
          <input
            type="checkbox"
            checked={removeMode}
            onChange={(event) => {
              setRemoveMode(event.target.checked);
              onModeChange(event.target.checked);
            }}
          />
          <span className="facet__option-label">Remove from Filter</span>
        </label>
        {searchable && (
          <input
            type="search"
            className="input facet__search"
            placeholder={`Search ${title.toLowerCase()}…`}
            aria-label={`Search ${title}`}
            value={needle}
            onChange={(event) => setNeedle(event.target.value)}
          />
        )}
        {term && matching.length === 0 && (
          <p className="facet__empty">Nothing matches “{needle.trim()}”.</p>
        )}
        {visible.map((option, index) => (
          <Fragment key={option.value}>
            {/* A heading over each question, where one facet asks several:
              import marks, numbers and finish are three pairs, and a flat
              list of six reads as six unrelated choices. */}
            {option.group && option.group !== visible[index - 1]?.group && (
              <span className="facet__group">{option.group}</span>
            )}
            <label className="facet__option">
              <input
                type="checkbox"
                className={removeMode ? "facet__check--remove" : undefined}
                checked={ticked.includes(option.value)}
                onChange={() => onToggle(option.value, removeMode)}
              />
              <span className="facet__option-label" title={option.label || option.value}>
                {option.label || option.value}
              </span>
              <span className="facet__option-count">{option.count}</span>
            </label>
          </Fragment>
        ))}
        {!term && matching.length > 8 && (
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={() => setExpanded((value) => !value)}
          >
            {expanded ? "Show fewer" : `Show all ${matching.length}`}
          </button>
        )}
      </div>
    </details>
  );
}

/*
 * Coming back to the list where you left it (2026-12-03).
 *
 * Back from a listing used to land at the top, because the list was fetched
 * again: for a moment the page was nearly empty, so the browser had nowhere
 * to put you. Two things fix it. The last few results are kept in memory, so
 * coming back draws the same list at once; it is still fetched again quietly,
 * so a price or a wishlist change shows up. And the scroll position is saved
 * for each history entry, so Back (or a reload) puts you where you were.
 * Thumbnails hold a fixed 4:3 box, so the page is its full height before the
 * pictures arrive.
 */
const RESULTS_KEPT = 8;
const keptResults = new Map();

function keepResult(key, result) {
  keptResults.delete(key);
  keptResults.set(key, result);
  while (keptResults.size > RESULTS_KEPT) {
    keptResults.delete(keptResults.keys().next().value);
  }
}

const scrollKey = (entry) => `browse-scroll:${entry}`;

// Whether the list has been shown in this document yet. Every fresh page load
// is history entry "default" and arrives as a POP, so without this a bookmark,
// or the site opened again in the same tab, jumped to wherever the last visit
// had scrolled. A fresh load restores nothing; a reload or Back into the page
// does, and so does every return to the list within it.
let shownInThisDocument = false;

function arrivedByHistory() {
  if (shownInThisDocument) return true;
  const [load] = window.performance?.getEntriesByType?.("navigation") ?? [];
  return load?.type === "reload" || load?.type === "back_forward";
}

function savedScroll(entry) {
  try {
    const saved = Number(window.sessionStorage.getItem(scrollKey(entry)));
    return Number.isFinite(saved) && saved > 0 ? saved : null;
  } catch {
    return null;
  }
}

function saveScroll(entry, top) {
  try {
    window.sessionStorage.setItem(scrollKey(entry), String(Math.round(top)));
  } catch {
    // Private browsing can refuse storage; coming back at the top is the old
    // behavior, not a failure.
  }
}

function ItemCard({ item }) {
  const dropped = item.price_drop > 0;
  // "New" is scoped to the last 72 hours, which is roughly a scan cycle or two
  // across sites and keeps the badge meaningful rather than permanent.
  const isNew =
    item.first_seen_at &&
    Date.now() - new Date(item.first_seen_at).getTime() < 72 * 3600 * 1000;

  return (
    <div className="item-tile">
      <Link to={`/items/${item.id}`} className="item-card">
        <div className="item-card__media">
          <AuthImage src={item.thumbnail_url} alt={item.title} loading="lazy" />
          <div className="item-card__badges">
            {isNew && (
              <span className="chip chip--info">
                <Sparkle size={12} />
                New
              </span>
            )}
            {dropped && (
              <span className="chip chip--success">
                <TrendDown size={12} />
                Reduced
              </span>
            )}
            {item.is_sold && <span className="chip chip--danger">Sold</span>}
            {!item.is_active && <span className="chip chip--neutral">De-listed</span>}
          </div>
        </div>

        <div className="item-card__body">
          <div className="item-card__title">{item.title}</div>
          <div className="item-card__meta">
            {item.caliber && <span>{item.caliber}</span>}
            {item.country && <span>· {item.country}</span>}
          </div>
          <div className="item-card__foot">
            <span
              className={`item-card__price ${dropped ? "item-card__price--drop" : ""}`}
            >
              {formatMoney(item.current_price, item.currency, item.unpriced_label)}
            </span>
            {dropped && (
              <span className="item-card__was">
                {formatMoney(item.previous_price, item.currency)}
              </span>
            )}
          </div>
          <Delivered item={item} className="item-card__delivered" />
          <div className="item-card__meta">
            <span title={timeTitle(item.first_seen_at)}>
              {item.site_name} · {formatRelative(item.first_seen_at)}
            </span>
          </div>
        </div>
      </Link>
      <WishButton item={item} className="item-tile__wish" />
    </div>
  );
}

/**
 * What it costs at the reader's dealer, in a few words.
 *
 * "From" when a part is missing -- shipping the shop does not state, or a
 * transfer fee the reader has not set -- because then it is a floor. The
 * listing page shows the parts; a card has room for the sum.
 */
function Delivered({ item, className }) {
  if (item.delivered_price == null) return null;
  return (
    <div className={className}>
      {item.delivered_complete ? "" : "from "}
      {formatMoney(item.delivered_price, item.currency)} delivered
    </div>
  );
}

/**
 * One listing as a row, with enough of the description to tell it apart.
 *
 * The card grid answers "what is there?" and this answers "which one is it?".
 * A wall of near-identical Mosin-Nagants is exactly where the photograph stops
 * helping and the first two lines of the dealer's prose start.
 */
function ItemRow({ item }) {
  const dropped = item.price_drop > 0;
  // Already truncated on the server, on a word boundary: a page of 192 of these
  // should not carry 192 full descriptions to render two lines each.
  const blurb = item.blurb;

  return (
    <div className="item-tile item-tile--row">
      <Link to={`/items/${item.id}`} className="item-row">
        <div className="item-row__media">
          <AuthImage src={item.thumbnail_url} alt={item.title} loading="lazy" />
        </div>

        <div className="item-row__body">
          <div className="item-row__head">
            <span className="item-row__title">{item.title}</span>
            <span className={`item-row__price ${dropped ? "item-row__price--drop" : ""}`}>
              {formatMoney(item.current_price, item.currency, item.unpriced_label)}
              {dropped && (
                <span className="item-row__was">
                  {formatMoney(item.previous_price, item.currency)}
                </span>
              )}
              <Delivered item={item} className="item-row__delivered" />
            </span>
          </div>

          <div className="item-card__meta">
            {item.caliber && <span>{item.caliber}</span>}
            {item.manufacturer && <span>· {item.manufacturer}</span>}
            {item.country && <span>· {item.country}</span>}
            <span title={timeTitle(item.first_seen_at)}>
              · {item.site_name} · {formatRelative(item.first_seen_at)}
            </span>
          </div>

          {blurb && <p className="item-row__blurb">{blurb}</p>}

          <div className="item-row__badges">
            {dropped && (
              <span className="chip chip--success">
                <TrendDown size={12} />
                Reduced
              </span>
            )}
            {item.is_sold && <span className="chip chip--danger">Sold</span>}
            {!item.is_active && <span className="chip chip--neutral">De-listed</span>}
          </div>
        </div>
      </Link>
      <WishButton item={item} className="item-tile__wish" />
    </div>
  );
}

//: The "New or used" choices: what app.services.newness files a listing as.
const NEWNESS = [
  { value: "", label: "Either" },
  { value: "new", label: "New" },
  { value: "used", label: "Used" },
];

export default function Browse() {
  useTitle("Inventory");
  const [params, setParams] = useOptimisticSearchParams();

  /** The current filters as an export URL. See the buttons for why a link works. */
  const exportHref = useCallback(
    (format) => {
      const query = new URLSearchParams(params);
      for (const drop of ["page", "per_page", "view", "sort"]) query.delete(drop);
      query.set("format", format);
      return `/api/items/export?${query.toString()}`;
    },
    [params],
  );
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showFilters, setShowFilters] = useState(false);

  // The search box is local state so typing feels instant; the debounced value
  // is what actually reaches the URL and the API.
  const [searchText, setSearchText] = useState(params.get("search") || "");
  const debouncedSearch = useDebounced(searchText, 350);

  const page = Number(params.get("page") || 1);
  const sort = params.get("sort") || "price_asc";
  const availability = params.get("availability") || "available";
  const kind = params.get("kind") || "";
  // How many each Type would show. Counted by the API over every other filter
  // but not over the Type itself, so switching between them does not change
  // the numbers -- and so "Anything" is the sum of the ones below it.
  const kindCounts = useMemo(
    () => new Map((data?.facets?.kinds || []).map((k) => [k.value, k.count])),
    [data],
  );
  const priceState = params.get("price_drops_only") === "true" ? "true" : "";
  const minPrice = params.get("min_price") ? Number(params.get("min_price")) : null;
  const maxPrice = params.get("max_price") ? Number(params.get("max_price")) : null;
  const barrelMin = params.get("barrel_min") ? Number(params.get("barrel_min")) : null;
  const barrelMax = params.get("barrel_max") ? Number(params.get("barrel_max")) : null;
  const threaded = params.get("threaded") || null;
  const newness = NEWNESS.some((o) => o.value === params.get("newness"))
    ? params.get("newness")
    : "";
  const capacityMin = params.get("capacity_min")
    ? Number(params.get("capacity_min"))
    : null;
  const capacityMax = params.get("capacity_max")
    ? Number(params.get("capacity_max"))
    : null;
  const madeMin = params.get("made_min") ? Number(params.get("made_min")) : null;
  const madeMax = params.get("made_max") ? Number(params.get("made_max")) : null;
  const perPage = PER_PAGE_CHOICES.includes(Number(params.get("per_page")))
    ? Number(params.get("per_page"))
    : DEFAULT_PER_PAGE;
  const view = params.get("view") === "list" ? "list" : "grid";

  useEffect(() => {
    const current = params.get("search") || "";
    if (debouncedSearch === current) return;
    const next = new URLSearchParams(params);
    if (debouncedSearch) next.set("search", debouncedSearch);
    else next.delete("search");
    next.delete("page");
    setParams(next, { replace: true });
  }, [debouncedSearch, params, setParams]);

  const query = useMemo(() => {
    const built = {
      page,
      per_page: perPage,
      sort,
      availability,
      search: params.get("search") || undefined,
      price_drops_only: priceState === "true",
      kind: kind ? [kind] : [],
    };
    // Arrives on the link from a collection's valuation; see the chip below.
    if (params.get("guns_only") === "true") built.guns_only = true;
    // Omitted rather than sent as null: `qs` drops an empty value, and a
    // min_price of 0 is a real bound somebody may have typed.
    if (minPrice !== null) built.min_price = minPrice;
    if (maxPrice !== null) built.max_price = maxPrice;
    if (barrelMin !== null) built.barrel_min = barrelMin;
    if (barrelMax !== null) built.barrel_max = barrelMax;
    if (threaded) built.threaded = threaded;
    if (newness) built.newness = newness;
    if (capacityMin !== null) built.capacity_min = capacityMin;
    if (capacityMax !== null) built.capacity_max = capacityMax;
    if (madeMin !== null) built.made_min = madeMin;
    if (madeMax !== null) built.made_max = madeMax;
    for (const { param } of FACETS) {
      const values = params.getAll(param);
      if (values.length) built[param] = values;
      const removed = params.getAll(removing(param));
      if (removed.length) built[removing(param)] = removed;
    }
    return built;
  }, [
    params,
    page,
    sort,
    availability,
    kind,
    priceState,
    perPage,
    minPrice,
    maxPrice,
    barrelMin,
    barrelMax,
    threaded,
    newness,
    capacityMin,
    capacityMax,
    madeMin,
    madeMax,
  ]);

  const queryKey = useMemo(() => JSON.stringify(query), [query]);

  // A list already seen is drawn before the first paint, so coming back shows
  // it at once rather than an empty page; see keptResults.
  useLayoutEffect(() => {
    const kept = keptResults.get(queryKey);
    if (kept) {
      setData(kept);
      setLoading(false);
    }
  }, [queryKey]);

  useEffect(() => {
    let canceled = false;
    // Quietly, when the list is already on screen: a loading row would push
    // the grid down under the reader.
    if (!keptResults.has(queryKey)) setLoading(true);
    setError(null);
    api
      .items(query)
      .then((result) => {
        keepResult(queryKey, result);
        if (!canceled) setData(result);
      })
      .catch((err) => {
        if (!canceled) setError(err.message);
      })
      .finally(() => {
        if (!canceled) setLoading(false);
      });
    return () => {
      canceled = true;
    };
  }, [query, queryKey]);

  // Where the reader is, saved for this history entry as they scroll, and put
  // back when they return to it with Back or a reload.
  const location = useLocation();
  const navigationType = useNavigationType();
  const restoreTo = useRef(
    navigationType === "POP" && arrivedByHistory() ? savedScroll(location.key) : null,
  );
  useEffect(() => {
    shownInThisDocument = true;
  }, []);
  // A layout effect, so the listener is gone in the same commit that swaps
  // the list for a listing. Left to a passive effect it outlived the swap: the
  // listing page is shorter, the browser clamped the scroll to 0, and that 0
  // was saved as where the reader had been (about one Back in three). The
  // address check is the second guard: nothing is saved once the list is no
  // longer the page on screen. (The address, not history.state: the entry a
  // page load creates carries no state, and that guard refused every save.)
  useLayoutEffect(() => {
    const entry = location.key;
    const here = location.pathname + location.search;
    let frame = 0;
    const onScroll = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        frame = 0;
        if (window.location.pathname + window.location.search !== here) return;
        saveScroll(entry, window.scrollY);
      });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [location.key, location.pathname, location.search]);
  useLayoutEffect(() => {
    if (restoreTo.current === null || !data) return;
    const top = restoreTo.current;
    restoreTo.current = null;
    window.scrollTo({ top });
  }, [data]);

  // For FILTER changes only. Narrowing the result set renumbers the pages, so
  // whatever page you were on no longer means anything and is dropped.
  const update = useCallback(
    (mutate) => {
      const next = new URLSearchParams(params);
      mutate(next);
      next.delete("page");
      setParams(next);
    },
    [params, setParams],
  );

  // Paging is the one change that must NOT clear the page, so it cannot go
  // through update(). Routing the pager through it set page=2 and then deleted
  // it on the very next line, which is why Next never advanced.
  const scrollOnArrival = useRef(false);
  const goToPage = useCallback(
    (target) => {
      const next = new URLSearchParams(params);
      // Page 1 is the default; keeping it out of the URL keeps links tidy and
      // makes "no page param" and "page=1" the same place.
      if (target <= 1) next.delete("page");
      else next.set("page", String(target));
      setParams(next);

      // You click Next from the bottom of the grid, so the new page has to be
      // shown from its top -- but only once it is there. Scrolling here, at
      // the click, showed the top of the page just read for as long as the
      // next one took to load, and then swapped it out from under the reader
      // (2026-11-17). The scroll waits for the arrival; see below.
      scrollOnArrival.current = true;
    },
    [params, setParams],
  );

  // The other half of goToPage. A layout effect so the scroll lands in the
  // same frame as the new rows: the reader never sees the bottom of the new
  // page, nor the top of the old one. Instant rather than smooth, because the
  // content is the thing that changed and a long page makes the scroll a wait.
  // A failed load scrolls too, up to the error that says so.
  useLayoutEffect(() => {
    if (loading || !scrollOnArrival.current) return;
    scrollOnArrival.current = false;
    window.scrollTo({ top: 0 });
  }, [loading, data]);

  const toggleMulti = useCallback(
    (param, value) => {
      update((next) => {
        const existing = next.getAll(param);
        next.delete(param);
        const kept = existing.includes(value)
          ? existing.filter((entry) => entry !== value)
          : [...existing, value];
        kept.forEach((entry) => next.append(param, entry));
      });
    },
    [update],
  );

  const activeChips = useMemo(() => {
    const chips = [];
    for (const { param, facet, title } of [...FACETS, ...RETIRED_FACETS]) {
      for (const value of params.getAll(param)) {
        const match = data?.facets?.[facet]?.find((o) => o.value === value);
        chips.push({
          key: `${param}:${value}`,
          label: `${title}: ${match?.label || value}`,
          clear: () => toggleMulti(param, value),
        });
      }
      // A removal reads as one, in red: "Not model: Rough Rider".
      for (const value of params.getAll(removing(param))) {
        const match = data?.facets?.[facet]?.find((o) => o.value === value);
        chips.push({
          key: `not_${param}:${value}`,
          label: `Not ${title.toLowerCase()}: ${match?.label || value}`,
          removal: true,
          clear: () => toggleMulti(removing(param), value),
        });
      }
    }
    if (kind) {
      chips.push({
        key: `kind:${kind}`,
        label: KINDS.find((k) => k.value === kind)?.label || kind,
        clear: () => update((next) => next.delete("kind")),
      });
    }
    if (params.get("price_drops_only") === "true") {
      chips.push({
        key: "drops",
        label: "Price reduced",
        clear: () => update((next) => next.delete("price_drops_only")),
      });
    }
    // Not in the rail -- it is how a valuation's comparables are chosen -- so
    // the chip is the only place it can be seen and taken off.
    if (params.get("guns_only") === "true") {
      chips.push({
        key: "guns_only",
        label: "Priced guns only",
        clear: () => update((next) => next.delete("guns_only")),
      });
    }
    // One chip for both bounds: they are one filter, and clearing half of a
    // range from the summary row is not something anybody means to do.
    if (minPrice !== null || maxPrice !== null) {
      const from = minPrice !== null ? formatMoney(minPrice) : "any";
      const to = maxPrice !== null ? formatMoney(maxPrice) : "any";
      chips.push({
        key: "price",
        label: `Price: ${from} – ${to}`,
        clear: () =>
          update((next) => {
            next.delete("min_price");
            next.delete("max_price");
          }),
      });
    }
    if (barrelMin !== null || barrelMax !== null) {
      chips.push({
        key: "barrel",
        label: `Barrel: ${barrelText(barrelMin, barrelMax)}"`,
        clear: () =>
          update((next) => {
            next.delete("barrel_min");
            next.delete("barrel_max");
          }),
      });
    }
    if (capacityMin !== null || capacityMax !== null) {
      chips.push({
        key: "capacity",
        label: `Capacity: ${capacityText(capacityMin, capacityMax)} rounds`,
        clear: () =>
          update((next) => {
            next.delete("capacity_min");
            next.delete("capacity_max");
          }),
      });
    }
    if (madeMin !== null || madeMax !== null) {
      chips.push({
        key: "made",
        label: `Made: ${yearMadeText(madeMin, madeMax)}`,
        clear: () =>
          update((next) => {
            next.delete("made_min");
            next.delete("made_max");
          }),
      });
    }
    if (newness) {
      chips.push({
        key: "newness",
        label: newness === "new" ? "New" : "Used",
        clear: () => update((next) => next.delete("newness")),
      });
    }
    if (threaded) {
      chips.push({
        key: "threaded",
        label: threaded === "yes" ? "Threaded barrel" : "Barrel not threaded",
        clear: () => update((next) => next.delete("threaded")),
      });
    }
    return chips;
    // `kind` is read off `params`, so it cannot change without params changing;
    // it is listed because the rule is right that the memo reads it.
  }, [
    params,
    kind,
    data,
    toggleMulti,
    update,
    minPrice,
    maxPrice,
    barrelMin,
    barrelMax,
    threaded,
    newness,
    capacityMin,
    capacityMax,
    madeMin,
    madeMax,
  ]);

  const clearAll = () => {
    setSearchText("");
    setParams(new URLSearchParams());
  };

  const totalPages = data?.pages || 1;

  return (
    <div className="browse">
      <div className="page-head">
        <div>
          <h1>Inventory</h1>
          <p>
            {loading && !data
              ? "Loading listings…"
              : `${(data?.total ?? 0).toLocaleString()} listing${
                  data?.total === 1 ? "" : "s"
                } match your filters`}
          </p>
        </div>
        <div className="page-head__actions">
          {/*
           * Plain links, and they only work because the session is a cookie
           * now: a bearer token in sessionStorage could not authenticate a
           * navigation, so a download had to be fetched as a blob and handed
           * back to the page. The browser attaches the cookie itself, and the
           * server's Content-Disposition does the rest.
           *
           * The paging and view parameters are dropped: an export is the whole
           * filtered set, so "page 2" is not a thing it can mean.
           */}
          <a className="btn btn--secondary" href={exportHref("csv")}>
            Export CSV
          </a>
          <a className="btn btn--ghost" href={exportHref("json")}>
            JSON
          </a>
        </div>
      </div>

      <div className="browse__toolbar">
        <div className="search">
          <SearchIcon size={17} className="search__icon" />
          <input
            className="input"
            type="search"
            placeholder="Search titles and descriptions…"
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            aria-label="Search listings"
          />
          {searchText && (
            <button
              className="search__clear"
              onClick={() => setSearchText("")}
              aria-label="Clear search"
            >
              <X size={15} />
            </button>
          )}
        </div>

        <select
          className="select"
          style={{ width: "auto", flex: "0 0 auto" }}
          value={sort}
          onChange={(event) => update((next) => next.set("sort", event.target.value))}
          aria-label="Sort listings"
        >
          {SORTS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>

        <select
          className="select"
          style={{ width: "auto", flex: "0 0 auto" }}
          value={perPage}
          onChange={(event) =>
            update((next) => {
              const chosen = Number(event.target.value);
              if (chosen === DEFAULT_PER_PAGE) next.delete("per_page");
              else next.set("per_page", String(chosen));
            })
          }
          aria-label="Listings per page"
        >
          {PER_PAGE_CHOICES.map((size) => (
            <option key={size} value={size}>
              {size} per page
            </option>
          ))}
        </select>

        <SaveSearch params={params} />

        <div className="view-switch" role="group" aria-label="Layout">
          {VIEWS.map((option) => (
            <button
              key={option.value}
              type="button"
              className={`view-switch__button ${
                view === option.value ? "view-switch__button--on" : ""
              }`}
              aria-pressed={view === option.value}
              onClick={() =>
                update((next) => {
                  if (option.value === "grid") next.delete("view");
                  else next.set("view", option.value);
                })
              }
            >
              {option.value === "grid" ? <GridIcon size={16} /> : <ListIcon size={16} />}
              <span className="view-switch__label">{option.label}</span>
            </button>
          ))}
        </div>

        <button
          className="btn btn--secondary filters__toggle"
          onClick={() => setShowFilters((value) => !value)}
          aria-expanded={showFilters}
        >
          <FilterIcon size={17} />
          Filters
          {activeChips.length > 0 && (
            <span className="chip chip--info">{activeChips.length}</span>
          )}
        </button>
      </div>

      {activeChips.length > 0 && (
        <div className="active-filters">
          {activeChips.map((chip) => (
            <span
              className={`active-filters__chip${chip.removal ? " active-filters__chip--removal" : ""}`}
              key={chip.key}
            >
              {chip.label}
              <button onClick={chip.clear} aria-label={`Remove ${chip.label}`}>
                <X size={13} />
              </button>
            </span>
          ))}
          <button className="btn btn--ghost btn--sm" onClick={clearAll}>
            Clear all
          </button>
        </div>
      )}

      <div className="browse__layout">
        <aside className="filters" hidden={!showFilters}>
          <Collapsible
            title="Availability"
            // Availability always has a value, so "chosen" here means a value
            // other than the default rather than any value at all.
            defaultOpen={availability !== "available" || priceState === "true"}
          >
            {AVAILABILITY.map((option) => (
              <label className="facet__option" key={option.value}>
                <input
                  type="radio"
                  name="availability"
                  checked={availability === option.value}
                  onChange={() =>
                    update((next) => next.set("availability", option.value))
                  }
                />
                <span className="facet__option-label">{option.label}</span>
              </label>
            ))}
            <hr className="facet__rule" />
            {PRICE_STATE.map((option) => (
              <label className="facet__option" key={option.value || "any"}>
                <input
                  type="radio"
                  name="price_state"
                  checked={priceState === option.value}
                  onChange={() =>
                    update((next) => {
                      if (option.value) next.set("price_drops_only", "true");
                      else next.delete("price_drops_only");
                    })
                  }
                />
                <span className="facet__option-label">{option.label}</span>
              </label>
            ))}
          </Collapsible>

          {data?.facets?.prices && (
            <Collapsible
              title="Price"
              defaultOpen={minPrice !== null || maxPrice !== null}
            >
              <PriceRange
                distribution={data.facets.prices}
                min={minPrice}
                max={maxPrice}
                onChange={({ min, max }) =>
                  update((next) => {
                    if (min === null || min === undefined) next.delete("min_price");
                    else next.set("min_price", String(min));
                    if (max === null || max === undefined) next.delete("max_price");
                    else next.set("max_price", String(max));
                  })
                }
              />
            </Collapsible>
          )}

          <Collapsible
            title="Barrel"
            defaultOpen={barrelMin !== null || barrelMax !== null || Boolean(threaded)}
          >
            <BarrelFilter
              min={barrelMin}
              max={barrelMax}
              threaded={threaded}
              onChange={(next) =>
                update((search) => {
                  if (next.min == null) search.delete("barrel_min");
                  else search.set("barrel_min", String(next.min));
                  if (next.max == null) search.delete("barrel_max");
                  else search.set("barrel_max", String(next.max));
                  if (next.threaded) search.set("threaded", next.threaded);
                  else search.delete("threaded");
                })
              }
            />
          </Collapsible>

          <Collapsible
            title="Capacity"
            defaultOpen={capacityMin !== null || capacityMax !== null}
          >
            <CapacityFilter
              min={capacityMin}
              max={capacityMax}
              onChange={(next) =>
                update((search) => {
                  if (next.min == null) search.delete("capacity_min");
                  else search.set("capacity_min", String(next.min));
                  if (next.max == null) search.delete("capacity_max");
                  else search.set("capacity_max", String(next.max));
                })
              }
            />
          </Collapsible>

          <Collapsible
            title="Year made"
            defaultOpen={madeMin !== null || madeMax !== null}
          >
            <YearMadeFilter
              min={madeMin}
              max={madeMax}
              onChange={(next) =>
                update((search) => {
                  if (next.min == null) search.delete("made_min");
                  else search.set("made_min", String(next.min));
                  if (next.max == null) search.delete("made_max");
                  else search.set("made_max", String(next.max));
                })
              }
            />
          </Collapsible>

          <Collapsible title="Type" defaultOpen={Boolean(kind)}>
            {KINDS.map((option) => (
              <label className="facet__option" key={option.value || "any"}>
                <input
                  type="radio"
                  name="kind"
                  checked={kind === option.value}
                  onChange={() =>
                    update((next) => {
                      if (option.value) next.set("kind", option.value);
                      else next.delete("kind");
                    })
                  }
                />
                <span className="facet__option-label">{option.label}</span>
                {kindCounts.has(option.value) && (
                  <span className="facet__option-count">
                    {kindCounts.get(option.value).toLocaleString()}
                  </span>
                )}
              </label>
            ))}
          </Collapsible>

          {/* New or used (2026-10-20): the shop's own filing, what the shop
              sells, or on a shop that sells both, the listing's words. */}
          <Collapsible title="New or used" defaultOpen={Boolean(newness)}>
            {NEWNESS.map((option) => (
              <label className="facet__option" key={option.value || "any"}>
                <input
                  type="radio"
                  name="newness"
                  checked={newness === option.value}
                  onChange={() =>
                    update((next) => {
                      if (option.value) next.set("newness", option.value);
                      else next.delete("newness");
                    })
                  }
                />
                <span className="facet__option-label">{option.label}</span>
              </label>
            ))}
          </Collapsible>

          {FACETS.map(({ param, facet, title }) => (
            <FacetGroup
              key={param}
              title={title}
              options={data?.facets?.[facet]}
              selected={params.getAll(param)}
              removed={params.getAll(removing(param))}
              onToggle={(value, remove) =>
                toggleMulti(remove ? removing(param) : param, value)
              }
              onModeChange={(remove) =>
                update((next) => {
                  const [from, to] = remove
                    ? [param, removing(param)]
                    : [removing(param), param];
                  const moving = next.getAll(from);
                  next.delete(from);
                  moving.forEach((value) => next.append(to, value));
                })
              }
            />
          ))}
        </aside>

        <div>
          {error && (
            <div className="alert alert--error" role="alert">
              {error}
            </div>
          )}

          {loading && (
            <div className="loading-row">
              <div className="spinner" />
              Loading listings…
            </div>
          )}

          {!loading && data?.items?.length === 0 && (
            <div className="empty">
              <h3>No listings match</h3>
              <p>
                Try a broader search, or clear some filters. If the database is empty, an
                administrator needs to run a scan first.
              </p>
              {activeChips.length > 0 && (
                <button className="btn btn--secondary" onClick={clearAll}>
                  Clear all filters
                </button>
              )}
            </div>
          )}

          {data?.items?.length > 0 &&
            (view === "list" ? (
              <div className="item-rows">
                {data.items.map((item) => (
                  <ItemRow item={item} key={item.id} />
                ))}
              </div>
            ) : (
              <div className="grid">
                {data.items.map((item) => (
                  <ItemCard item={item} key={item.id} />
                ))}
              </div>
            ))}

          {totalPages > 1 && (
            <div className="pagination" aria-busy={loading || undefined}>
              <button
                className="btn btn--secondary btn--sm"
                disabled={page <= 1 || loading}
                onClick={() => goToPage(page - 1)}
              >
                <ChevronLeft size={16} />
                Previous
              </button>
              <span className="pagination__status">
                Page {page} of {totalPages}
              </span>
              <button
                className="btn btn--secondary btn--sm"
                disabled={page >= totalPages || loading}
                onClick={() => goToPage(page + 1)}
              >
                Next
                <ChevronRight size={16} />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
