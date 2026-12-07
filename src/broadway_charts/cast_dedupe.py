"""Find and clean same-person duplicate cast credits using Playbill evidence.

The corpus stores a performer once per character.  When a production's cast
list was assembled from more than one source it can contain the same performer
several times for overlapping role labels: an exact duplicate, a generic
``Unnamed role`` next to a named character, or a fragment (``Dot``) next to a
combined label (``Dot, his mistress (Act I); Marie, his grandmother (Act II)``).

This module detects those groups and resolves them only when the cached
Playbill credits for that production say which roles the performer actually
played.  It deliberately leaves a group unresolved when the evidence is
missing or disagrees with the file.  The CLI wrapper is
``scripts/audit_cast_duplicates.py``.

Key rules:

* group rows by ``person_id`` inside one production (fall back to the
  normalised performer name when an id is absent);
* normalise role labels for comparison but keep the original text when
  editing;
* a combined label is a legitimately compressed set of roles, not a
  duplicate of itself;
* never delete a specific role merely because a generic row exists;
* never split a combined Playbill role into invented fragments.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

_ARTICLES = re.compile(r"^(the|a|an)\s+")
_BRACKETED = re.compile(r"\[[^\]]*\]")
_SPLIT_ROLES = re.compile(r";|/|&|\band\b|,", re.IGNORECASE)

# Generic labels that only say "this person was in the company".  They are
# removed only when a source-backed specific row for the same person remains.
GENERIC_ROLES = frozenset(
    {
        "unnamed role",
        "unknown role",
        "performer",
        "ensemble",
        "ensemble member",
        "featured performer",
        "singer",
        "dancer",
        "singer and dancer",
        "singer dancer",
        "chorus",
        "company",
        "various roles",
        "multiple roles",
        "additional roles",
        "unnamed",
        "male ensemble",
        "female ensemble",
        "dance ensemble",
        "dancing ensemble",
        "singing ensemble",
        "ensemble singer",
        "ensemble dancer",
        "showgirl",
        "showboy",
        "other roles",
        "ensemble/other roles",
        "ensemble other roles",
        "all other roles",
        "the boys",
        "the girls",
        "boys",
        "girls",
        "men",
        "women",
        "men chorus",
        "women chorus",
        "gentleman of the ensemble",
        "singers",
        "dancers",
    }
)

_GENERIC_RE = re.compile(
    r"^(unnamed|unknown|various|multiple|additional)( role| roles)?$"
    r"|^(dance|dancing|singing) ensemble$"
    r"|^(singer|dancer|performer|ensemble)( and (singer|dancer|performer|ensemble))*$"
    r"|^ensemble\s*(/|and)?\s*(other\s+)?roles?$"
    r"|^other roles?$"
    r"|^(the )?(boys|girls)$"
    r"|^(male|female) (ensemble|chorus|singers?|dancers?)$"
    r"|^(men|women)( \(chorus\))?$"
    r"|^(singers?|dancers?)( \((boys|girls|men|women)\))?$"
    r"|^chorus$|^company$|^ensemble member$|^featured performer$"
    r"|^gentleman of the ensemble$|^showgirl$"
)


def _nfc(value: str | None) -> str:
    return unicodedata.normalize("NFKC", value or "")


def normalize_text(value: str | None) -> str:
    """Case-fold, remove bracketed variants/punctuation and collapse spaces."""

    text = _nfc(value).casefold().replace("&", " and ")
    text = _BRACKETED.sub(" ", text)
    text = re.sub(r"[^\w\s()#]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_role(value: str | None) -> str:
    """Normalise a role label, dropping a leading article."""

    return _ARTICLES.sub("", normalize_text(value)).strip()


def _canonical_token(value: str) -> str:
    return re.sub(r"\bdancing\b", "dance", value)


def role_parts(value: str | None) -> set[str]:
    """Return the role fragments a label covers.

    ``Dot, his mistress (Act I)`` contributes ``dot`` and
    ``his mistress (act i)`` plus the parenthetical-free form.  The extra
    forms let a fragment row match a fuller source label without throwing
    away the act/year information that distinguishes two real roles.
    """

    text = _nfc(value)
    text = _BRACKETED.sub(" ", text)
    parts: set[str] = set()
    for raw in _SPLIT_ROLES.split(text):
        token = _canonical_token(normalize_role(raw))
        if not token:
            continue
        parts.add(token)
        stripped = re.sub(r"\([^)]*\)", " ", token)
        stripped = re.sub(r"\s+", " ", stripped).strip()
        if stripped:
            parts.add(stripped)
    return parts


def is_generic_role(value: str | None) -> bool:
    token = _canonical_token(normalize_role(value))
    return token in GENERIC_ROLES or bool(_GENERIC_RE.match(token))


def _base_parts(value: str | None) -> set[str]:
    """Role fragments with parenthetical act/qualifier text removed."""

    return {
        stripped
        for part in role_parts(value)
        if (stripped := re.sub(r"\([^)]*\)", " ", part).strip())
    }


def _qualifiers(value: str | None) -> set[str]:
    """Parenthetical qualifiers such as ``act i`` or ``alternate``."""

    return {
        normalize_role(match)
        for match in re.findall(r"\(([^)]*)\)", _nfc(value))
        if normalize_role(match)
    }


def name_key(value: str | None) -> str:
    """Match names across initials, accents and punctuation.

    ``J.D. Goldblatt``, ``JD Goldblatt`` and ``J D Goldblatt`` all become
    ``jdgoldblatt``.  The key is only used within one production, so the
    loss of spacing is safe enough for source joins.
    """

    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]", "", text.casefold())


def _scalar(raw: str) -> Any:
    """Parse one YAML scalar without paying for a full YAML document."""

    value = raw.strip()
    if not value or value in {"null", "~"}:
        return None
    if value.startswith('"') and value.endswith('"'):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")
    return value


@dataclass(frozen=True)
class CastRow:
    index: int
    character: str
    performer: str
    person_id: str | None
    billing: Any = None
    start: Any = None
    end: Any = None
    note: Any = None
    line_start: int = 0
    line_end: int = 0

    @property
    def group_key(self) -> tuple[str, str]:
        if self.person_id:
            return ("id", self.person_id)
        return ("name", name_key(self.performer))


@dataclass
class ShowDocument:
    path: Path
    lines: list[str]
    show_id: str | None
    title: str | None
    slug: str | None
    sources: tuple[str, ...]
    cast: list[CastRow]
    cast_line: int
    cast_end: int

    @property
    def text(self) -> str:
        return "".join(self.lines)


@dataclass
class Resolution:
    status: str  # "resolved", "noop" or "unresolved"
    keep_indices: tuple[int, ...] = ()
    drop_indices: tuple[int, ...] = ()
    reason: str = ""

    @property
    def changed(self) -> bool:
        return self.status == "resolved" and bool(self.drop_indices)


@dataclass
class GroupAudit:
    show: Path
    performer: str
    person_id: str | None
    rows: tuple[CastRow, ...]
    categories: tuple[str, ...]
    resolution: Resolution
    playbill_roles: tuple[str, ...] = ()
    cache_path: str | None = None
    official_html: bool = False
    front_sources: tuple[str, ...] = ()


@dataclass
class ShowAudit:
    path: Path
    show_id: str | None
    title: str | None
    before_rows: int
    groups: list[GroupAudit] = field(default_factory=list)

    @property
    def changes(self) -> list[GroupAudit]:
        return [group for group in self.groups if group.resolution.changed]

    @property
    def dropped_rows(self) -> int:
        return sum(len(group.resolution.drop_indices) for group in self.changes)

    @property
    def after_rows(self) -> int:
        return self.before_rows - self.dropped_rows


@dataclass
class AuditResult:
    shows: list[ShowAudit]
    total_shows: int
    total_cast_rows: int
    category_groups: dict[str, int]
    category_shows: dict[str, int]

    @property
    def affected_shows(self) -> int:
        return sum(1 for show in self.shows if show.groups)

    @property
    def duplicate_groups(self) -> int:
        return sum(len(show.groups) for show in self.shows)

    @property
    def changed_shows(self) -> int:
        return sum(1 for show in self.shows if show.changes)

    @property
    def resolved_groups(self) -> int:
        return sum(
            1
            for show in self.shows
            for group in show.groups
            if group.resolution.status in {"resolved", "noop"}
        )

    @property
    def resolved_changed_groups(self) -> int:
        return sum(1 for show in self.shows for group in show.groups if group.resolution.changed)

    @property
    def unresolved_groups(self) -> int:
        return sum(
            1 for show in self.shows for group in show.groups if group.resolution.status == "unresolved"
        )

    @property
    def dropped_rows(self) -> int:
        return sum(show.dropped_rows for show in self.shows)

    @property
    def after_cast_rows(self) -> int:
        return self.total_cast_rows - self.dropped_rows


def _front_matter(text: str) -> str | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end < 0:
        return None
    return text[4:end]


def _front_scalar(front: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}:\s*(.+?)\s*$", front, re.MULTILINE)
    return _scalar(match.group(1)) if match else None


def _front_sources(front: str) -> tuple[str, ...]:
    match = re.search(r"^sources:\s*$", front, re.MULTILINE)
    if not match:
        return ()
    end = re.search(r"^[A-Za-z_][\w-]*:\s*", front[match.end() :], re.MULTILINE)
    block = front[match.end() : match.end() + end.start()] if end else front[match.end() :]
    return tuple(
        value
        for value in re.findall(r"^\s*-\s+id:\s*\"?([^\"\n]+)\"?\s*$", block, re.MULTILINE)
        if value
    )


def read_show(path: Path) -> ShowDocument | None:
    """Read one production's cast block without parsing the whole record."""

    text = path.read_text(encoding="utf-8")
    front = _front_matter(text)
    if front is None:
        return None
    lines = text.splitlines(keepends=True)
    cast_line = None
    for index, line in enumerate(lines):
        if line.rstrip("\r\n") == "  cast:" or line.rstrip("\r\n").startswith("  cast: []"):
            cast_line = index
            break
    if cast_line is None:
        return ShowDocument(
            path=path,
            lines=lines,
            show_id=_front_scalar(front, "id"),
            title=_front_scalar(front, "title"),
            slug=_front_scalar(front, "slug"),
            sources=_front_sources(front),
            cast=[],
            cast_line=-1,
            cast_end=-1,
        )

    cast_end = len(lines)
    for index in range(cast_line + 1, len(lines)):
        content = lines[index].rstrip("\r\n")
        if re.match(r"^ {0,2}[A-Za-z_][\w-]*:", content) or content == "---":
            cast_end = index
            break

    starts = [
        index
        for index in range(cast_line + 1, cast_end)
        if lines[index].startswith("    - ")
    ]
    rows: list[CastRow] = []
    for order, start in enumerate(starts):
        end = starts[order + 1] if order + 1 < len(starts) else cast_end
        fields: dict[str, Any] = {}
        for line in lines[start:end]:
            content = line.rstrip("\r\n")
            if content.startswith("    - "):
                content = content[6:]
            elif content.startswith("      "):
                content = content[6:]
            else:
                continue
            key, separator, value = content.partition(":")
            if not separator:
                continue
            if key.strip() in {"character", "performer", "person_id", "billing", "start", "end", "note"}:
                fields[key.strip()] = _scalar(value)
        rows.append(
            CastRow(
                index=order,
                character=str(fields.get("character") or ""),
                performer=str(fields.get("performer") or ""),
                person_id=str(fields["person_id"]) if fields.get("person_id") is not None else None,
                billing=fields.get("billing"),
                start=fields.get("start"),
                end=fields.get("end"),
                note=fields.get("note"),
                line_start=start,
                line_end=end,
            )
        )

    return ShowDocument(
        path=path,
        lines=lines,
        show_id=_front_scalar(front, "id"),
        title=_front_scalar(front, "title"),
        slug=_front_scalar(front, "slug"),
        sources=_front_sources(front),
        cast=rows,
        cast_line=cast_line,
        cast_end=cast_end,
    )


