"""Static bilingual research archive; the public catalog is the editorial input."""
from datetime import date
from html import escape as esc
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "research-catalog.json"
ORIGIN = "https://nesmachniy.ru/"
PAGE_SIZE = 8
TOPICS = {
    "search": {"ru": "Поисковые системы и индексирование", "en": "Search systems and indexing"},
    "evidence": {"ru": "Извлечение и доказательность", "en": "Extraction and evidence"},
    "semantics": {"ru": "Семантические модели и метамодели", "en": "Semantic models and metamodels"},
    "governance": {"ru": "Архитектурные решения и управление", "en": "Architecture decisions and governance"},
}
STATUS = {
    "experiment": {"ru": "Выполненный эксперимент", "en": "Executed experiment"},
    "prototype": {"ru": "Проверенный прототип", "en": "Tested prototype"},
    "analysis": {"ru": "Исследовательский анализ", "en": "Research analysis"},
}
PROJECTS = {"OKP": "obsidian-knowledge-platform", "KMM": "knowledge-metamodel", "LAB": "architecture-research-lab"}
SECTIONS = {
    "problem": {"ru": "Практическая проблема", "en": "Practical problem"},
    "question": {"ru": "Вопрос исследования и сценарий", "en": "Research question and scenario"},
    "method": {"ru": "Как проводилось исследование", "en": "How the research was conducted"},
    "findings": {"ru": "Что удалось установить", "en": "What the research established"},
    "application": {"ru": "Как применять результат", "en": "How to apply the result"},
    "limits": {"ru": "Границы применимости", "en": "Limits"},
}
PROJECT_JARGON = re.compile(r"\b(?:OKP|KMM|IAC-[0-9]+|KAC-[0-9]+)\b",re.I)
LOCALES = ("ru", "en")

def validate_catalog(doc):
    def require(condition, msg):
        if not condition: raise ValueError(msg)
    def string(v):
        return isinstance(v, str) and bool(v.strip())
    require(isinstance(doc, dict) and doc.get("schema_version") == 2, "Unsupported research catalog schema")
    require(isinstance(doc.get("studies"), list) and doc["studies"], "Empty research catalog")
    slugs, titles, descriptions = set(), set(), set()
    for entry in doc["studies"]:
        slug = entry.get("slug", "")
        require(isinstance(slug, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) and slug not in {"page", "topic", "index"} and slug not in slugs, f"Invalid or duplicate research slug: {slug}")
        slugs.add(slug)
        require(entry.get("topic") in TOPICS and entry.get("status") in STATUS and entry.get("project") in PROJECTS, f"{slug}: invalid classification")
        require(date.fromisoformat(entry["published"]).isoformat() == entry["published"], f"{slug}: invalid publication date")
        sources = entry.get("sources")
        require(isinstance(sources,list) and sources, f"{slug}: missing pinned public sources")
        for source in sources:
            require(bool(re.fullmatch(r"https://github\.com/NesmachnyDN/(?:obsidian-knowledge-platform|knowledge-metamodel|architecture-research-lab)/blob/[a-f0-9]{40}/[a-zA-Z0-9_./-]+", source.get("url",""))) and ".." not in source["url"], f"{slug}: source must be a pinned public artifact")
            require(all(string(source.get(lang)) for lang in LOCALES), f"{slug}: missing source label")
        require(bool(re.fullmatch(r"ARL-[0-9]{3,}",entry.get("arl_id",""))), f"{slug}: missing research ID")
        for lang in LOCALES:
            copy = entry[lang]
            for field, pool in (("title", titles), ("description", descriptions)):
                value = copy.get(field)
                require(string(value) and value not in pool, f"{slug}: missing or duplicate {field}/{lang}")
                pool.add(value)
            require(set(copy["sections"]) == set(SECTIONS), f"{slug}: incomplete sections")
            for key, paragraphs in copy["sections"].items():
                require(isinstance(paragraphs, list) and len(paragraphs) >= 1 and all(string(p) for p in paragraphs), f"{slug}: missing {key}/{lang}")
            tables=copy.get("tables",{})
            require(isinstance(tables,dict) and set(tables)<=set(SECTIONS), f"{slug}: invalid table sections")
            table_cells=[]
            for key,table in tables.items():
                heads,rows=table.get("headers"),table.get("rows")
                require(isinstance(heads,list) and len(heads)>=2 and all(string(x) for x in heads), f"{slug}: invalid table header")
                require(isinstance(rows,list) and rows and all(isinstance(row,list) and len(row)==len(heads) and all(string(x) for x in row) for row in rows),f"{slug}: invalid table cells")
                table_cells.extend(heads)
                table_cells.extend(x for row in rows for x in row)
            core=[p for paragraphs in copy["sections"].values() for p in paragraphs]+table_cells
            require(len(re.findall(r"\b[\w-]+\b"," ".join(core)))>=300,f"{slug}: article too brief")
            require(not PROJECT_JARGON.search(" ".join([copy["title"],copy["description"],*core])),f"{slug}: project context belongs in sources")
            dia = copy["diagram"]
            require(string(dia["title"]) and string(dia["caption"]) and 2 <= len(dia["lanes"]) <= 4, f"{slug}: invalid diagram")
            for lane in dia["lanes"]:
                require(string(lane["label"]) and 2 <= len(lane["nodes"]) <= 4 and all(string(n) for n in lane["nodes"]), f"{slug}: invalid diagram lane")
    return doc

