/* Evidence submission helper for the Open Broadway Dataset. */
(() => {
  "use strict";

  const REPO = "https://github.com/peva3/open-broadway-dataset";
  const DRAFT_KEY = "obd-evidence-draft-v1";
  const form = document.getElementById("evidence-form");
  if (!form) return;

  const ids = [
    "production", "year", "field", "current", "correction",
    "source-type", "source-title", "source-date", "source-url",
    "evidence", "submitter", "attach",
  ];
  const field = (id) => document.getElementById(id);
  const preview = document.getElementById("issue-preview");
  const status = document.getElementById("form-status");
  const params = new URLSearchParams(location.search);

  const value = (id) => (field(id)?.value || "").trim();
  const checked = (id) => Boolean(field(id)?.checked);
  const selectedText = (id) => {
    const el = field(id);
    return el ? el.options[el.selectedIndex]?.text || "" : "";
  };

  const setStatus = (message) => {
    status.textContent = message;
  };

  const saveDraft = () => {
    const draft = {};
    ids.forEach((id) => {
      const el = field(id);
      if (el) draft[id] = el.type === "checkbox" ? el.checked : el.value;
    });
    draft["show-slug"] = value("show-slug");
    draft["show-url"] = value("show-url");
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
    } catch {
      // A private window may refuse storage; the form still works without a draft.
    }
  };

  const restoreDraft = () => {
    try {
      const draft = JSON.parse(localStorage.getItem(DRAFT_KEY) || "null");
      if (!draft) return;
      ids.forEach((id) => {
        const el = field(id);
        if (el && Object.hasOwn(draft, id) && id !== "attach") {
          if (el.type === "checkbox") el.checked = Boolean(draft[id]);
          else el.value = draft[id];
        }
      });
    } catch {
      // Ignore a corrupt draft rather than blocking the form.
    }
  };

  const applyQuery = () => {
    const show = params.get("show") || "";
    const title = params.get("title") || "";
    const year = params.get("year") || "";
    if (show) field("show-slug").value = show;
    if (title) field("production").value = title;
    if (year) field("year").value = year;
    if (show) {
      field("show-url").value = `https://peva3.github.io/open-broadway-dataset/shows/${show}.html`;
    }
  };

  const issueTitle = () => {
    const production = value("production") || "Production not named";
    const year = value("year") ? ` (${value("year")})` : "";
    return `Evidence: ${production}${year} — ${selectedText("field") || "correction"}`;
  };

  const issueBody = () => {
    const lines = [];
    lines.push("## What should change", "");
    lines.push(`**Production:** ${value("production") || "Not provided"}`);
    if (value("year")) lines.push(`**Opening year:** ${value("year")}`);
    if (value("show-url")) lines.push(`**Website record:** ${value("show-url")}`);
    if (value("show-slug")) {
      lines.push(`**Markdown record:** ${REPO}/blob/main/data/shows/${value("year") || "undated"}/${value("show-slug")}.md`);
    }
    lines.push(`**Field:** ${selectedText("field") || "Not selected"}`);
    if (value("current")) lines.push(`**Current value:** ${value("current")}`);
    lines.push(`**Correct value:** ${value("correction") || "Not provided"}`);
    lines.push("", "## Evidence", "");
    lines.push(`**Source type:** ${selectedText("source-type") || "Not selected"}`);
    if (value("source-title")) lines.push(`**Publication or collection:** ${value("source-title")}`);
    if (value("source-date")) lines.push(`**Date, page or call number:** ${value("source-date")}`);
    if (value("source-url")) lines.push(`**URL:** ${value("source-url")}`);
    lines.push("", "**What the source says:**", "", value("evidence") || "Not provided");
    lines.push("", "## Submitter", "");
    lines.push(`**Name:** ${value("submitter") || "Anonymous"}`);
    lines.push(`**Can attach a scan or photograph:** ${checked("attach") ? "Yes" : "Not yet"}`);
    lines.push("", "## Checks", "");
    lines.push("- [x] I checked this source myself.");
    lines.push("- [x] I understand this issue and the evidence will be public.");
    lines.push("- [ ] I have attached a scan, photograph or document.");
    lines.push("", "---", "Submitted from the Open Broadway Dataset submission page.");
    return lines.join("\n");
  };

  const updatePreview = () => {
    preview.textContent = `${issueTitle()}\n\n${issueBody()}`;
    saveDraft();
  };

  const openIssue = () => {
    if (!form.reportValidity()) return;
    const title = issueTitle();
    const body = issueBody();
    const base = `${REPO}/issues/new?title=${encodeURIComponent(title)}`;
    if (body.length < 6000) {
      window.open(`${base}&body=${encodeURIComponent(body)}`, "_blank", "noopener");
      setStatus("Issue opened in a new tab. Review it and press “Submit new issue”.");
      return;
    }
    copyText(body).then(() => {
      window.open(base, "_blank", "noopener");
      setStatus("Your evidence was long, so the text was copied. Paste it into the issue with Ctrl+V or Cmd+V.");
    });
  };

  const copyText = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      const copied = document.execCommand("copy");
      area.remove();
      return copied;
    }
  };

  const download = () => {
    const blob = new Blob([`# ${issueTitle()}\n\n${issueBody()}\n`], { type: "text/markdown;charset=utf-8" });
    const link = document.createElement("a");
    const slug = value("show-slug") || "evidence";
    link.href = URL.createObjectURL(blob);
    link.download = `open-broadway-${slug}.md`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    setStatus("Evidence packet downloaded.");
  };

  restoreDraft();
  applyQuery();
  updatePreview();

  ids.forEach((id) => {
    const el = field(id);
    if (el) el.addEventListener("input", updatePreview);
    if (el) el.addEventListener("change", updatePreview);
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    openIssue();
  });

  document.getElementById("open-issue").addEventListener("click", openIssue);
  document.getElementById("copy-issue").addEventListener("click", async () => {
    const copied = await copyText(`${issueTitle()}\n\n${issueBody()}`);
    setStatus(copied ? "Issue text copied. Paste it into a new GitHub issue." : "Copy failed. Select the preview text and copy it manually.");
  });
  document.getElementById("download-issue").addEventListener("click", download);
  document.getElementById("clear-draft").addEventListener("click", () => {
    try {
      localStorage.removeItem(DRAFT_KEY);
    } catch {
      // The draft is optional; clearing the form still works.
    }
    form.reset();
    preview.textContent = "Your issue will appear here as you type.";
    setStatus("Draft cleared.");
  });
})();