def load_playbill_credits(cache_dir: Path, show_id: str | None) -> tuple[dict[str, Any] | None, Path | None]:
    """Load the per-production Playbill credits cache, if one exists."""

    if not show_id:
        return None, None
    candidates: list[str] = []
    match = re.fullmatch(r"bway-(\d+)", show_id)
    if match:
        candidates.append(match.group(1))
    candidates.append(show_id)
    for candidate in candidates:
        path = cache_dir / f"{candidate}.json.gz"
        if path.is_file():
            try:
                return json.load(gzip.open(path, "rt", encoding="utf-8")), path
            except (OSError, json.JSONDecodeError, KeyError):
                return None, path
    return None, None


def playbill_roles_by_name(payload: dict[str, Any] | None) -> dict[str, tuple[str, ...]]:
    """Index Playbill cast roles by normalised performer name.

    A name is present even when Playbill records no roles for that performer:
    that distinction lets the report say "source has the person but not the
    role" instead of "no source at all".
    """

    index: dict[str, list[str]] = {}
    if not payload:
        return {}
    for credit in payload.get("cast") or []:
        if not isinstance(credit, dict):
            continue
        key = name_key(credit.get("name"))
        bucket = index.setdefault(key, [])
        for role in credit.get("roles") or []:
            if role and role not in bucket:
                bucket.append(role)
    return {key: tuple(roles) for key, roles in index.items()}