def load_catalog(path=CATALOG):
    return validate_catalog(json.loads(path.read_text(encoding="utf-8")))

def base(lang):
    return "/" + ("en/" if lang == "en" else "") + "research/"

def path(lang, suffix=""):
    return base(lang) + suffix

def pairs(suffix=""):
    return {"ru": ORIGIN.rstrip("/") + path("ru", suffix), "en": ORIGIN.rstrip("/") + path("en", suffix), "x-default": ORIGIN.rstrip("/") + path("ru", suffix)}

def sorted_studies(doc):
    return sorted(doc["studies"], key=lambda e: (e["published"],e["slug"]), reverse=True)

def list_pages(doc):
    entries = sorted_studies(doc)
    for topic in (None,*TOPICS):
        group = [e for e in entries if topic is None or e["topic"] == topic]
        if not group: continue
        root = f"topic/{topic}/" if topic else ""
        count = (len(group)+PAGE_SIZE-1)//PAGE_SIZE
        for num in range(1,count+1):
            suffix = root + (f"page/{num}/" if num>1 else "")
            yield suffix, topic, num, count, group[(num-1)*PAGE_SIZE:num*PAGE_SIZE], len(group)

def page_specs(doc):
    for suffix, *_ in list_pages(doc):
        yield suffix, None
    for entry in sorted_studies(doc):
        yield entry["slug"]+"/", entry

def page_pairs(doc=None):
    return [pairs(s) for s,_ in page_specs(doc or load_catalog())]

def llms_lines(doc=None):
    doc = doc or load_catalog()
    result = ["## Architecture research / Архитектурные исследования", "", "Executed experiments, tested prototypes and research analyses have distinct evidence status. Each page links to immutable public source material.", "", f"- [Каталог исследований]({pairs()['ru']})", f"- [Research archive]({pairs()['en']})", ""]
    for e in sorted_studies(doc):
        for lang in LOCALES:
            result.append(f"- [{e[lang]['title']}]({pairs(e['slug']+'/')[lang]}): {STATUS[e['status']][lang]}. {e[lang]['description']}")
    return result+[""]

def home_cta(lang, doc):
    ru=lang=="ru"
    heading="Исследования архитектуры" if ru else "Architecture research"
    lead="Открытые эксперименты, прототипы и исследования по поиску, доказательности и семантическим моделям." if ru else "Open experiments, prototypes and research on search, evidence and semantic models."
    count=f"{len(doc['studies'])} материалов" if ru else f"{len(doc['studies'])} studies"
    return f'<section class="research-cta"><div><h2>{heading}</h2><p>{lead}</p></div><a class="button" href="{base(lang)}">{count} →</a></section>'

def shell(lang, suffix, title, description, body, schema, profile, article=False):
    ru=lang=="ru"; alt="en" if ru else "ru"
    urls=pairs(suffix); canonical=urls[lang]
    home="/" if ru else "/en/"
    home_label="Портфолио" if ru else "Portfolio"
    lab_label="Исследования" if ru else "Research"
    schema.update({"@context":"https://schema.org","url":canonical,"inLanguage":lang})
    metadata=json.dumps(schema,ensure_ascii=False).replace("</","<\\/")
    alternates="".join(f'<link rel="alternate" hreflang="{k}" href="{v}">' for k,v in urls.items())
    styles="".join(f'<link rel="stylesheet" href="/{f}?v={hashlib.sha256((ROOT/"site"/f).read_bytes()).hexdigest()[:10]}">' for f in ("style.css","evidence.css","research.css"))
    return f'''<!doctype html><html lang="{lang}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0b1020">
<title>{esc(title)}</title><meta name="description" content="{esc(description)}"><meta name="robots" content="index,follow,max-snippet:-1">
<link rel="canonical" href="{canonical}">{alternates}<link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">{styles}
<meta property="og:type" content="{'article' if article else 'website'}"><meta property="og:url" content="{canonical}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:locale" content="{'ru_RU' if ru else 'en_US'}"><meta name="twitter:card" content="summary">
<script type="application/ld+json">{metadata}</script></head><body><a class="skip-link" href="#content">{'К содержанию' if ru else 'Skip to content'}</a>
<header class="site-header"><a class="brand" href="{home}" aria-label="{home_label}">DN</a><div class="header-actions"><nav aria-label="{'Навигация' if ru else 'Navigation'}"><a href="{home}#work">{home_label}</a><a href="{base(lang)}">{lab_label}</a><a href="{home}#experience">{'Опыт' if ru else 'Experience'}</a><a href="{home}#contact">{'Контакты' if ru else 'Contact'}</a></nav><a class="language-switch" href="{urls[alt]}" hreflang="{alt}">{alt.upper()}</a></div></header>
{body}<footer><span>© {esc(profile['name'])}</span><a href="{home}">{home_label}</a></footer></body></html>'''

