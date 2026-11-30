#!/usr/bin/env python3
import argparse
import datetime as dt
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
ASSETS = ROOT / "assets"

LOGO = """<svg class="brand-mark" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M20 3 34.7 11.5v17L20 37 5.3 28.5v-17Z"/><path d="M20 10v20M10 15l20 10M30 15 10 25" opacity=".45"/><circle cx="20" cy="20" r="3.2" fill="currentColor" stroke="none"/></svg>"""


def load_json(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def dump_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel_root(relative_path):
    parent = Path(relative_path).parent
    return "../" * (0 if str(parent) == "." else len(parent.parts))


def header(relative_path, section, nav):
    prefix = rel_root(relative_path)
    links = []
    for item in nav["navigation"]:
        current = ' aria-current="page"' if item["key"] == section else ""
        links.append(
            f'<a href="{prefix}{item["href"].lstrip("/")}"{current} '
            f'data-zh="{esc(item["label_zh"])}">{esc(item["label"])}</a>'
        )
    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header">
  <a class="brand" href="{prefix}index.html">{LOGO}<span><span class="brand-name">EnvTolDB</span><span class="brand-sub">Environment-Tolerant Proteome Database</span></span></a>
  <nav class="primary-nav" aria-label="Primary">{''.join(links)}</nav>
  <div class="header-tools">
    <button class="lang-button" type="button" data-lang="en" aria-pressed="true">EN</button>
    <button class="lang-button" type="button" data-lang="zh" aria-pressed="false">中文</button>
    <a class="github-link" href="https://github.com/jialiangsun873-pixel/EnvtolDB" target="_blank" rel="noopener">GitHub ↗</a>
  </div>
</header>"""


def footer(relative_path, nav):
    prefix = rel_root(relative_path)
    return f"""<footer class="site-footer"><div class="footer-inner">
<p><b>EnvTolDB</b> · {esc(nav['footer']['license'])} · <span data-zh="引用：EnvProGen 论文（撰写中）及底层来源数据库。">{esc(nav['footer']['citation'])}.</span></p>
<p><a href="{prefix}about/citation/">Citation</a> · <a href="{prefix}about/license/">License</a> · <a href="{prefix}about/contact/">Contact</a> · <a href="{prefix}resources/releases/">Releases</a></p>
</div></footer>"""


def document(title, body, relative_path, section, nav, description, noindex=False):
    prefix = rel_root(relative_path)
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#f4f2eb"><title>{esc(title)} · EnvTolDB</title>
<meta name="description" content="{esc(description)}">{robots}
<link rel="stylesheet" href="{prefix}assets/site.css"></head><body>
{header(relative_path, section, nav)}
{body}
{footer(relative_path, nav)}
<script src="{prefix}assets/site.js"></script></body></html>"""


def search_form(prefix):
    return f"""<form class="search-panel" data-site-search data-index="{prefix}assets/search-index.json" role="search">
<label for="site-search">Search EnvTolDB</label>
<div class="search-row"><input id="site-search" type="search" placeholder="Species, accession, topic…" autocomplete="off"><button type="submit">Go</button></div>
<ul class="search-results" aria-live="polite"></ul>
<p class="search-help">Searches the public page index and available species records.</p>
</form>"""


def stat_strip(stats):
    metrics = stats["metrics"]
    items = [
        (metrics["species"], "curated species", "策展物种"),
        (metrics["proteins"], "protein sequences", "蛋白序列"),
        (metrics["experiments"], "experimental measurements", "实验测量"),
        (metrics["structures"], "structure records", "结构记录"),
    ]
    return '<div class="stat-strip">' + "".join(
        f'<div class="stat"><b>{value:,}</b><span data-zh="{esc(zh)}">{esc(label)}</span></div>'
        for value, label, zh in items
    ) + "</div>"


def render_home(stats, nav):
    afp = stats["collections"]["afp_ibp"]
    body = f"""<main class="page-shell" id="main">
<section class="hero">
  <div>
    <p class="eyebrow" data-zh="环境耐受蛋白数据库">Environment-Tolerant Proteome Database</p>
    <h1 data-zh="由极端环境塑造的<br><span>蛋白质。</span>">Proteins shaped<br>by <span>extreme environments.</span></h1>
    <p class="lede" data-zh="EnvTolDB 将环境适应、蛋白序列、结构注释与实验证据放在同一个可追溯框架中，用于提出可检验的酶科学研究问题。">EnvTolDB brings environmental adaptation, protein sequence, structural annotation and experimental evidence into one traceable framework for testable enzyme-science questions.</p>
    <div class="hero-actions"><a class="button" href="database/" data-zh="浏览数据库">Browse the database</a><a class="button secondary" href="research/" data-zh="查看研究框架">Explore the research</a><a class="button secondary" href="resources/downloads/" data-zh="下载数据">Download data</a></div>
  </div>
  {search_form("")}
</section>
{stat_strip(stats)}
<section class="section">
  <div class="section-heading"><h2 data-zh="从问题出发">Start with a question</h2><p data-zh="研究叙事说明能做什么，数据库记录提供可核对的证据。">Research pages frame what can be asked; database records provide the checkable evidence.</p></div>
  <div class="card-grid">
    <a class="card" href="research/envprogen/"><span class="index">01 / RESEARCH</span><h3>EnvProGen</h3><p data-zh="连接环境背景、蛋白证据与可复现研究流程。">Connect environmental context, protein evidence and reproducible investigation.</p><span class="card-arrow">Research program →</span></a>
    <a class="card" href="database/species/"><span class="index">02 / DATABASE</span><h3 data-zh="按环境组探索">Explore by environment</h3><p data-zh="14 个环境维度，从嗜热、耐盐到嗜冷、耐辐射。">Fourteen dimensions, from thermophiles and halophiles to cold-adapted and radiation-resistant organisms.</p><span class="card-arrow">Browse species →</span></a>
    <a class="card" href="research/measurements/"><span class="index">03 / METHODS</span><h3 data-zh="正确读取测量值">Read measurements correctly</h3><p data-zh="先对齐指标、单位与测定条件，再进行比较。">Align endpoint, unit and assay context before comparing values.</p><span class="card-arrow">Measurement guide →</span></a>
  </div>
</section>
<section class="section feature">
  <div class="feature-copy"><p class="eyebrow" data-zh="精选专题">Featured collection</p><h2 data-zh="抗冻与<br>冰结合蛋白">Antifreeze &amp;<br>ice-binding proteins</h2><p data-zh="一个保守整理的 AFP/IBP 子集：直接重组活性、天然蛋白证据、文献功能、同源预测与数据库注释分别标记，身份冲突与关键词假阳性保持隔离。">A conservative AFP/IBP subset with direct recombinant activity, native protein evidence, literature function, homology prediction and database-only annotation kept distinct. Identity conflicts and keyword false positives remain quarantined.</p><div class="hero-actions"><a class="button" href="collections/afp-ibp/" data-zh="进入专题">Open the collection</a><a class="button secondary" href="afp/index.html" data-zh="查看完整记录">Full record browser</a></div></div>
  <div class="feature-visual"><div class="feature-number">{afp['protein_records']}</div><div class="feature-label" data-zh="条 accession 级记录，来自 {afp['included_taxa']} 个纳入物种；{afp['evidence_rows']} 条分级证据。独立于 14 个核心环境组。">accession-level records from {afp['included_taxa']} included taxa, backed by {afp['evidence_rows']} graded evidence rows. Independent of the 14 core pools.</div></div>
</section>
<section class="section">
  <div class="section-heading"><h2 data-zh="证据层级">Evidence you can inspect</h2><a class="text-link" href="research/evidence/" data-zh="证据与治理 →">Evidence &amp; governance →</a></div>
  <div class="evidence-band">
    <div><b>{stats['metrics']['literature_anchored_species']} / {stats['metrics']['literature_environment_species']}</b><span data-zh="非对照物种有 Europe PMC 标题/摘要锚定">non-control species anchored in Europe PMC title/abstract</span></div>
    <div><b>{stats['metrics']['growth_statements']}</b><span data-zh="条生长条件陈述，保留源句与 PMID">growth-condition statements with source sentence and PMID</span></div>
    <div><b>{stats['metrics']['ec_predictions']:,}</b><span data-zh="条 CLEAN EC 预测，保留置信度">CLEAN EC predictions with confidence retained</span></div>
    <div><b>SHA-256</b><span data-zh="序列与发布文件完整性校验">sequence and release-file integrity checks</span></div>
  </div>
  <div class="release-line"><span>Release {esc(stats['release'])} · {esc(stats['release_date'])} · content reviewed {esc(stats['content_reviewed'])}</span><a href="resources/releases/" data-zh="查看发布记录">Release notes →</a></div>
</section>
</main>"""
    return document("Research-led proteome database", body, "index.html", "", nav, "EnvTolDB integrates environmental adaptation, protein sequences, structures, experimental measurements and graded literature evidence.")


def render_section_index(section, pages, nav, stats):
    config = {
        "research": ("Research", "研究", "Evidence-led questions, methods and claim boundaries.", "以证据为起点的问题、方法与主张边界。"),
        "database": ("Database", "数据库", "Curated species, proteins, measurements and structural annotations.", "经整理的物种、蛋白、测量与结构注释。"),
        "collections": ("Collections", "专题集", "Focused entry points for specific protein functions and environmental axes.", "围绕特定蛋白功能与环境维度的专题入口。"),
        "resources": ("Resources", "资源", "Downloads, API, methods and versioned releases.", "下载、API、方法和版本发布。"),
        "about": ("About", "关于", "Citation, licensing and project contact.", "引用、许可与项目联系。"),
    }
    title, title_zh, lede, lede_zh = config[section]
    prefix = rel_root(f"{section}/index.html")
    cards = []
    for index, page in enumerate((p for p in pages if p["section"] == section), 1):
        cards.append(f"""<a class="card" href="{prefix}{page['path'].lstrip('/')}"><span class="index">{index:02d} / {esc(section.upper())}</span><h3 data-zh="{esc(page['title_zh'])}">{esc(page['title'])}</h3><p data-zh="{esc(page['summary_zh'])}">{esc(page['summary'])}</p><span class="card-arrow">Open page →</span></a>""")
    body = f"""<main class="page-shell" id="main"><section class="page-hero"><p class="eyebrow">EnvTolDB / {esc(section.title())}</p><h1 data-zh="{esc(title_zh)}">{esc(title)}</h1><p class="lede" data-zh="{esc(lede_zh)}">{esc(lede)}</p></section><section class="section"><div class="card-grid">{''.join(cards)}</div></section></main>"""
    return document(title, body, f"{section}/index.html", section, nav, lede)


def render_content_page(page, pages, nav, stats):
    relative_path = page["path"].lstrip("/") + "index.html"
    prefix = rel_root(relative_path)
    sections = []
    for section in page.get("sections", []):
        sections.append(f'<section><h2 data-zh="{esc(section["heading_zh"])}">{esc(section["heading"])}</h2><p data-zh="{esc(section["body_zh"])}">{esc(section["body"])}</p></section>')
    if page["path"] == "/database/species/":
        rows = "".join(f'<tr><td><a href="{prefix}species/{esc(p["key"])}.html">{esc(p["label"])}</a></td><td>{p["species"]}</td><td>{p["proteins"]:,}</td><td>{p["structures"]:,}</td><td>{p["linked_experiments"]:,}</td></tr>' for p in stats["pools"])
        sections.append(f'<section><h2>Environmental pools</h2><div class="table-wrap"><table><thead><tr><th>Pool</th><th>Species</th><th>Proteins</th><th>Structures</th><th>Linked experiments</th></tr></thead><tbody>{rows}</tbody></table></div><p><a class="button" href="{prefix}species/index.html">Open the full species browser</a></p><p class="muted">Linked experiments are attributable through UniProt accessions; the full experimental layer is larger.</p></section>')
    if page["path"] == "/database/experiments/":
        rows = "".join(f'<tr><td>{esc(s["source"])}</td><td>{esc(s["endpoint"])}</td><td>{s["records"]:,}</td><td>{("(" + s["reference"] + ")") if s["reference"] else "—"}</td></tr>' for s in stats["experiment_sources"])
        sections.append(f'<section><h2>Release inventory by source</h2><div class="table-wrap"><table><thead><tr><th>Source</th><th>Endpoint family</th><th>Records</th><th>Reference</th></tr></thead><tbody>{rows}</tbody></table></div><div class="warning">No cross-endpoint mean is shown. Values with different units or assay contexts are not directly comparable.</div></section>')
    if page["path"] == "/resources/releases/":
        releases = [
            (stats["release"], stats["release_date"], "Structure v6 backfill: 296,195 structure records across the 14 environmental pools."),
            ("v3.9.1", "2026-11-29", "Data Audit page with an evidence pyramid and 14-pool coverage matrix from the frozen v3.8.2 audit snapshot."),
            ("v3.9.0", "2026-11-28", "Protein-level UniProt annotations for 700,737 proteins and eggNOG v5.0 orthology for 337,251 proteins."),
            ("v3.8.2", "2026-11-28", "Species search count is computed from the database at build time."),
            ("v3.8.1", "2026-11-27", "Second-pass homologous rescue of gene coordinates through NCBI assembly sequence remapping."),
            ("v3.8.0", "2026-11-27", "Growth conditions from the literature: 488 reviewed statements for 153 species, each retaining its source sentence and PMID."),
            ("v3.7.1", "2026-11-26", "Per-species CDS downloads: 215 FASTA files with 405,221 translation-verified sequences."),
            ("v3.7.0", "2026-11-26", "NCBI IPG and EBI coordinate mapping for 410,935 proteins, with 405,221 verified CDS translations."),
            ("v3.6.3", "2026-11-26", "DES stability layer withdrawn to quarantine; served experimental total becomes 967,054."),
            ("v3.6.2", "2026-11-25", "Species-level Europe PMC anchoring for 284 species, with 270 anchored in title/abstract searches."),
            ("v3.6.1", "2026-11-25", "Literature table-extraction layer withdrawn after source-relevance and value-range audit."),
            ("v3.4.1", "2026-11-23", "ThermoMutDB 2.0 import: 8,239 ddG/ΔTm records across 250 proteins."),
            ("v3.4", "2026-11-23", "Meltome Atlas, BRENDA kinetics, identity annotations, CLEAN EC predictions and structure backfills."),
        ]
        rows = "".join(f"<tr><td><b>{esc(v)}</b></td><td>{esc(d)}</td><td>{esc(note)}</td></tr>" for v, d, note in releases)
        sections.append(f'<section><h2>Changelog</h2><div class="table-wrap"><table><thead><tr><th>Release</th><th>Date</th><th>Change</th></tr></thead><tbody>{rows}</tbody></table></div></section>')
    side = [p for p in pages if p["section"] == page["section"]]
    side_links = "".join(f'<a href="{prefix}{p["path"].lstrip("/")}"' + (' aria-current="page"' if p["path"] == page["path"] else "") + f'>{esc(p["title"])}</a>' for p in side)
    related = []
    for source in page.get("sources", []):
        href = source if source.startswith("http") else prefix + source.lstrip("/")
        related.append(f'<a href="{esc(href)}"' + (' target="_blank" rel="noopener"' if source.startswith("http") else "") + f'>{esc(source)}</a>')
    side_html = f'<aside class="side-nav"><b>{esc(page["section"].title())}</b>{side_links}<div class="source-links"><b>Sources &amp; related</b>{"".join(related)}</div></aside>'
    body = f"""<main class="page-shell" id="main"><section class="page-hero"><p class="eyebrow">{esc(page['kicker'])}</p><h1 data-zh="{esc(page['title_zh'])}">{esc(page['title'])}</h1><p class="lede" data-zh="{esc(page['summary_zh'])}">{esc(page['summary'])}</p><div class="meta-row"><span class="meta-pill status">{esc(page['status'])}</span><span class="meta-pill">{esc(page['evidence_level'])}</span><span class="meta-pill">Reviewed {esc(stats['content_reviewed'])}</span><span class="meta-pill">Release {esc(stats['release'])}</span></div></section><div class="content-grid"><article class="prose">{''.join(sections)}</article>{side_html}</div></main>"""
    return document(page["title"], body, relative_path, page["section"], nav, page["summary"])


def render_downloads(out, stats, nav):
    relative_path = "resources/downloads/index.html"
    prefix = rel_root(relative_path)
    assets = []
    checks = [
        ("downloads/dataset.db.gz", "Full SQLite database", "Complete release database, gzip-compressed."),
        ("downloads/CHECKSUMS.txt", "SHA-256 checksum manifest", "Verify downloaded release files before analysis."),
        ("afp/downloads/afp_ibp.json", "AFP/IBP complete subset", "Accession-level records, evidence and decisions."),
        ("afp/downloads/afp_ibp_proteins.fasta", "AFP/IBP protein FASTA", "Protein sequences for the curated AFP/IBP subset."),
        ("afp/downloads/afp_ibp_proteins.tsv", "AFP/IBP protein TSV", "Tabular protein and evidence summary."),
    ]
    for rel, label, note in checks:
        path = out / rel
        if path.exists():
            assets.append(f'<div class="asset"><div><b><a href="{prefix}{rel}">{esc(label)}</a></b><span>{esc(note)}</span></div><span>{path.stat().st_size / (1024 * 1024):.2f} MB</span></div>')
    fasta = len(list((out / "downloads/fasta").glob("*.fasta.gz")))
    cds = len(list((out / "downloads/fasta_cds").glob("*.fasta.gz")))
    tsv = len(list((out / "downloads/tsv").glob("*.tsv")))
    inventory = f'<div class="evidence-band"><div><b>{fasta}</b><span data-zh="蛋白 FASTA 文件">protein FASTA files</span></div><div><b>{cds}</b><span data-zh="CDS FASTA 文件">CDS FASTA files</span></div><div><b>{tsv}</b><span data-zh="环境组 TSV 文件">pool TSV files</span></div><div><b>{stats["release"]}</b><span data-zh="发布快照">release snapshot</span></div></div>'
    missing = [rel for rel, _, _ in checks if not (out / rel).exists()]
    notice = '<div class="warning" data-zh="此本地预览不含完整的生产下载树。缺失资产未伪造；部署构建必须提供这些文件。">This local preview does not contain the complete production download tree. Missing assets are not fabricated; the deployment build must supply them.</div>' if missing else ""
    body = f"""<main class="page-shell" id="main"><section class="page-hero"><p class="eyebrow">Resources / Downloads</p><h1 data-zh="发布资产">Release assets</h1><p class="lede" data-zh="数据库、序列、表格与专题下载，并提供校验和验证。">Database, sequence, table and collection downloads with checksum verification.</p><div class="meta-row"><span class="meta-pill status">Release {esc(stats['release'])}</span><span class="meta-pill">{esc(stats['release_date'])}</span></div></section><div class="content-grid"><article class="prose">{notice}<div class="asset-list">{''.join(assets)}</div>{inventory}<section><h2 data-zh="使用前先校验">Verify before use</h2><p data-zh="SHA-256 匹配确认文件完整性，但本身不证明科学有效性或对特定分析的适用性。">A matching SHA-256 confirms file integrity; it does not by itself establish scientific validity or fitness for a particular analysis.</p></section></article><aside class="side-nav"><b>Resources</b><a href="{prefix}resources/releases/">Releases</a><a href="{prefix}resources/api/">API &amp; schema</a><a href="{prefix}collections/afp-ibp/">AFP/IBP collection</a></aside></div></main>"""
    return document("Downloads", body, relative_path, "resources", nav, "EnvTolDB release downloads and checksum verification.")


def collect_search_entries(base, pages, stats):
    entries = []
    for page in pages:
        entries.append({"title": page["title"], "title_zh": page["title_zh"], "href": page["path"].lstrip("/"), "keywords": page["summary"]})
    for pool in stats["pools"]:
        entries.append({"title": pool["label"], "title_zh": pool["label_zh"], "href": f"species/{pool['key']}.html", "keywords": "environmental pool species"})
    species_dir = base / "species/data"
    if species_dir.exists():
        for path in sorted(species_dir.glob("*.json")):
            if path.name.startswith("."):
                continue
            slug = path.stem
            entries.append({"title": slug.replace("_", " "), "title_zh": slug.replace("_", " "), "href": f"species/{slug}.html", "keywords": "species organism"})
    afp_proteins = base / "afp/data/proteins.json"
    afp_subset = base / "afp/downloads/afp_ibp.json"
    try:
        if afp_proteins.exists():
            records = load_json(afp_proteins)
        elif afp_subset.exists():
            records = load_json(afp_subset).get("proteins", [])
        else:
            records = []
        for record in records:
            entries.append({"title": record["accession"], "title_zh": record["accession"], "href": f"afp/protein/{record['accession']}.html", "keywords": f"{record.get('scientific_name','')} {record.get('protein_family','')} AFP IBP"})
    except (json.JSONDecodeError, KeyError):
        pass
    return entries


def legacy_section(relative_path):
    if relative_path.startswith(("species/", "protein/")):
        return "database"
    if relative_path.startswith("afp/"):
        return "collections"
    return "resources"


def retrofit_legacy(path, out, nav, stats):
    relative_path = path.relative_to(out).as_posix()
    text = path.read_text(encoding="utf-8")
    description = f"EnvTolDB {stats['release']}: {stats['metrics']['species']} species, {stats['metrics']['proteins']:,} protein sequences and {stats['metrics']['experiments']:,} experimental measurements."
    if re.search(r'<meta\s+name="description"', text, flags=re.I):
        text = re.sub(r'<meta\s+name="description"\s+content="[^"]*"\s*/?>', f'<meta name="description" content="{esc(description)}">', text, count=1, flags=re.I)
    else:
        text = text.replace("</head>", f'<meta name="description" content="{esc(description)}"></head>', 1)
    text = re.sub(r"<header\b[^>]*>.*?</header>", lambda _: header(relative_path, legacy_section(relative_path), nav), text, count=1, flags=re.I | re.S)
    if relative_path != "protein/viewer3d.html":
        text = re.sub(r"<footer\b[^>]*>.*?</footer>", lambda _: footer(relative_path, nav), text, count=1, flags=re.I | re.S)
    text = re.sub(r"<main(?![^>]*\bid=)[^>]*>", '<main id="main">', text, count=1, flags=re.I)
    prefix = rel_root(relative_path)
    if relative_path.startswith("species/"):
        text = text.replace('href="downloads/', f'href="{prefix}downloads/')
    if relative_path == "species/index.html":
        legacy_rows = len(re.findall(r"<tr\b[^>]*\bdata-sp-row(?=[\s=>])", text, flags=re.I))
        if legacy_rows == stats["metrics"]["species"]:
            note_en = f'This release browser lists all <b>{legacy_rows}</b> curated species.'
            note_zh = f"此版本浏览器列出全部 <b>{legacy_rows}</b> 个策展物种。"
        else:
            note_en = (
                f'Current release membership: <b>{stats["metrics"]["species"]}</b> curated species. '
                f'This legacy browser retains <b>{legacy_rows}</b> historical rows for traceability; '
                f'use the <a href="{prefix}database/species/">current environmental-pool table</a> for release counts and membership.'
            )
            note_zh = (
                f'当前版本成员为 {stats["metrics"]["species"]} 个策展物种。此旧浏览器保留 {legacy_rows} 条历史记录以便追溯；'
                f'发布计数与成员关系请查看<a href="{prefix}database/species/">当前环境组表</a>。'
            )
        replacement = (
            '<div class="card"><h2 data-zh="物种记录浏览器">Species record browser</h2>'
            f'<p class="note" data-zh="{esc(note_zh)}">{note_en}</p>'
        )
        text = re.sub(r'<div class="card"><h2[^>]*>All curated species \(\d+\)</h2>', lambda _: replacement, text, count=1)
    else:
        text = re.sub(r"All curated species \(\d+\)", "Species record browser", text, count=1)
    if relative_path == "api-docs.html":
        text = re.sub(
            r"提供\s*231\s*个环境耐受/对照物种、668,888\s*条蛋白序列与\s*539,714\s*条实验测量的统一检索",
            f'提供 {stats["metrics"]["species"]} 个环境耐受/对照物种、{stats["metrics"]["proteins"]:,} 条蛋白序列与 {stats["metrics"]["experiments"]:,} 条实验测量的统一检索',
            text,
            count=1,
        )
    text = re.sub(
        r"No genomic coordinates mapped for this protein in the current NCBI IPG \+ EBI pass — 55\.4% of the 921,600-protein set has no RefSeq CDS anchoring yet\.",
        "No genomic coordinates mapped for this protein in the current NCBI IPG + EBI pass.",
        text,
    )
    if 'href="' not in text or "assets/site.css" not in text:
        text = text.replace("</head>", f'<link rel="stylesheet" href="{prefix}assets/site.css"></head>', 1)
    if "assets/site.js" not in text:
        text = text.replace("</body>", f'<script src="{prefix}assets/site.js"></script></body>', 1)
    path.write_text(text, encoding="utf-8")


def redirect_page(target, nav):
    body = f'<main class="redirect-page" id="main"><p class="eyebrow">EnvTolDB</p><h1>This page has moved</h1><p><a href="{esc(target)}">Continue to {esc(target)}</a></p></main>'
    page = document("Page moved", body, "redirect.html", "", nav, "Redirect to the current EnvTolDB page.", noindex=True)
    return page.replace("</head>", f'<meta http-equiv="refresh" content="0; url={esc(target)}"></head>', 1)


def write_page(out, relative_path, content):
    path = out / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build(base, out):
    stats = load_json(CONTENT / "release_stats.json")
    nav = load_json(CONTENT / "navigation.json")
    pages = load_json(CONTENT / "pages.json")["pages"]
    if out.exists():
        shutil.rmtree(out)
    if base:
        shutil.copytree(base, out, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    else:
        out.mkdir(parents=True)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ASSETS / "site.css", out / "assets/site.css")
    shutil.copy2(ASSETS / "site.js", out / "assets/site.js")
    dump_json(out / "assets/release-stats.json", stats)
    dump_json(out / "assets/search-index.json", collect_search_entries(base or out, pages, stats))
    (out / ".nojekyll").touch()

    if base:
        for source_path in sorted(base.rglob("*.html")):
            retrofit_legacy(out / source_path.relative_to(base), out, nav, stats)

    redirects = {
        "analysis.html": "research/evidence/",
        "experiments.html": "database/experiments/",
        "solvents.html": "collections/solvent-tolerance/",
        "methods.html": "resources/methods/",
        "downloads.html": "resources/downloads/",
        "api.html": "resources/api/",
    }
    for old, target in redirects.items():
        write_page(out, old, redirect_page(target, nav))

    write_page(out, "index.html", render_home(stats, nav))
    for section in ("research", "database", "collections", "resources", "about"):
        write_page(out, f"{section}/index.html", render_section_index(section, pages, nav, stats))
    for page in pages:
        if page["path"] == "/resources/downloads/":
            content = render_downloads(out, stats, nav)
        else:
            content = render_content_page(page, pages, nav, stats)
        write_page(out, page["path"].lstrip("/") + "index.html", content)

    not_found = '<main class="redirect-page" id="main"><p class="eyebrow">404</p><h1>Page not found</h1><p>The requested record or page is not present in this release.</p><p><a href="index.html">Return to EnvTolDB</a></p></main>'
    write_page(out, "404.html", document("Not found", not_found, "404.html", "", nav, "Page not found.", noindex=True))

    urls = ["/"] + [p["path"] for p in pages] + [f"/{section}/" for section in ("research", "database", "collections", "resources", "about")] + ["/species/index.html", "/afp/index.html", "/afp/methods.html"]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>https://jialiangsun873-pixel.github.io/EnvtolDB{url}</loc></url>\n" for url in urls) + "</urlset>\n"
    write_page(out, "sitemap.xml", sitemap)
    write_page(out, "robots.txt", "User-agent: *\nAllow: /\nSitemap: https://jialiangsun873-pixel.github.io/EnvtolDB/sitemap.xml\n")

    manifest = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "release": stats["release"],
        "release_date": stats["release_date"],
        "content_reviewed": stats["content_reviewed"],
        "base_site": base.name if base else None,
        "content_sha256": {path.name: sha256(path) for path in sorted(CONTENT.glob("*.json"))},
        "asset_sha256": {path.name: sha256(path) for path in sorted(ASSETS.glob("*")) if path.is_file()},
        "pages": urls,
        "metrics": stats["metrics"],
    }
    dump_json(out / "build-manifest.json", manifest)
    print(f"Built {len(urls)} curated pages in {out}")


def main():
    parser = argparse.ArgumentParser(description="Build the EnvTolDB research-led static site layer.")
    parser.add_argument("--base-site", type=Path, help="Existing generated site to retrofit and preserve.")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    build(args.base_site.resolve() if args.base_site else None, args.out.resolve())


if __name__ == "__main__":
    main()