def _covers(row: CastRow, source_role: str) -> bool:
    row_parts = role_parts(row.character)
    source_parts = role_parts(source_role)
    if not row_parts or not source_parts:
        return False
    if normalize_role(row.character) == normalize_role(source_role):
        return True
    if row_parts == source_parts:
        return True
    if row_parts <= source_parts or source_parts <= row_parts:
        return True
    row_base = _base_parts(row.character)
    source_base = _base_parts(source_role)
    row_quals = _qualifiers(row.character)
    source_quals = _qualifiers(source_role)
    if row_base and row_base <= source_base and row_quals <= source_quals:
        return True
    if source_base and source_base <= row_base and source_quals <= row_quals:
        return True
    return False


def _match_score(row: CastRow, source_role: str) -> int:
    row_parts = role_parts(row.character)
    source_parts = role_parts(source_role)
    score = 0
    if normalize_role(row.character) == normalize_role(source_role):
        score += 100
    if row_parts == source_parts:
        score += 50
    if row_parts <= source_parts:
        score += 20
    if source_parts <= row_parts:
        score += 10
    if not is_generic_role(row.character):
        score += 5
    return score - abs(len(row_parts - source_parts))


def _exact_match(row: CastRow, source_role: str) -> bool:
    return normalize_role(row.character) == normalize_role(
        source_role
    ) or role_parts(row.character) == role_parts(source_role)