def badges(e,lang):
    return f'<div class="research-meta"><span class="research-status status-{e["status"]}">{STATUS[e["status"]][lang]}</span></div>'

def article_card(e,lang):
    c=e[lang]
    return f'<article class="research-card">{badges(e,lang)}<h2><a href="{path(lang,e["slug"]+"/")}">{esc(c["title"])}</a></h2><p>{esc(c["description"])}</p><a class="research-topic" href="{path(lang,"topic/"+e["topic"]+"/")}">{TOPICS[e["topic"]][lang]}</a></article>'

def build_list(doc,spec,lang,profile):
    suffix,topic,num,npages,items,total=spec; ru=lang=="ru"
    heading=TOPICS[topic][lang] if topic else ("Архитектурные исследования" if ru else "Architecture research")
    page_label="Страница" if ru else "Page"
    title=heading + (f" — {page_label} {num}" if num>1 else "")
    description=("Каталог открытых архитектурных исследований: технические эксперименты, схемы, выводы и границы доказательств." if ru else "Open architecture research: technical experiments, diagrams, findings and evidence boundaries.")
    if topic: description=heading+". "+description
    if num>1: description+=f" {page_label} {num}."
    counts={t:sum(e["topic"]==t for e in doc["studies"]) for t in TOPICS}
    filters=[]
    for t,label,count in [(None,"Все исследования" if ru else "All studies",len(doc["studies"]))]+[(t,TOPICS[t][lang],counts[t]) for t in TOPICS if counts[t]]:
        href=path(lang,f"topic/{t}/" if t else "")
        active=' aria-current="true"' if t==topic else ''
        filters.append(f'<a href="{href}"{active}>{esc(label)} <span>{count}</span></a>')
    root=f"topic/{topic}/" if topic else ""
    pagination=""
    if npages>1:
        pages=[]
        for n in range(1,npages+1):
            href=path(lang,root+(f"page/{n}/" if n>1 else ""))
            pages.append(f'<a href="{href}" aria-label="{page_label} {n}"'+(' aria-current="page"' if num==n else '')+f'>{n}</a>')
        pagination=f'<nav class="research-pagination" aria-label="{page_label}">{"".join(pages)}</nav>'
    intro="Самостоятельные прикладные исследования архитектуры: постановка проблемы, метод, результаты, практическое применение и границы доказательств." if ru else "Standalone applied architecture studies: practical problem, method, results, application and evidence boundaries."
    stat=f"Материалы {(num-1)*PAGE_SIZE+1}–{(num-1)*PAGE_SIZE+len(items)} из {total}" if ru else f"Studies {(num-1)*PAGE_SIZE+1}–{(num-1)*PAGE_SIZE+len(items)} of {total}"
    body=f'<main id="content" class="research-archive"><header class="research-intro"><h1>{esc(title)}</h1><p class="section-lead">{intro}</p></header><nav class="research-filters" aria-label="{"Темы" if ru else "Topics"}">{"".join(filters)}</nav><p class="research-count">{stat}</p><div class="research-grid">{"".join(article_card(e,lang) for e in items)}</div>{pagination}</main>'
    schema={"@type":"CollectionPage","name":title,"description":description,"mainEntity":{"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":(num-1)*PAGE_SIZE+i+1,"url":pairs(e["slug"]+"/")[lang],"name":e[lang]["title"]} for i,e in enumerate(items)]}}
    return shell(lang,suffix,title,description,body,schema,profile)

