/* Directory filtering, sorting and view state.
 *
 * All state lives in the query string, so any filtered view can be bookmarked
 * or shared:
 *   ?search=soil&domain=Agriculture%20%26%20Food&tags=open-data&sort=name
 *
 * The text parameter is `search`, not `q`: Quarto's own site search claims `q`
 * and strips it from the URL before this script runs.
 */
document.addEventListener("DOMContentLoaded", function () {
  var results = document.getElementById("results");
  if (!results) return;

  var searchInput = document.getElementById("search-input");
  var sortSelect = document.getElementById("sort-select");
  var tagToggle = document.getElementById("tag-toggle");
  var clearBtn = document.getElementById("clear-filters");
  var filterToggle = document.getElementById("filter-toggle");
  var facetGroup = document.getElementById("facet-group");
  var countEl = document.getElementById("result-count");
  var noResults = document.getElementById("no-results");
  var viewBtns = Array.prototype.slice.call(
    document.querySelectorAll(".view-btn")
  );

  var cards = Array.prototype.slice.call(results.querySelectorAll(".card"));
  var tagsExpanded = false;

  // Cache the sort keys once rather than reading the DOM on every pass.
  cards.forEach(function (card) {
    card.dataset.searchText = card.dataset.haystack;
  });

  var state = {
    q: "",
    category: "all",
    domain: "all",
    tags: [],
    sort: "newest",
    view: "grid"
  };

  // ── URL state ───────────────────────────────────────────────────────────────

  function readUrl() {
    var params = new URLSearchParams(window.location.search);
    state.q = params.get("search") || "";
    state.category = params.get("type") || "all";
    state.domain = params.get("domain") || "all";
    state.sort = params.get("sort") || "newest";
    state.view = params.get("view") === "list" ? "list" : "grid";
    var tags = params.get("tags");
    state.tags = tags ? tags.split(",").filter(Boolean) : [];
  }

  function writeUrl() {
    var params = new URLSearchParams();
    if (state.q) params.set("search", state.q);
    if (state.category !== "all") params.set("type", state.category);
    if (state.domain !== "all") params.set("domain", state.domain);
    if (state.tags.length) params.set("tags", state.tags.join(","));
    if (state.sort !== "newest") params.set("sort", state.sort);
    if (state.view !== "grid") params.set("view", state.view);

    var query = params.toString();
    var url = window.location.pathname + (query ? "?" + query : "");
    window.history.replaceState(null, "", url);
  }

  // ── Matching ────────────────────────────────────────────────────────────────

  // Every whitespace-separated token must appear somewhere in the card's text,
  // so "crime district" matches an entry that says "district-level crime data".
  function matchesQuery(card, tokens) {
    if (!tokens.length) return true;
    var text = card.dataset.searchText;
    for (var i = 0; i < tokens.length; i++) {
      if (text.indexOf(tokens[i]) === -1) return false;
    }
    return true;
  }

  function matchesTags(card) {
    if (!state.tags.length) return true;
    var cardTags = card.dataset.tags.split("|");
    // AND across selected tags: each extra tag narrows the list.
    for (var i = 0; i < state.tags.length; i++) {
      if (cardTags.indexOf(state.tags[i]) === -1) return false;
    }
    return true;
  }

  // ── Sorting ─────────────────────────────────────────────────────────────────

  var SORTS = {
    newest: function (a, b) {
      return b.dataset.date.localeCompare(a.dataset.date) ||
        a.dataset.name.localeCompare(b.dataset.name);
    },
    oldest: function (a, b) {
      return a.dataset.date.localeCompare(b.dataset.date) ||
        a.dataset.name.localeCompare(b.dataset.name);
    },
    name: function (a, b) {
      return a.dataset.name.localeCompare(b.dataset.name);
    },
    category: function (a, b) {
      return a.dataset.category.localeCompare(b.dataset.category) ||
        a.dataset.name.localeCompare(b.dataset.name);
    },
    domain: function (a, b) {
      return a.dataset.domain.localeCompare(b.dataset.domain) ||
        a.dataset.name.localeCompare(b.dataset.name);
    }
  };

  // Only the two grouped sorts print headings; the rest are a flat list.
  var GROUP_BY = { category: "category", domain: "domain" };

  // ── Render ──────────────────────────────────────────────────────────────────

  function render() {
    var tokens = state.q.toLowerCase().trim().split(/\s+/).filter(Boolean);

    var visible = cards.filter(function (card) {
      if (state.category !== "all" && card.dataset.category !== state.category) return false;
      if (state.domain !== "all" && card.dataset.domain !== state.domain) return false;
      if (!matchesTags(card)) return false;
      return matchesQuery(card, tokens);
    });

    visible.sort(SORTS[state.sort] || SORTS.newest);

    // Rebuild the list in one pass so the browser reflows once.
    var frag = document.createDocumentFragment();
    var groupKey = GROUP_BY[state.sort];
    var lastGroup = null;

    visible.forEach(function (card) {
      if (groupKey) {
        var group = card.dataset[groupKey];
        if (group !== lastGroup) {
          var heading = document.createElement("h2");
          heading.className = "group-heading";
          heading.textContent = group;
          frag.appendChild(heading);
          lastGroup = group;
        }
      }
      frag.appendChild(card);
    });

    results.textContent = "";
    results.appendChild(frag);

    results.classList.toggle("is-grid", state.view === "grid");
    results.classList.toggle("is-list", state.view === "list");
    results.classList.toggle("is-grouped", Boolean(groupKey));
    // Lets the stylesheet drop the per-card label that the headings already say.
    results.classList.toggle("is-grouped-category", groupKey === "category");
    results.classList.toggle("is-grouped-domain", groupKey === "domain");

    countEl.textContent = visible.length;
    noResults.hidden = visible.length !== 0;

    var activeFacets =
      (state.category === "all" ? 0 : 1) +
      (state.domain === "all" ? 0 : 1) +
      state.tags.length;
    clearBtn.hidden = !(activeFacets > 0 || state.q !== "");

    // The button is the only sign of the facets on a phone, so it has to say
    // how many are on while they are out of sight.
    filterToggle.textContent = activeFacets
      ? "Filters (" + activeFacets + ")"
      : "Filters";
    filterToggle.classList.toggle("has-active", activeFacets > 0);

    syncControls();
    writeUrl();
  }

  // ── Control state ───────────────────────────────────────────────────────────

  function syncControls() {
    searchInput.value = state.q;
    sortSelect.value = state.sort;

    document.querySelectorAll("[data-category]").forEach(function (btn) {
      if (btn.classList.contains("card")) return;
      var on = btn.dataset.category === state.category;
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", String(on));
    });

    document.querySelectorAll(".facet [data-domain]").forEach(function (btn) {
      var on = btn.dataset.domain === state.domain;
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", String(on));
    });

    document.querySelectorAll(".chip-tag").forEach(function (btn) {
      var on = state.tags.indexOf(btn.dataset.tag) !== -1;
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", String(on));
      // A selected tag stays visible even when the cloud is collapsed.
      if (on) btn.hidden = false;
      else if (btn.classList.contains("is-extra") && !tagsExpanded) btn.hidden = true;
    });

    viewBtns.forEach(function (btn) {
      var on = btn.dataset.view === state.view;
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", String(on));
    });
  }

  // ── Events ──────────────────────────────────────────────────────────────────

  document.querySelectorAll(".facet [data-category]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.category = btn.dataset.category;
      render();
    });
  });

  document.querySelectorAll(".facet [data-domain]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.domain = btn.dataset.domain;
      render();
    });
  });

  function toggleTag(tag) {
    var i = state.tags.indexOf(tag);
    if (i === -1) state.tags.push(tag);
    else state.tags.splice(i, 1);
    render();
  }

  document.querySelectorAll(".chip-tag").forEach(function (btn) {
    btn.addEventListener("click", function () {
      toggleTag(btn.dataset.tag);
    });
  });

  // Tags printed on a card are themselves filter controls.
  results.addEventListener("click", function (event) {
    var btn = event.target.closest(".card-tag");
    if (!btn) return;
    toggleTag(btn.dataset.tag);
    document.getElementById("dir-controls").scrollIntoView({ block: "start" });
  });

  tagToggle.addEventListener("click", function () {
    tagsExpanded = !tagsExpanded;
    document.querySelectorAll(".chip-tag.is-extra").forEach(function (btn) {
      btn.hidden = tagsExpanded ? false : !btn.classList.contains("is-on");
    });
    tagToggle.setAttribute("aria-expanded", String(tagsExpanded));
    tagToggle.textContent = tagsExpanded
      ? "Show fewer tags"
      : "Show all " + document.querySelectorAll(".chip-tag").length + " tags";
  });

  var debounce;
  searchInput.addEventListener("input", function () {
    clearTimeout(debounce);
    debounce = setTimeout(function () {
      state.q = searchInput.value;
      render();
    }, 120);
  });

  sortSelect.addEventListener("change", function () {
    state.sort = sortSelect.value;
    render();
  });

  viewBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.view = btn.dataset.view;
      render();
    });
  });

  filterToggle.addEventListener("click", function () {
    var open = facetGroup.classList.toggle("is-open");
    filterToggle.setAttribute("aria-expanded", String(open));
  });

  clearBtn.addEventListener("click", function () {
    state.q = "";
    state.category = "all";
    state.domain = "all";
    state.tags = [];
    render();
    searchInput.focus();
  });

  window.addEventListener("popstate", function () {
    readUrl();
    render();
  });

  readUrl();
  render();
});