def _reason_source(
    performer: str,
    source_roles: tuple[str, ...],
    cache_path: Path | None,
    name_present: bool,
) -> str:
    if cache_path is None:
        return "no Playbill credits cache for this production"
    if not name_present:
        return f"performer not found in Playbill cast ({performer})"
    if not source_roles:
        return "Playbill records the performer but not their role"
    return ""


def resolve_group(
    rows: Iterable[CastRow],
    source_roles: Iterable[str],
) -> Resolution:
    """Return which rows to keep, using only source-backed role evidence."""

    rows = list(rows)
    source_roles = [role for role in dict.fromkeys(source_roles) if role]
    if not source_roles:
        return Resolution(status="unresolved", reason="no Playbill role evidence")

    source_union: set[str] = set()
    for role in source_roles:
        source_union |= role_parts(role)

    # Prefer the smallest honest representation.  If Playbill names every
    # role separately and the file has a row for each, keep those rows; this
    # preserves legitimate multi-role billing.  Otherwise a single combined
    # row that covers the same roles is the least duplicative option.
    exact_choices: list[int] = []
    all_exact = True
    for source_role in source_roles:
        candidates = [
            position
            for position, row in enumerate(rows)
            if _exact_match(row, source_role)
        ]
        if not candidates:
            all_exact = False
            break
        best = max(
            candidates,
            key=lambda position: (
                normalize_role(rows[position].character) == normalize_role(source_role),
                not is_generic_role(rows[position].character),
                len(role_parts(rows[position].character)),
                -position,
            ),
        )
        exact_choices.append(best)

    if all_exact:
        keep_positions = sorted(set(exact_choices))
        reason = (
            f"kept {len(keep_positions)} exact source-backed row(s) "
            f"for {len(source_roles)} Playbill role(s)"
        )
    else:
        combined = [
            position
            for position, row in enumerate(rows)
            if all(_covers(row, role) for role in source_roles)
            and role_parts(row.character) <= source_union
        ]
        if combined:
            best = max(
                combined,
                key=lambda position: (
                    role_parts(rows[position].character) == source_union,
                    not is_generic_role(rows[position].character),
                    sum(_match_score(rows[position], role) for role in source_roles),
                    len(role_parts(rows[position].character)),
                    -position,
                ),
            )
            keep_positions = [best]
            reason = "kept one combined row that covers every Playbill role"
        else:
            chosen: list[int] = []
            for source_role in source_roles:
                candidates = [
                    position
                    for position, row in enumerate(rows)
                    if _covers(row, source_role)
                ]
                if not candidates:
                    return Resolution(
                        status="unresolved",
                        reason=f"Playbill role not found in cast rows: {source_role}",
                    )
                best = max(
                    candidates,
                    key=lambda position: (
                        _match_score(rows[position], source_role),
                        not is_generic_role(rows[position].character),
                        len(role_parts(rows[position].character)),
                        -position,
                    ),
                )
                chosen.append(best)
            keep_positions = sorted(set(chosen))
            reason = f"kept {len(keep_positions)} row(s) for {len(source_roles)} Playbill role(s)"

    keep_set = set(keep_positions)
    keep_union: set[str] = set()
    for position in keep_set:
        keep_union |= role_parts(rows[position].character)

    # Refuse to remove unsupported information.  A dropped row must be
    # generic (with a specific row retained), a fragment of a kept row, or an
    # exact duplicate of a Playbill role.
    for position, row in enumerate(rows):
        if position in keep_set:
            continue
        if is_generic_role(row.character):
            if any(not is_generic_role(rows[index].character) for index in keep_set):
                continue
            return Resolution(
                status="unresolved",
                reason="generic row cannot be dropped without a specific source-backed row",
            )
        row_parts = role_parts(row.character)
        row_base = _base_parts(row.character)
        row_quals = _qualifiers(row.character)
        row_text = normalize_role(row.character)
        keep_base: set[str] = set()
        keep_quals: set[str] = set()
        for index in keep_set:
            keep_base |= _base_parts(rows[index].character)
            keep_quals |= _qualifiers(rows[index].character)
        source_base: set[str] = set()
        source_quals: set[str] = set()
        for role in source_roles:
            source_base |= _base_parts(role)
            source_quals |= _qualifiers(role)
        covered = bool(row_parts and row_parts <= keep_union)
        if not covered and row_base and row_base <= (keep_base | source_base):
            if not row_quals or row_quals <= (keep_quals | source_quals):
                covered = True
        if not covered:
            for index in keep_set:
                kept = rows[index]
                if row_text == normalize_role(kept.character):
                    covered = True
                    break
                kept_parts = role_parts(kept.character)
                if row_parts and kept_parts and (row_parts <= kept_parts or kept_parts <= row_parts):
                    covered = True
                    break
        if not covered and any(
            row_text == normalize_role(role) or row_parts == role_parts(role)
            for role in source_roles
        ):
            covered = True
        if not covered:
            return Resolution(
                status="unresolved",
                reason=f"dropped row is not a duplicate or fragment: {row.character}",
            )

    dropped = tuple(rows[position].index for position in range(len(rows)) if position not in keep_set)
    kept = tuple(sorted(rows[position].index for position in keep_set))
    if not dropped:
        return Resolution(status="noop", keep_indices=kept, reason=reason)
    return Resolution(
        status="resolved",
        keep_indices=kept,
        drop_indices=dropped,
        reason=reason,
    )