def diagram(d):
    lanes="".join(f'<div class="case-diagram-lane"><h4>{esc(l["label"])}</h4><ul>{"".join(f"<li>{esc(n)}</li>" for n in l["nodes"])}</ul></div>' for l in d["lanes"])
    return f'<figure class="case-diagram"><h3>{esc(d["title"])}</h3>{lanes}<figcaption>{esc(d["caption"])}</figcaption></figure>'

def render_table(table):
    if not table: return ""
    header="".join(f'<th scope="col">{esc(v)}</th>' for v in table["headers"])
    rows="".join("<tr>"+"".join(f"<td>{esc(v)}</td>" for v in row)+"</tr>" for row in table["rows"])
    return f'<div class="research-table-wrap"><table class="research-table"><thead><tr>{header}</tr></thead><tbody>{rows}</tbody></table></div>'

def build_article(doc,e,lang,profile):
    ru=lang=="ru"; c=e[lang]; suffix=e["slug"]+"/"
    source_label="Первоисточники и проверка" if ru else "Primary sources and verification"
    published="Опубликовано в каталоге" if ru else "Catalog publication"
    sections="".join(f'<section id="{k}"><h2>{SECTIONS[k][lang]}</h2>{"".join(f"<p>{esc(p)}</p>" for p in c["sections"][k])}{render_table(c.get("tables",{}).get(k))}{diagram(c["diagram"]) if k=="method" else ""}</section>' for k in SECTIONS)
    toc="".join(f'<li><a href="#{k}">{SECTIONS[k][lang]}</a></li>' for k in SECTIONS)
    sources="".join(f'<li><a href="{esc(s["url"])}">{esc(s[lang])}</a></li>' for s in e["sources"])
    related=[s for s in sorted_studies(doc) if s["slug"]!=e["slug"] and s["topic"]==e["topic"]][:3]
    related_html="".join(f'<li><a href="{path(lang,s["slug"]+"/")}">{esc(s[lang]["title"])}</a></li>' for s in related)
    home="/" if ru else "/en/"
    body=f'''<main id="content" class="case-page"><nav class="case-breadcrumb" aria-label="{'Путь' if ru else 'Breadcrumb'}"><a href="{home}">{'Портфолио' if ru else 'Portfolio'}</a><span aria-hidden="true">/</span><a href="{base(lang)}">{'Исследования' if ru else 'Research'}</a><span aria-hidden="true">/</span><a href="{path(lang,'topic/'+e['topic']+'/')}">{TOPICS[e['topic']][lang]}</a></nav>
<article class="case-article"><header class="case-intro">{badges(e,lang)}<h1>{esc(c["title"])}</h1><p class="section-lead">{esc(c["description"])}</p><p class="case-byline"><a href="{home}#experience">{esc(profile["name"])}</a> · {published}: <time datetime="{e["published"]}">{e["published"]}</time></p></header><nav class="case-toc" aria-label="{'Содержание' if ru else 'Contents'}"><h2>{'Содержание' if ru else 'Contents'}</h2><ul>{toc}<li><a href="#sources">{source_label}</a></li></ul></nav>
{sections}<section id="sources"><h2>{source_label}</h2><p>{'Ссылки зафиксированы на конкретных ревизиях публичного репозитория. Схема выше — пояснение исследования, а не утверждение о промышленной эксплуатации.' if ru else 'Links are pinned to specific public repository revisions. The diagram explains the study; it does not assert production deployment.'}</p><p>{esc(e["arl_id"])}</p><ul class="case-source-links">{sources}</ul></section></article>
<aside class="case-related"><h2>{'Другие исследования' if ru else 'Related research'}</h2><ul>{related_html}</ul><a href="{base(lang)}">{'Все исследования' if ru else 'All studies'} →</a></aside></main>'''
    schema={"@type":"TechArticle","headline":c["title"],"description":c["description"],"author":{"@type":"Person","@id":ORIGIN+"#person","name":profile["name"]},"mainEntityOfPage":pairs(suffix)[lang],"datePublished":e["published"],"articleSection":[SECTIONS[k][lang] for k in SECTIONS],"citation":[s["url"] for s in e["sources"]],"isPartOf":{"@type":"CollectionPage","@id":pairs()[lang]}}
    return shell(lang,suffix,c["title"],c["description"],body,schema,profile,article=True)

def write_pages(output,doc,profiles):
    for lang in LOCALES:
        for spec in list_pages(doc):
            target=output/path(lang,spec[0]).lstrip("/")/"index.html"; target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text(build_list(doc,spec,lang,profiles[lang]),encoding="utf-8")
        for e in doc["studies"]:
            target=output/path(lang,e["slug"]+"/").lstrip("/")/"index.html"; target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text(build_article(doc,e,lang,profiles[lang]),encoding="utf-8")

