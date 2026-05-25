#!/usr/bin/env python3
"""Collect an Excel-ready Stage 0 literature survey from scholarly APIs.

The collector is intentionally conservative: it gathers candidate papers and
metadata for human review, but it does not certify novelty or make claims.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
PROTOCOL_VERSION = "stage0-literature-survey-v0.1"
S2_BASE = "https://api.semanticscholar.org/graph/v1"
CROSSREF_BASE = "https://api.crossref.org/v1"
ARXIV_BASE = "https://export.arxiv.org/api/query"


@dataclass
class SurveyPaper:
    paper_id: str = ""
    doi: str = ""
    title: str = ""
    year: int | None = None
    venue: str = ""
    journal: str = ""
    authors: list[str] = field(default_factory=list)
    abstract: str = ""
    citation_count: int | None = None
    influential_citation_count: int | None = None
    publication_types: list[str] = field(default_factory=list)
    url: str = ""
    open_access_pdf: str = ""
    source_stage: str = ""
    source_query: str = ""
    match_quality: str = "unscreened"
    q1_status: str = "unknown"
    sjr: str = ""
    impact_factor: str = ""
    gap_clue_terms: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class ReferenceEdge:
    source_paper_id: str
    cited_paper_id: str
    source_title: str
    cited_title: str


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def normalize_doi(value: str | None) -> str:
    doi = clean(value).lower()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)
    doi = re.sub(r"^doi:\s*", "", doi)
    return doi


def normalize_issn(value: str | None) -> str:
    return re.sub(r"[^0-9xX]", "", value or "").upper()


def normalize_title(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def resolve_output_dir(config: dict[str, Any]) -> Path:
    raw = Path(config.get("output_dir", "literature_survey_automation/runs/default"))
    resolved = raw.resolve() if raw.is_absolute() else (ROOT / raw).resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise SystemExit(f"output_dir must stay under research_idea_tool/: {raw}") from exc
    return resolved


def trace(trace_path: Path, stage: str, status: str, **details: Any) -> None:
    event = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "stage": stage,
        "status": status,
        **details,
    }
    with trace_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


class RateLimiter:
    def __init__(self, intervals: dict[str, float]) -> None:
        self.intervals = intervals
        self.last_request: dict[str, float] = {}

    def wait(self, provider: str) -> None:
        interval = self.intervals.get(provider, 0.0)
        last = self.last_request.get(provider, 0.0)
        delay = interval - (time.monotonic() - last)
        if delay > 0:
            time.sleep(delay)
        self.last_request[provider] = time.monotonic()


class HttpClient:
    def __init__(self, cache_dir: Path, config: dict[str, Any], trace_path: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.config = config
        self.trace_path = trace_path
        self.limiter = RateLimiter({"s2": 1.05, "crossref": 0.12, "arxiv": 3.05})
        self.max_requests = int(config.get("max_requests", 0) or 0)
        self.request_count = 0

    def get_json(self, provider: str, url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        raw = self.get_bytes(provider, url, headers=headers)
        return json.loads(raw.decode("utf-8", errors="replace"))

    def get_bytes(self, provider: str, url: str, headers: dict[str, str] | None = None) -> bytes:
        key = hashlib.sha256(f"{provider}\n{url}".encode("utf-8")).hexdigest()
        cache_path = self.cache_dir / f"{provider}_{key}.bin"
        if cache_path.exists() and not self.config.get("refresh_cache", False):
            return cache_path.read_bytes()
        if self.max_requests and self.request_count >= self.max_requests:
            raise RuntimeError(f"max_requests reached ({self.max_requests})")
        self.limiter.wait(provider)
        self.request_count += 1
        req = urllib.request.Request(url, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504):
                retry_after = int(exc.headers.get("Retry-After", "5") or "5")
                time.sleep(max(retry_after, 5))
                try:
                    with urllib.request.urlopen(req, timeout=45) as resp:
                        data = resp.read()
                except urllib.error.HTTPError as retry_exc:
                    raise RuntimeError(f"{provider} HTTP {retry_exc.code} after retry") from retry_exc
            else:
                raise
        cache_path.write_bytes(data)
        trace(self.trace_path, "http", "fetched", provider=provider, requests=self.request_count)
        return data


def s2_headers() -> dict[str, str]:
    headers = {"User-Agent": "research-idea-tool/0.1"}
    api_key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    if api_key:
        headers["x-api-key"] = api_key
    return headers


def contact_email(config: dict[str, Any]) -> str:
    return clean(config.get("contact_email") or os.environ.get("CONTACT_EMAIL"))


def s2_fields() -> str:
    return ",".join(
        [
            "paperId",
            "externalIds",
            "title",
            "abstract",
            "year",
            "publicationDate",
            "authors",
            "venue",
            "publicationVenue",
            "journal",
            "citationCount",
            "influentialCitationCount",
            "publicationTypes",
            "fieldsOfStudy",
            "openAccessPdf",
            "url",
        ]
    )


def paper_from_s2(obj: dict[str, Any], source_stage: str, source_query: str) -> SurveyPaper:
    external = obj.get("externalIds") or {}
    journal_obj = obj.get("journal") or {}
    oa = obj.get("openAccessPdf") or {}
    publication_venue = obj.get("publicationVenue") or {}
    venue = clean(obj.get("venue") or publication_venue.get("name"))
    journal = clean(journal_obj.get("name") or venue)
    return SurveyPaper(
        paper_id=clean(obj.get("paperId")),
        doi=normalize_doi(external.get("DOI")),
        title=clean(obj.get("title")),
        year=int(obj["year"]) if obj.get("year") else None,
        venue=venue,
        journal=journal,
        authors=[clean(a.get("name")) for a in obj.get("authors", []) if clean(a.get("name"))],
        abstract=clean(obj.get("abstract")),
        citation_count=obj.get("citationCount"),
        influential_citation_count=obj.get("influentialCitationCount"),
        publication_types=[clean(x) for x in obj.get("publicationTypes") or [] if clean(x)],
        url=clean(obj.get("url")),
        open_access_pdf=clean(oa.get("url")),
        source_stage=source_stage,
        source_query=source_query,
    )


def search_s2(client: HttpClient, query: str, config: dict[str, Any]) -> list[SurveyPaper]:
    limit = int(config.get("per_query_limit", 20))
    year_from = int(config.get("year_from", 2013))
    params = {
        "query": query,
        "limit": str(limit),
        "fields": s2_fields(),
        "publicationDateOrYear": f"{year_from}:",
    }
    url = f"{S2_BASE}/paper/search?{urllib.parse.urlencode(params)}"
    payload = client.get_json("s2", url, headers=s2_headers())
    return [paper_from_s2(item, "semantic_scholar_keyword", query) for item in payload.get("data", [])]


def get_s2_references(client: HttpClient, paper: SurveyPaper, config: dict[str, Any]) -> tuple[list[SurveyPaper], list[ReferenceEdge]]:
    if not paper.paper_id:
        return [], []
    limit = int(config.get("references_per_seed", 50))
    cited_fields = ",".join(f"citedPaper.{field_name}" for field_name in s2_fields().split(","))
    fields = f"contexts,intents,isInfluential,{cited_fields}"
    params = {"limit": str(limit), "fields": fields}
    url = f"{S2_BASE}/paper/{urllib.parse.quote(paper.paper_id, safe='')}/references?{urllib.parse.urlencode(params)}"
    payload = client.get_json("s2", url, headers=s2_headers())
    papers: list[SurveyPaper] = []
    edges: list[ReferenceEdge] = []
    for item in payload.get("data") or []:
        cited = item.get("citedPaper") or {}
        if not cited.get("title"):
            continue
        cited_paper = paper_from_s2(cited, "semantic_scholar_reference", paper.title)
        papers.append(cited_paper)
        edges.append(
            ReferenceEdge(
                source_paper_id=paper.paper_id,
                cited_paper_id=cited_paper.paper_id,
                source_title=paper.title,
                cited_title=cited_paper.title,
            )
        )
    return papers, edges


def get_s2_by_doi(client: HttpClient, doi: str) -> SurveyPaper | None:
    fields = s2_fields()
    url = f"{S2_BASE}/paper/DOI:{urllib.parse.quote(doi, safe='')}?{urllib.parse.urlencode({'fields': fields})}"
    try:
        payload = client.get_json("s2", url, headers=s2_headers())
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    return paper_from_s2(payload, "seed_doi", doi)


def search_arxiv(client: HttpClient, query: str, config: dict[str, Any]) -> list[SurveyPaper]:
    max_results = int(config.get("arxiv_per_query_limit", 10))
    params = {
        "search_query": f"all:{query}",
        "start": "0",
        "max_results": str(max_results),
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    raw = client.get_bytes("arxiv", f"{ARXIV_BASE}?{urllib.parse.urlencode(params)}")
    root = ET.fromstring(raw)
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    papers: list[SurveyPaper] = []
    for entry in root.findall("atom:entry", ns):
        title = clean(entry.findtext("atom:title", default="", namespaces=ns))
        abstract = clean(entry.findtext("atom:summary", default="", namespaces=ns))
        published = clean(entry.findtext("atom:published", default="", namespaces=ns))
        year = int(published[:4]) if re.match(r"\d{4}", published) else None
        authors = [clean(a.findtext("atom:name", default="", namespaces=ns)) for a in entry.findall("atom:author", ns)]
        paper_url = clean(entry.findtext("atom:id", default="", namespaces=ns))
        doi = normalize_doi(entry.findtext("arxiv:doi", default="", namespaces=ns))
        papers.append(
            SurveyPaper(
                paper_id=paper_url.rsplit("/", 1)[-1],
                doi=doi,
                title=title,
                year=year,
                venue="arXiv",
                journal="arXiv",
                authors=[a for a in authors if a],
                abstract=abstract,
                url=paper_url,
                source_stage="arxiv_keyword",
                source_query=query,
            )
        )
    return papers


def enrich_crossref(client: HttpClient, paper: SurveyPaper, config: dict[str, Any]) -> None:
    if not paper.doi:
        return
    email = contact_email(config)
    params = {"mailto": email} if email else {}
    url = f"{CROSSREF_BASE}/works/{urllib.parse.quote(paper.doi, safe='')}"
    if params:
        url += f"?{urllib.parse.urlencode(params)}"
    headers = {"User-Agent": f"research-idea-tool/0.1 (mailto:{email})" if email else "research-idea-tool/0.1"}
    try:
        payload = client.get_json("crossref", url, headers=headers)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return
        raise
    msg = payload.get("message") or {}
    if not paper.journal:
        paper.journal = clean(" ".join(msg.get("container-title") or []))
    if not paper.venue:
        paper.venue = paper.journal
    if not paper.year:
        parts = ((msg.get("published-print") or msg.get("published-online") or msg.get("issued") or {}).get("date-parts") or [])
        if parts and parts[0]:
            paper.year = int(parts[0][0])
    if not paper.url:
        paper.url = clean(msg.get("URL"))
    if not paper.publication_types and msg.get("type"):
        paper.publication_types = [clean(msg.get("type"))]


def load_scimago(path: str | None) -> dict[str, dict[str, str]]:
    if not path:
        return {}
    csv_path = Path(path)
    if not csv_path.exists():
        raise SystemExit(f"SCImago CSV not found: {csv_path}")
    text = csv_path.read_text(encoding="utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    rows = list(csv.DictReader(text.splitlines(), dialect=dialect))
    index: dict[str, dict[str, str]] = {}
    for row in rows:
        lowered = {k.lower().strip(): v for k, v in row.items() if k}
        title = lowered.get("title") or lowered.get("source title") or lowered.get("journal")
        issn = lowered.get("issn") or lowered.get("issns")
        if title:
            index[f"title:{normalize_title(title)}"] = lowered
        if issn:
            for part in re.split(r"[,; ]+", issn):
                key = normalize_issn(part)
                if key:
                    index[f"issn:{key}"] = lowered
    return index


def apply_journal_metrics(paper: SurveyPaper, scimago: dict[str, dict[str, str]]) -> None:
    if not scimago:
        return
    candidates = []
    if paper.journal:
        candidates.append(f"title:{normalize_title(paper.journal)}")
    if paper.venue:
        candidates.append(f"title:{normalize_title(paper.venue)}")
    row = next((scimago[key] for key in candidates if key in scimago), None)
    if not row:
        return
    quartile = row.get("sjr best quartile") or row.get("best quartile") or row.get("quartile")
    paper.q1_status = clean(quartile) or "unknown"
    paper.sjr = clean(row.get("sjr"))
    paper.impact_factor = clean(
        row.get("impact factor")
        or row.get("journal impact factor")
        or row.get("jif")
        or row.get("if")
    )


GAP_PATTERNS = {
    "baseline": r"\bbaseline\b|\bcomparator\b|\bcomparison\b",
    "control": r"\bcontrol\b|\bconfound\b|\bablation\b",
    "robustness": r"\brobust\b|\bsensitivity\b|\bnoise\b|\bdisorder\b|\bdephasing\b",
    "mechanism": r"\bmechanism\b|\bexplain\b|\bunderlying\b",
    "limitation": r"\blimitation\b|\blimited\b|\bhowever\b|\bbut\b|\bfuture work\b",
    "metric": r"\bmetric\b|\bmeasure\b|\bergotropy\b|\bcapacity\b|\bpower\b",
}


def tag_gap_clues(paper: SurveyPaper) -> None:
    haystack = f"{paper.title} {paper.abstract}".lower()
    paper.gap_clue_terms = [name for name, pattern in GAP_PATTERNS.items() if re.search(pattern, haystack)]


def dedupe(papers: list[SurveyPaper]) -> list[SurveyPaper]:
    seen: dict[str, SurveyPaper] = {}
    for paper in papers:
        if paper.doi:
            key = f"doi:{paper.doi}"
        elif paper.paper_id:
            key = f"id:{paper.paper_id}"
        else:
            key = f"title:{normalize_title(paper.title)}:{paper.year or ''}"
        current = seen.get(key)
        if not current:
            seen[key] = paper
            continue
        if len(paper.abstract) > len(current.abstract):
            current.abstract = paper.abstract
        if not current.doi and paper.doi:
            current.doi = paper.doi
        if current.citation_count is None and paper.citation_count is not None:
            current.citation_count = paper.citation_count
        if current.source_stage != paper.source_stage:
            current.notes = clean(f"{current.notes}; also found via {paper.source_stage}")
    return list(seen.values())


def has_required_keywords(paper: SurveyPaper, keywords: list[str], require_all: bool) -> bool:
    if not keywords:
        return True
    haystack = f"{paper.title} {paper.abstract}".lower()
    matches = [kw.lower() in haystack for kw in keywords]
    return all(matches) if require_all else any(matches)


def score_paper(paper: SurveyPaper, config: dict[str, Any]) -> tuple[int, int, int, str]:
    citation_count = int(paper.citation_count or 0)
    has_abstract = 1 if paper.abstract else 0
    source_score = {
        "semantic_scholar_keyword": 4,
        "seed_doi": 4,
        "arxiv_keyword": 3,
        "semantic_scholar_reference": 2,
    }.get(paper.source_stage, 1)
    q1_bonus = 1 if paper.q1_status.upper() == "Q1" else 0
    keyword_bonus = 1 if has_required_keywords(paper, config.get("required_keywords", []), False) else 0
    return (source_score + q1_bonus + keyword_bonus, has_abstract, citation_count, paper.title.lower())


def filter_and_rank(papers: list[SurveyPaper], config: dict[str, Any]) -> list[SurveyPaper]:
    year_from = int(config.get("year_from", 2013))
    require_q1 = bool(config.get("require_q1", False))
    require_all_keywords = bool(config.get("require_all_keywords", False))
    required_keywords = [clean(x) for x in config.get("required_keywords", []) if clean(x)]
    filtered = []
    for paper in papers:
        if paper.year and paper.year < year_from:
            continue
        if require_q1 and paper.q1_status.upper() != "Q1":
            continue
        if required_keywords and not has_required_keywords(paper, required_keywords, require_all_keywords):
            continue
        filtered.append(paper)
    filtered.sort(key=lambda p: score_paper(p, config), reverse=True)
    return filtered


def write_jsonl(path: Path, rows: list[Any]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(asdict(row), ensure_ascii=False, sort_keys=True) + "\n")


def write_csv(path: Path, papers: list[SurveyPaper]) -> None:
    fields = [
        "paper_id",
        "doi",
        "title",
        "year",
        "venue",
        "journal",
        "authors",
        "citation_count",
        "influential_citation_count",
        "publication_types",
        "source_stage",
        "source_query",
        "match_quality",
        "q1_status",
        "sjr",
        "impact_factor",
        "url",
        "open_access_pdf",
        "gap_clue_terms",
        "abstract",
        "notes",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for paper in papers:
            row = asdict(paper)
            row["authors"] = "; ".join(paper.authors)
            row["publication_types"] = "; ".join(paper.publication_types)
            row["gap_clue_terms"] = "; ".join(paper.gap_clue_terms)
            writer.writerow({field: row.get(field, "") for field in fields})


def write_summary(path: Path, config: dict[str, Any], papers: list[SurveyPaper], selected: list[SurveyPaper]) -> None:
    q1_count = sum(1 for p in selected if p.q1_status.upper() == "Q1")
    lines = [
        "# Literature Survey Screening Summary",
        "",
        "This is a Stage 0 survey artifact for candidate discovery, not a novelty verdict.",
        "",
        f"- survey_id: {config.get('survey_id', '')}",
        f"- topic: {config.get('topic', '')}",
        f"- year_from: {config.get('year_from', 2013)}",
        f"- target_count: {config.get('target_count', 50)}",
        f"- collected_before_filtering: {len(papers)}",
        f"- selected_for_review: {len(selected)}",
        f"- selected_q1_matched: {q1_count}",
        f"- semantic_scholar_key_present: {bool(os.environ.get('SEMANTIC_SCHOLAR_API_KEY'))}",
        f"- contact_email_present: {bool(contact_email(config))}",
        "",
        "## Review Notes",
        "",
        "- Q1 and impact-factor fields are only populated when a local journal metrics CSV is supplied.",
        "- The CSV output is Excel-ready and should be manually screened before any candidate is promoted.",
        "- Candidate ideas still require formal G1 novelty before entering the main pipeline.",
    ]
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_gap_clues(path: Path, papers: list[SurveyPaper]) -> None:
    buckets: dict[str, list[SurveyPaper]] = {}
    for paper in papers:
        for clue in paper.gap_clue_terms:
            buckets.setdefault(clue, []).append(paper)
    lines = [
        "# Gap Clues From Survey Metadata",
        "",
        "These are weak screening clues from titles/abstracts only; they are not evidence for novelty.",
        "",
    ]
    for clue in sorted(buckets):
        lines.extend([f"## {clue}", ""])
        for paper in buckets[clue][:10]:
            year = paper.year or "n.d."
            lines.append(f"- {paper.title} ({year})")
        lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_manifest(path: Path, config: dict[str, Any], selected: list[SurveyPaper]) -> None:
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "survey_id": config.get("survey_id", ""),
        "output_dir": str(path.parent).replace("\\", "/"),
        "seed_queries": config.get("seed_queries", []),
        "seed_dois_count": len(config.get("seed_dois", [])),
        "year_from": config.get("year_from", 2013),
        "target_count": config.get("target_count", 50),
        "selected_count": len(selected),
        "formal_novelty_verdict": False,
        "main_pipeline_writes_allowed": False,
    }
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(config: dict[str, Any]) -> Path:
    out_dir = resolve_output_dir(config)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.jsonl"
    trace_path.write_text("", encoding="utf-8")
    client = HttpClient(out_dir / ".cache", config, trace_path)
    trace(trace_path, "run", "start", survey_id=config.get("survey_id", ""))

    papers: list[SurveyPaper] = []
    edges: list[ReferenceEdge] = []
    for input_path in config.get("input_papers_jsonl", []):
        path = Path(input_path)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            raise SystemExit(f"input_papers_jsonl not found: {path}")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            allowed = SurveyPaper.__dataclass_fields__.keys()
            papers.append(SurveyPaper(**{key: obj.get(key) for key in allowed if key in obj}))
    if papers:
        trace(trace_path, "collector", "loaded_input_papers", papers=len(papers))

    use_apis = bool(config.get("use_apis", True))
    if not use_apis:
        trace(trace_path, "collector", "api_collection_skipped")
    if use_apis:
        for doi in config.get("seed_dois", []):
            try:
                paper = get_s2_by_doi(client, normalize_doi(doi))
            except RuntimeError as exc:
                trace(trace_path, "semantic_scholar", "stopped", reason=str(exc))
                break
            if paper:
                papers.append(paper)
        for query in config.get("seed_queries", []):
            try:
                papers.extend(search_s2(client, query, config))
            except RuntimeError as exc:
                trace(trace_path, "semantic_scholar", "stopped", reason=str(exc))
                break
        if config.get("use_arxiv", True):
            for query in config.get("seed_queries", []):
                try:
                    papers.extend(search_arxiv(client, query, config))
                except RuntimeError as exc:
                    trace(trace_path, "arxiv", "stopped", reason=str(exc))
                    break

    papers = dedupe(papers)
    trace(trace_path, "collector", "seed_collection_done", papers=len(papers))

    ref_depth = int(config.get("reference_depth", 1))
    ref_seed_limit = int(config.get("reference_seed_limit", 5))
    if use_apis and ref_depth > 0:
        for paper in papers[:ref_seed_limit]:
            try:
                ref_papers, ref_edges = get_s2_references(client, paper, config)
            except RuntimeError as exc:
                trace(trace_path, "references", "stopped", reason=str(exc))
                break
            papers.extend(ref_papers)
            edges.extend(ref_edges)
    papers = dedupe(papers)
    trace(trace_path, "collector", "reference_collection_done", papers=len(papers), edges=len(edges))

    enrich_limit = int(config.get("crossref_enrich_limit", 50))
    if use_apis and config.get("use_crossref", True):
        for paper in papers[:enrich_limit]:
            try:
                enrich_crossref(client, paper, config)
            except RuntimeError as exc:
                trace(trace_path, "crossref", "stopped", reason=str(exc))
                break

    scimago = load_scimago(config.get("scimago_csv"))
    for paper in papers:
        apply_journal_metrics(paper, scimago)
        tag_gap_clues(paper)

    selected = filter_and_rank(papers, config)[: int(config.get("target_count", 50))]
    write_jsonl(out_dir / "survey_papers.jsonl", selected)
    write_csv(out_dir / "survey_papers.csv", selected)
    write_jsonl(out_dir / "reference_edges.jsonl", edges)
    write_summary(out_dir / "screening_summary.md", config, papers, selected)
    write_gap_clues(out_dir / "gap_clues.md", selected)
    write_manifest(out_dir / "run_manifest.json", config, selected)
    trace(trace_path, "run", "done", selected=len(selected))
    return out_dir


def load_config(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--max-requests", type=int, default=None, help="Override config max_requests for smoke tests.")
    args = parser.parse_args()
    config = load_config(args.config)
    if args.max_requests is not None:
        config["max_requests"] = args.max_requests
    out_dir = run(config)
    print(f"wrote literature survey artifacts to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