def group_categories(rows: Iterable[CastRow]) -> tuple[str, ...]:
    """Return the duplicate categories a same-person group belongs to."""

    rows = list(rows)
    if len(rows) < 2:
        return ()
    categories: set[str] = set()
    normalized = [normalize_role(row.character) for row in rows]
    generic = [is_generic_role(row.character) for row in rows]
    parts = [role_parts(row.character) for row in rows]

    if len(set(normalized)) < len(normalized):
        categories.add("exact")
    if any(generic) and not all(generic):
        categories.add("generic")
    for left in range(len(rows)):
        for right in range(left + 1, len(rows)):
            if normalized[left] == normalized[right]:
                continue
            if generic[left] or generic[right]:
                continue
            if parts[left] and parts[right] and (
                parts[left] <= parts[right] or parts[right] <= parts[left]
            ):
                categories.add("alias")
    return tuple(sorted(categories))


def duplicate_groups(rows: Iterable[CastRow]) -> dict[tuple[str, str], list[CastRow]]:
    groups: dict[tuple[str, str], list[CastRow]] = defaultdict(list)
    for row in rows:
        groups[row.group_key].append(row)
    return {key: group for key, group in groups.items() if len(group) > 1 and group_categories(group)}


def audit_document(
    document: ShowDocument,
    source_index: dict[str, tuple[str, ...]] | None = None,
    cache_path: Path | None = None,
    official_html: bool = False,
) -> ShowAudit:
    """Audit one parsed production against its Playbill role evidence."""

    source_index = source_index or {}
    audit = ShowAudit(
        path=document.path,
        show_id=document.show_id,
        title=document.title,
        before_rows=len(document.cast),
    )
    cast_names = {name_key(item.performer) for item in document.cast if name_key(item.performer)}
    source_names = set(source_index)
    cache_mismatch = False
    if len(cast_names) >= 3 and len(source_names) >= 3:
        overlap = len(cast_names & source_names) / min(len(cast_names), len(source_names))
        cache_mismatch = overlap < 0.2
    for rows in duplicate_groups(document.cast).values():
        performer = rows[0].performer
        key = name_key(performer)
        source_roles = source_index.get(key, ())
        name_present = key in source_index
        if cache_mismatch:
            resolution = Resolution(
                status="unresolved",
                reason="Playbill credits cache does not match this production's cast",
            )
        else:
            resolution = resolve_group(rows, source_roles)
        reason = resolution.reason
        if resolution.status == "unresolved" and not cache_mismatch and not source_roles:
            reason = _reason_source(performer, source_roles, cache_path, name_present) or reason
        audit.groups.append(
            GroupAudit(
                show=document.path,
                performer=performer,
                person_id=rows[0].person_id,
                rows=tuple(rows),
                categories=group_categories(rows),
                resolution=Resolution(
                    status=resolution.status,
                    keep_indices=resolution.keep_indices,
                    drop_indices=resolution.drop_indices,
                    reason=reason,
                ),
                playbill_roles=tuple(source_roles),
                cache_path=str(cache_path) if cache_path else None,
                official_html=official_html,
                front_sources=document.sources,
            )
        )
    return audit


