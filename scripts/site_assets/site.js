/* Open Broadway Dataset — static search and person browser. */
(() => {
  "use strict";

  const ROOT = document.body.dataset.root || "";
  const VERSION = document.body.dataset.version || "";
  const $ = (sel, root = document) => root.querySelector(sel);

  const escapeHTML = (value) =>
    String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");

  const fmtInt = (value) =>
    value === null || value === undefined || Number.isNaN(Number(value))
      ? "—"
      : Number(value).toLocaleString("en-US");

  const fmtMoney = (value) => {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    const n = Number(value);
    if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}m`;
    if (n >= 1_000) return `$${Math.round(n / 1_000).toLocaleString("en-US")}k`;
    return `$${n.toLocaleString("en-US")}`;
  };

  const fold = (value) =>
    String(value ?? "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim();

  const debounce = (fn, wait = 110) => {
    let timer;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), wait);
    };
  };

  const setParam = (key, value) => {
    const url = new URL(window.location.href);
    if (value === null || value === "" || value === false) url.searchParams.delete(key);
    else url.searchParams.set(key, value);
    history.replaceState(null, "", url);
  };

  /* ------------------------------------------------------------------ years */
  function initYears() {
    const grid = $("#year-grid");
    if (!grid) return;
    const tiles = [...grid.querySelectorAll(".year-tile")];
    const sentinel = $("#year-sentinel");
    const loading = $("#year-loading");
    if (!tiles.length) return;

    let visible = 0;
    const columns = () => {
      const columnsValue = getComputedStyle(grid).gridTemplateColumns;
      return columnsValue.split(" ").filter(Boolean).length || 1;
    };
    const reveal = (count) => {
      visible = Math.min(tiles.length, count);
      tiles.forEach((tile, index) => {
        tile.hidden = index >= visible;
      });
      if (loading) loading.hidden = true;
      if (sentinel) sentinel.hidden = visible >= tiles.length;
    };
    const initialCount = () => {
      const cols = columns();
      const first = tiles[0].getBoundingClientRect();
      const top = grid.getBoundingClientRect().top;
      const rowHeight = first.height || 160;
      const rows = Math.max(2, Math.floor(Math.max(0, window.innerHeight - top) / rowHeight));
      return Math.min(tiles.length, Math.max(cols * 2, cols * rows));
    };

    reveal(initialCount());
    if (!("IntersectionObserver" in window)) {
      reveal(tiles.length);
      return;
    }

    let busy = false;
    const observer = new IntersectionObserver(
      (entries) => {
        if (busy || !entries.some((entry) => entry.isIntersecting)) return;
        busy = true;
        const next = Math.min(tiles.length, visible + columns() * 2);
        if (next === visible) {
          observer.disconnect();
          busy = false;
          return;
        }
        reveal(next);
        requestAnimationFrame(() => {
          busy = false;
        });
      },
      { rootMargin: "0px" },
    );
    observer.observe(sentinel);
    window.addEventListener("resize", debounce(() => {
      if (visible < tiles.length) reveal(Math.max(visible, columns() * 2));
    }, 200));
  }

  /* ------------------------------------------------------------------ shows */
  function initShows() {
    const search = $("#show-search");
    if (!search) return;
    const list = $("#show-list");
    const count = $("#result-count");
    const more = $("#show-more");
    const empty = $("#show-empty");
    const results = $("#production-results");
    const years = $("#year-browser");
    const back = $("#browse-years");
    const typeSelect = $("#type-filter");
    const statusSelect = $("#status-filter");
    const decadeSelect = $("#decade-filter");
    const seasonSelect = $("#season-filter");
    const sortSelect = $("#sort-filter");
    const awardsBox = $("#has-awards");
    const grossBox = $("#has-grosses");
    const randomBtn = $("#random-show");
    let shows = [];
    let filtered = [];
    let shown = 60;
    let loaded = false;
    let loadFailed = false;
    let loadPromise = null;

    const params = new URLSearchParams(location.search);
    search.value = params.get("q") || "";
    if (decadeSelect) decadeSelect.value = params.get("decade") || "";
    if (seasonSelect) seasonSelect.value = params.get("season") || "";
    if (typeSelect) typeSelect.value = params.get("type") || "";
    if (statusSelect) statusSelect.value = params.get("status") || "";
    if (sortSelect) sortSelect.value = params.get("sort") || "relevance";
    if (awardsBox) awardsBox.checked = params.get("awards") === "1";
    if (grossBox) grossBox.checked = params.get("gross") === "1";

    const activeQuery = () => ({
      q: fold(search.value),
      decade: decadeSelect?.value || "",
      season: seasonSelect?.value || "",
      type: typeSelect?.value || "",
      status: statusSelect?.value || "",
      awards: Boolean(awardsBox?.checked),
      gross: Boolean(grossBox?.checked),
      sort: sortSelect?.value || "relevance",
    });

    const isSearching = (state) =>
      Boolean(
        state.q ||
        state.decade ||
        state.season ||
        state.type ||
        state.status ||
        state.awards ||
        state.gross ||
        state.sort !== "relevance",
      );

    const populateTypes = () => {
      if (!typeSelect) return;
      const current = typeSelect.value;
      const types = [...new Set(shows.map((show) => show.type).filter(Boolean))].sort();
      typeSelect.innerHTML =
        '<option value="">All types</option>' +
        types.map((type) => `<option value="${escapeHTML(type)}">${escapeHTML(type[0].toUpperCase() + type.slice(1))}</option>`).join("");
      typeSelect.value = current;
    };

    const loadShows = () => {
      if (loadPromise) return loadPromise;
      count.textContent = "Loading…";
      loadPromise = fetch(`${ROOT}data/shows.json?v=${VERSION}`)
        .then((response) => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          return response.json();
        })
        .then((data) => {
          shows = data;
          loaded = true;
          populateTypes();
          return shows;
        })
        .catch((error) => {
          loadFailed = true;
          throw error;
        });
      return loadPromise;
    };

    const score = (show, q) => {
      if (!q) return 0;
      const title = show.kt;
      if (title === q) return 0;
      if (title.startsWith(q)) return 1;
      if (title.includes(q)) return 2;
      if ((show.ka || "").includes(q)) return 3;
      if ((show.kv || "").includes(q)) return 4;
      return 5;
    };

    const render = () => {
      const total = filtered.length;
      count.textContent = `${fmtInt(total)} production${total === 1 ? "" : "s"}`;
      empty.hidden = total !== 0;
      list.innerHTML = filtered
        .slice(0, shown)
        .map((show) => {
          const meta = [show.venue, show.type, show.production_type]
            .filter(Boolean)
            .map((part) => escapeHTML(part))
            .join(" · ");
          const facts = [
            show.performances ? `${fmtInt(show.performances)} perfs` : "",
            show.cast ? `${fmtInt(show.cast)} cast` : "",
            show.awards ? `${fmtInt(show.awards)} award${show.awards === 1 ? "" : "s"}` : "",
          ]
            .filter(Boolean)
            .map((fact) => `<span>${fact}</span>`)
            .join("");
          return `<a class="show-row" href="${ROOT}shows/${encodeURIComponent(show.slug)}.html">
            <span class="show-year">${show.year ?? "—"}</span>
            <span class="show-main"><strong>${escapeHTML(show.title)}</strong><span class="show-meta">${meta || "Production record"}</span></span>
            <span class="show-facts">${facts}</span>
          </a>`;
        })
        .join("");
      more.hidden = shown >= total;
      more.textContent = `Show ${Math.min(60, total - shown)} more`;
    };

    const apply = () => {
      const state = activeQuery();
      const searching = isSearching(state);
      setParam("q", search.value.trim());
      setParam("decade", state.decade);
      setParam("season", state.season);
      setParam("type", state.type);
      setParam("status", state.status);
      setParam("awards", state.awards ? "1" : "");
      setParam("gross", state.gross ? "1" : "");
      setParam("sort", state.sort === "relevance" ? "" : state.sort);

      if (!searching) {
        results.hidden = true;
        years.hidden = false;
        return;
      }

      results.hidden = false;
      years.hidden = true;
      if (loadFailed) {
        count.textContent = "Unavailable";
        empty.hidden = false;
        empty.textContent = "The production index could not be loaded.";
        return;
      }
      if (!loaded) {
        count.textContent = "Loading…";
        empty.hidden = true;
        list.innerHTML = "";
        loadShows().then(apply).catch(() => {});
        return;
      }

      const terms = state.q ? state.q.split(/\s+/).filter(Boolean) : [];
      filtered = shows.filter((show) => {
        if (state.decade === "undated" && show.decade !== null) return false;
        if (state.decade && state.decade !== "undated" && String(show.decade) !== state.decade) return false;
        if (state.season && String(show.season) !== state.season) return false;
        if (state.type && show.type !== state.type) return false;
        if (state.status && show.status !== state.status) return false;
        if (state.awards && !show.awards) return false;
        if (state.gross && !show.weeks) return false;
        if (!terms.length) return true;
        return terms.every((term) => show.k.includes(term));
      });

      const sort = state.sort;
      filtered.sort((a, b) => {
        if (sort === "year-asc") return (a.year || 9999) - (b.year || 9999) || a.title.localeCompare(b.title);
        if (sort === "title") return a.title.localeCompare(b.title);
        if (sort === "performances") return (b.performances || 0) - (a.performances || 0);
        if (sort === "awards") return (b.awards || 0) - (a.awards || 0);
        if (sort === "year-desc") return (b.year || 0) - (a.year || 0) || a.title.localeCompare(b.title);
        if (sort === "season-asc") return (a.season || 9999) - (b.season || 9999) || a.title.localeCompare(b.title);
        if (sort === "season-desc") return (b.season || 0) - (a.season || 0) || a.title.localeCompare(b.title);
        if (state.q) return score(a, state.q) - score(b, state.q) || (b.year || 0) - (a.year || 0);
        return (b.year || 0) - (a.year || 0) || a.title.localeCompare(b.title);
      });

      shown = 60;
      render();
    };

    search.addEventListener("input", debounce(apply));
    [typeSelect, statusSelect, decadeSelect, seasonSelect, sortSelect].forEach((element) => element?.addEventListener("change", apply));
    [awardsBox, grossBox].forEach((element) => element?.addEventListener("change", apply));
    more.addEventListener("click", () => {
      shown += 60;
      render();
    });
    back?.addEventListener("click", () => {
      search.value = "";
      if (decadeSelect) decadeSelect.value = "";
      if (seasonSelect) seasonSelect.value = "";
      if (typeSelect) typeSelect.value = "";
      if (statusSelect) statusSelect.value = "";
      if (sortSelect) sortSelect.value = "relevance";
      if (awardsBox) awardsBox.checked = false;
      if (grossBox) grossBox.checked = false;
      apply();
      search.focus();
    });
    randomBtn?.addEventListener("click", () => {
      loadShows()
        .then(() => {
          const pick = shows[Math.floor(Math.random() * shows.length)];
          if (pick) window.location.href = `${ROOT}shows/${encodeURIComponent(pick.slug)}.html`;
        })
        .catch(() => {});
    });

    apply();
  }

  /* ----------------------------------------------------------------- people */
  function initPeople() {
    const search = $("#people-search");
    if (!search) return;
    const list = $("#people-list");
    const count = $("#people-count");
    const more = $("#people-more");
    const empty = $("#people-empty");
    const dialog = $("#person-sheet");
    const dialogBody = $("#person-sheet-body");
    const dialogTitle = $("#person-sheet-title");
    const dialogMeta = $("#person-sheet-meta");
    let people = [];
    let matches = [];
    let shown = 100;
    const shardCache = new Map();

    const params = new URLSearchParams(location.search);
    search.value = params.get("q") || "";

    const render = () => {
      count.textContent = `${fmtInt(matches.length)} people`;
      empty.hidden = matches.length !== 0;
      list.innerHTML = matches
        .slice(0, shown)
        .map((person) => {
          const role = person.role ? escapeHTML(person.role) : "Credited";
          return `<button class="person-row" type="button" data-person="${escapeHTML(person.id)}">
            <span><strong>${escapeHTML(person.name)}</strong><span>${role}</span></span>
            <span class="count">${fmtInt(person.shows)} show${person.shows === 1 ? "" : "s"}<br>${fmtInt(person.credits)} credits</span>
          </button>`;
        })
        .join("");
      more.hidden = shown >= matches.length;
      more.textContent = `Show ${Math.min(100, matches.length - shown)} more`;
    };

    const apply = () => {
      const q = fold(search.value);
      const terms = q ? q.split(/\s+/).filter(Boolean) : [];
      matches = people.filter((person) => {
        if (!terms.length) return true;
        return terms.every((term) => person.k.includes(term));
      });
      matches.sort((a, b) => b.credits - a.credits || a.name.localeCompare(b.name));
      shown = 100;
      render();
      setParam("q", search.value.trim());
    };

    const creditGroup = (credits) => {
      const groups = new Map();
      credits.forEach((raw) => {
        const credit = {
          slug: raw.s ?? raw.slug ?? "",
          title: raw.t ?? raw.title ?? "Untitled production",
          year: raw.y ?? raw.year ?? null,
          bucket: raw.b ?? raw.bucket ?? "Credit",
          role: raw.r ?? raw.role ?? raw.character ?? "",
        };
        const key = credit.slug || credit.title;
        if (!groups.has(key)) groups.set(key, { ...credit, roles: [] });
        groups.get(key).roles.push(credit);
      });
      return [...groups.values()].sort((a, b) => (b.year || 0) - (a.year || 0) || a.title.localeCompare(b.title));
    };

    const openPerson = async (id, push = true) => {
      const person = people.find((p) => p.id === id);
      if (!person) return;
      dialogTitle.textContent = person.name;
      dialogMeta.textContent = `${fmtInt(person.shows)} productions · ${fmtInt(person.credits)} credit${person.credits === 1 ? "" : "s"}`;
      dialogBody.innerHTML = '<p class="gap-note">Loading credits…</p>';
      if (!dialog.open) dialog.showModal();
      if (push) setParam("person", id);
      try {
        let shard = shardCache.get(person.shard);
        if (!shard) {
          const response = await fetch(`${ROOT}data/people/${person.shard}.json?v=${VERSION}`);
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          shard = await response.json();
          shardCache.set(person.shard, shard);
        }
        const record = shard[person.id];
        if (!record) throw new Error("Missing person record");
        const groups = creditGroup(record.credits);
        dialogBody.innerHTML = groups
          .map((group) => {
            const rows = group.roles
              .map((credit) => {
                const label = credit.role || credit.bucket;
                return `<li><b>${escapeHTML(label)}</b><span> · ${escapeHTML(credit.bucket)}</span></li>`;
              })
              .join("");
            return `<section class="person-credit-group">
              <h3><a href="${ROOT}shows/${encodeURIComponent(group.slug)}.html">${escapeHTML(group.title)}</a> <span class="year">${escapeHTML(group.year ?? "")}</span></h3>
              <ul>${rows}</ul>
            </section>`;
          })
          .join("");
        if (!groups.length) dialogBody.innerHTML = '<p class="gap-note">No production credits are recorded.</p>';
      } catch {
        dialogBody.innerHTML = '<p class="gap-note">This person’s credit record could not be loaded.</p>';
      }
    };

    fetch(`${ROOT}data/people.json?v=${VERSION}`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data) => {
        people = data;
        apply();
        const target = new URLSearchParams(location.search).get("person");
        if (target) openPerson(target, false);
      })
      .catch(() => {
        list.innerHTML = "";
        empty.hidden = false;
        empty.textContent = "The people index could not be loaded.";
      });

    search.addEventListener("input", debounce(apply));
    more.addEventListener("click", () => {
      shown += 100;
      render();
    });
    list.addEventListener("click", (event) => {
      const row = event.target.closest("[data-person]");
      if (row) openPerson(row.dataset.person);
    });
    $(".sheet-close", dialog).addEventListener("click", () => dialog.close());
    dialog.addEventListener("close", () => setParam("person", ""));
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  }

  function initGlobalSearch() {
    const dialog = $("#global-search");
    if (!dialog) return;
    const input = $("#global-search-input");
    const results = $("#global-search-results");
    let index = null;
    let loading = false;

    const load = () => {
      if (index || loading) return;
      loading = true;
      fetch(`${ROOT}data/search.json?v=${VERSION}`)
        .then((response) => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          return response.json();
        })
        .then((data) => { index = data; render(); })
        .catch(() => {
          loading = false;
          results.innerHTML = '<p class="search-hint">The search index could not be loaded.</p>';
        });
    };

    const group = (label, rows) => {
      if (!rows.length) return "";
      return `<section class="search-group"><h3>${label}</h3><ul>${rows.join("")}</ul></section>`;
    };

    const render = () => {
      if (!index) return;
      const query = fold(input.value).trim();
      if (!query) {
        results.innerHTML = '<p class="search-hint">Type a production, person or theatre.</p>';
        return;
      }
      const terms = query.split(/\s+/).filter(Boolean);
      const match = (item) => terms.every((term) => item[3].includes(term));
      const rank = (item) => (item[3].startsWith(query) ? 0 : 1);
      const pick = (rows) => rows.filter(match).sort((a, b) => rank(a) - rank(b) || a[0].localeCompare(b[0])).slice(0, 8);

      const shows = pick(index.shows).map(([title, year, slug]) =>
        `<li><a class="search-result" href="${ROOT}shows/${encodeURIComponent(slug)}.html"><strong>${escapeHTML(title)}</strong><span>${escapeHTML(year ?? "")} · Production</span></a></li>`);
      const people = pick(index.people).map(([name, id, count]) =>
        `<li><a class="search-result" href="${ROOT}people.html?person=${encodeURIComponent(id)}"><strong>${escapeHTML(name)}</strong><span>${fmtInt(count)} production${count === 1 ? "" : "s"} · Person</span></a></li>`);
      const venues = pick(index.venues).map(([name, slug, count]) =>
        `<li><a class="search-result" href="${ROOT}venues/${encodeURIComponent(slug)}.html"><strong>${escapeHTML(name)}</strong><span>${fmtInt(count)} production${count === 1 ? "" : "s"} · Theatre</span></a></li>`);

      if (!shows.length && !people.length && !venues.length) {
        results.innerHTML = `<p class="search-hint">No matches for “${escapeHTML(input.value.trim())}”.</p>`;
        return;
      }
      results.innerHTML = group("Productions", shows) + group("People", people) + group("Theatres", venues);
      const first = results.querySelector(".search-result");
      if (first) first.dataset.first = "true";
    };

    const open = () => {
      if (!dialog.open) dialog.showModal();
      load();
      input.focus();
      input.select();
    };

    document.querySelectorAll("[data-search-open]").forEach((button) => button.addEventListener("click", open));
    document.querySelectorAll("[data-search-close]").forEach((button) => button.addEventListener("click", () => dialog.close()));
    input.addEventListener("input", debounce(render, 80));
    dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
    dialog.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown") {
        const first = results.querySelector(".search-result");
        if (first) { event.preventDefault(); first.focus(); }
      }
    });
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        const first = results.querySelector(".search-result");
        if (first) { event.preventDefault(); first.click(); }
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "/" || dialog.open) return;
      const target = event.target;
      if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement) return;
      event.preventDefault();
      open();
    });
  }

  function initTheme() {
    const root = document.documentElement;
    const toggle = document.querySelector("[data-theme-toggle]");
    const meta = document.querySelector('meta[name="theme-color"]');
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    if (!toggle) return;
    const effective = () => root.dataset.theme || (media.matches ? "dark" : "light");
    const sync = () => {
      const dark = effective() === "dark";
      const label = dark ? "Switch to light mode" : "Switch to dark mode";
      toggle.setAttribute("aria-pressed", String(dark));
      toggle.setAttribute("aria-label", label);
      toggle.setAttribute("title", label);
      if (meta) meta.setAttribute("content", dark ? "#0f1115" : "#ffffff");
    };
    toggle.addEventListener("click", () => {
      const next = effective() === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try {
        localStorage.setItem("obd-theme", next);
      } catch (error) {
        // The visual choice still applies for this page view.
      }
      sync();
    });
    const followSystem = () => {
      if (!root.dataset.theme) sync();
    };
    if (media.addEventListener) media.addEventListener("change", followSystem);
    else media.addListener(followSystem);
    sync();
  }

  initTheme();
  initGlobalSearch();
  initYears();
  initShows();
  initPeople();
})();