def audit_shows(
    shows_dir: Path,
    cache_dir: Path,
    official_dir: Path | None = None,
    *,
    show_filter: str | None = None,
    limit: int | None = None,
) -> AuditResult:
    """Audit every production that has a Playbill cache available."""

    paths = sorted(shows_dir.glob("*/*.md"))
    if show_filter:
        needle = show_filter.casefold()
        paths = [
            path
            for path in paths
            if needle in path.name.casefold()
            or needle in path.stem.casefold()
            or needle in str(path.parent.name).casefold()
        ]
    if limit:
        paths = paths[:limit]

    audits: list[ShowAudit] = []
    total_cast_rows = 0
    category_groups: dict[str, int] = defaultdict(int)
    category_shows: dict[str, int] = defaultdict(int)

    for path in paths:
        document = read_show(path)
        if document is None:
            continue
        total_cast_rows += len(document.cast)
        payload, cache_path = load_playbill_credits(cache_dir, document.show_id)
        official = bool(
            official_dir and document.show_id and (official_dir / f"{document.show_id}.html.gz").is_file()
        )
        audit = audit_document(
            document,
            source_index=playbill_roles_by_name(payload),
            cache_path=cache_path,
            official_html=official,
        )
        if audit.groups:
            audits.append(audit)
            for category in {cat for group in audit.groups for cat in group.categories}:
                category_shows[category] += 1
            for group in audit.groups:
                for category in group.categories:
                    category_groups[category] += 1

    return AuditResult(
        shows=audits,
        total_shows=len(paths),
        total_cast_rows=total_cast_rows,
        category_groups=dict(sorted(category_groups.items())),
        category_shows=dict(sorted(category_shows.items())),
    )


def _front_matter_from_text(text: str) -> str | None:
    return _front_matter(text)


def _cell(value: str) -> str:
    return (value or "").replace("|", "\\|").strip()


def cast_table_lines(cast: Iterable[CastRow]) -> list[str]:
    """Render the body's ``## Cast`` table exactly as the site renderer does."""

    rows = list(cast)
    if not rows:
        return ["## Cast", "", "No cast credits recorded.", ""]
    lines = ["## Cast", "", "| Character | Performer |", "| --- | --- |"]
    for row in sorted(rows, key=lambda item: (item.character.lower(), item.person_id or "")):
        lines.append(f"| {_cell(row.character)} | {_cell(row.performer)} |")
    lines.append("")
    lines.append("Roles are alphabetical; the source does not preserve billing order.")
    lines.append("")
    return lines


def sync_cast_body(text: str, cast: Iterable[CastRow]) -> str:
    """Replace only the body's cast table, leaving every other section alone."""

    boundary = text.find("\n---\n", 4)
    if boundary < 0:
        return text
    body_start = boundary + len("\n---\n")
    body = text[body_start:]
    start = body.find("## Cast\n")
    if start < 0 or (start > 0 and body[start - 1] != "\n"):
        return text
    end = body.find("\n## ", start + 1)
    if end < 0:
        end = len(body)
    replacement = "\n".join(cast_table_lines(cast))
    return text[:body_start] + body[:start] + replacement + body[end:]


def apply_drops_to_text(text: str, drop_indices: Iterable[int], document: ShowDocument) -> str:
    """Remove cast items by parsed index, preserving every other byte."""

    remove: set[int] = set(drop_indices)
    line_numbers: set[int] = set()
    for index in remove:
        row = document.cast[index]
        line_numbers.update(range(row.line_start, row.line_end))
    kept_lines = [line for number, line in enumerate(document.lines) if number not in line_numbers]
    new_text = "".join(kept_lines)
    new_front = _front_matter_from_text(new_text)
    if new_front is None:
        raise ValueError(f"{document.path}: edit removed the front matter boundary")
    if len(kept_lines) == len(document.lines):
        raise ValueError(f"{document.path}: no lines were removed")
    return new_text


def validate_changed_text(
    text: str,
    expected_cast_rows: int,
    schema: dict[str, Any] | None = None,
) -> list[str]:
    """Validate a rewritten record's YAML and (optionally) its JSON schema."""

    import yaml

    errors: list[str] = []
    front = _front_matter_from_text(text)
    if front is None:
        return ["missing or unterminated front matter"]
    try:
        data = yaml.safe_load(front)
    except yaml.YAMLError as error:  # pragma: no cover - defensive
        return [f"YAML error: {error}"]
    if not isinstance(data, dict):
        return ["front matter is not a mapping"]
    cast = ((data.get("people") or {}).get("cast") or [])
    if len(cast) != expected_cast_rows:
        errors.append(f"cast row count is {len(cast)}, expected {expected_cast_rows}")
    if schema is not None:
        from broadway_charts.monthly import validate_front_matter

        errors.extend(validate_front_matter(data, schema))
    return errors


def apply_audit(
    result: AuditResult,
    *,
    dry_run: bool = True,
    validate: bool = True,
    schema_path: Path | None = None,
) -> list[tuple[Path, int, int]]:
    """Apply resolved decisions, returning (path, before, after) per show."""

    schema = None
    if validate and schema_path is not None and schema_path.is_file():
        schema = json.loads(schema_path.read_text(encoding="utf-8"))

    changed: list[tuple[Path, int, int]] = []
    for audit in result.shows:
        if not audit.changes:
            continue
        document = read_show(audit.path)
        if document is None:
            raise ValueError(f"{audit.path}: could not re-read production")
        if len(document.cast) != audit.before_rows:
            raise ValueError(
                f"{audit.path}: cast count changed since audit "
                f"({len(document.cast)} != {audit.before_rows})"
            )
        drop_indices = sorted(
            {
                index
                for group in audit.changes
                for index in group.resolution.drop_indices
            }
        )
        # Verify the rows we are about to remove are still the audited rows.
        for group in audit.changes:
            for index in group.resolution.drop_indices:
                row = document.cast[index]
                expected = next(row for row in group.rows if row.index == index)
                if (row.character, row.performer) != (expected.character, expected.performer):
                    raise ValueError(f"{audit.path}: cast rows changed since audit at index {index}")
        new_text = apply_drops_to_text(document.text, drop_indices, document)
        drop_set = set(drop_indices)
        kept_rows = [row for row in document.cast if row.index not in drop_set]
        new_text = sync_cast_body(new_text, kept_rows)
        expected_rows = audit.before_rows - len(drop_indices)
        if validate:
            errors = validate_changed_text(new_text, expected_rows, schema)
            if errors:
                raise ValueError(f"{audit.path}: validation failed: {'; '.join(errors)}")
        if not dry_run:
            temporary = audit.path.with_suffix(audit.path.suffix + ".tmp")
            temporary.write_text(new_text, encoding="utf-8")
            temporary.replace(audit.path)
        changed.append((audit.path, audit.before_rows, expected_rows))
    return changed


def _characters(rows: Iterable[CastRow], indices: Iterable[int]) -> list[str]:
    by_index = {row.index: row for row in rows}
    return [by_index[index].character for index in indices if index in by_index]


def group_examples(result: AuditResult, limit: int = 50) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    for audit in result.shows:
        for group in audit.changes:
            if len(examples) >= limit:
                return examples
            examples.append(
                {
                    "show": audit.path.name,
                    "show_id": audit.show_id,
                    "performer": group.performer,
                    "person_id": group.person_id,
                    "kept": _characters(group.rows, group.resolution.keep_indices),
                    "dropped": _characters(group.rows, group.resolution.drop_indices),
                    "playbill_roles": list(group.playbill_roles),
                    "reason": group.resolution.reason,
                    "categories": list(group.categories),
                }
            )
    return examples


def unresolved_examples(result: AuditResult, limit: int = 50) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    for audit in result.shows:
        for group in audit.groups:
            if group.resolution.status != "unresolved":
                continue
            if len(examples) >= limit:
                return examples
            examples.append(
                {
                    "show": audit.path.name,
                    "show_id": audit.show_id,
                    "performer": group.performer,
                    "person_id": group.person_id,
                    "rows": [row.character for row in group.rows],
                    "reason": group.resolution.reason,
                    "playbill_roles": list(group.playbill_roles),
                    "cache_path": group.cache_path,
                    "official_html": group.official_html,
                }
            )
    return examples


def unresolved_reasons(result: AuditResult) -> dict[str, int]:
    reasons: dict[str, int] = defaultdict(int)
    for audit in result.shows:
        for group in audit.groups:
            if group.resolution.status == "unresolved":
                reasons[group.resolution.reason] += 1
    return dict(sorted(reasons.items(), key=lambda item: (-item[1], item[0])))


def report_payload(result: AuditResult, root: Path | None = None) -> dict[str, Any]:
    """Build the machine-readable report used by the CLI and campaign notes."""

    def display(path: Path) -> str:
        if root is not None:
            try:
                return str(path.relative_to(root))
            except ValueError:
                pass
        return str(path)

    shows = []
    for audit in result.shows:
        if not audit.groups:
            continue
        shows.append(
            {
                "path": display(audit.path),
                "show_id": audit.show_id,
                "title": audit.title,
                "before_cast_rows": audit.before_rows,
                "after_cast_rows": audit.after_rows,
                "groups": [
                    {
                        "performer": group.performer,
                        "person_id": group.person_id,
                        "rows": [row.character for row in group.rows],
                        "categories": list(group.categories),
                        "status": group.resolution.status,
                        "keep": _characters(group.rows, group.resolution.keep_indices),
                        "drop": _characters(group.rows, group.resolution.drop_indices),
                        "reason": group.resolution.reason,
                        "playbill_roles": list(group.playbill_roles),
                        "cache": group.cache_path,
                        "official_html": group.official_html,
                    }
                    for group in audit.groups
                ],
            }
        )
    return {
        "before": {
            "productions_scanned": result.total_shows,
            "cast_rows": result.total_cast_rows,
            "affected_productions": result.affected_shows,
            "duplicate_groups": result.duplicate_groups,
            "category_groups": result.category_groups,
            "category_productions": result.category_shows,
        },
        "after": {
            "cast_rows": result.after_cast_rows,
            "rows_removed": result.dropped_rows,
            "changed_productions": result.changed_shows,
            "resolved_groups": result.resolved_groups,
            "unresolved_groups": result.unresolved_groups,
        },
        "unresolved_reasons": unresolved_reasons(result),
        "shows": shows,
    }
