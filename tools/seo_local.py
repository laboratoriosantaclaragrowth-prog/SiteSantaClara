"""SEO local do site: dados estruturados (JSON-LD), breadcrumbs, sitemap e llms.txt.

Uso: python tools/seo_local.py
Pode rodar de novo sempre que mudar páginas: ele regrava os blocos que gera.
"""
import html
import json
import re
import subprocess
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://laboratoriosantaclaramg.com.br/"
BUSINESS_ID = BASE + "#laboratorio"
MAPS = "https://www.google.com/maps/search/?api=1&query=Laborat%C3%B3rio+Santa+Clara%2C+Rua+Amazonas+15%2C+Ara%C3%A7ua%C3%AD%2C+MG"
CITIES = ["Araçuaí", "Itinga", "Coronel Murta", "Virgem da Lapa", "Francisco Badaró"]
EXAMS = [("Hemograma completo", "hemograma"), ("Glicemia", "glicemia"), ("Colesterol e frações", "colesterol"),
         ("Exame de urina", "exame-de-urina"), ("Exame de fezes", "exame-de-fezes"), ("Eletrocardiograma (ECG)", "eletrocardiograma")]
SECTIONS = {"exames": ("Exames", BASE + "exames/"), "blog": ("Blog", BASE + "blog/"),
            "contato": ("Contato", None), "santa-clara-ate-voce": ("Coleta domiciliar", None)}

ADDRESS = {"@type": "PostalAddress", "streetAddress": "Rua Amazonas, 15 - Nova Terra", "addressLocality": "Araçuaí",
           "addressRegion": "MG", "postalCode": "39604-028", "addressCountry": "BR"}
BUSINESS = {
    "@type": ["MedicalClinic", "DiagnosticLab"],
    "@id": BUSINESS_ID,
    "name": "Laboratório Santa Clara",
    "description": ("Laboratório de análises clínicas em Araçuaí, MG, há 48 anos. Exames de sangue, urina e fezes, "
                    "eletrocardiograma e coleta domiciliar."),
    "url": BASE,
    "logo": BASE + "logo.png",
    "image": [BASE + "assets/compartilhar.jpg", BASE + "assets/fotos/fachada-laboratorio-santa-clara.webp",
              BASE + "assets/fotos/recepcao-atendimento.webp"],
    "telephone": "+55 33 98752-1448",
    "address": ADDRESS,
    "hasMap": MAPS,
    "areaServed": [{"@type": "City", "name": f"{c}, MG"} for c in CITIES],
    "sameAs": ["https://www.instagram.com/laboratoriosantaclara/", "https://www.facebook.com/santaclara.laboratorio/"],
    "contactPoint": {"@type": "ContactPoint", "telephone": "+55 33 98752-1448", "contactType": "customer service",
                     "areaServed": "BR", "availableLanguage": "Portuguese"},
    "availableService": [{"@type": "MedicalTest", "name": n, "url": f"{BASE}exames/{s}/"} for n, s in EXAMS],
}
# Versão curta para citar o laboratório dentro das outras páginas
BUSINESS_REF = {"@type": ["MedicalClinic", "DiagnosticLab"], "@id": BUSINESS_ID, "name": "Laboratório Santa Clara",
                "url": BASE, "telephone": "+55 33 98752-1448", "address": ADDRESS}

LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
GENERATED = '<script type="application/ld+json" data-seo="breadcrumb">'


def pages():
    out = subprocess.run(["git", "ls-files", "*.html"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    return [f for f in out if f == "index.html" or f.split("/")[0] in SECTIONS]


def text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def swap_business(node):
    """Troca qualquer citação antiga do laboratório pela versão completa e padronizada."""
    if isinstance(node, dict):
        if node.get("@id") == BUSINESS_ID or node.get("@type") == "MedicalClinic":
            return dict(BUSINESS_REF)
        return {k: swap_business(v) for k, v in node.items()}
    if isinstance(node, list):
        return [swap_business(v) for v in node]
    return node


def faq(page):
    section = re.search(r'<section class="info-container patient-faq home-faq".*?</section>', page, re.S).group(0)
    items = []
    for block in re.findall(r"<details.*?</details>", section, re.S):
        question = text(re.search(r"<summary[^>]*>(.*?)</summary>", block, re.S).group(1))
        answer = text(re.search(r"<p[^>]*>(.*?)</p>", block[block.find("</summary>"):], re.S).group(1))
        items.append({"@type": "Question", "name": question, "acceptedAnswer": {"@type": "Answer", "text": answer}})
    return {"@type": "FAQPage", "@id": BASE + "#perguntas-frequentes", "mainEntity": items}


def home(page):
    blocks = LD.findall(page)
    webpage = json.loads(blocks[0])
    # Numa segunda rodada o bloco já é o @graph: pega só a página de dentro dele
    while "@graph" in webpage:
        webpage = next(n for n in webpage["@graph"] if n.get("@type") == "WebPage" or "@graph" in n)
    webpage.pop("@context", None)
    webpage.pop("publisher", None)
    webpage.update({"@id": BASE + "#pagina", "isPartOf": {"@id": BASE + "#site"}, "about": {"@id": BUSINESS_ID},
                    "primaryImageOfPage": BASE + "assets/compartilhar.jpg"})
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": BASE + "#site", "url": BASE, "name": "Laboratório Santa Clara",
         "alternateName": "Santa Clara Laboratório Araçuaí", "inLanguage": "pt-BR", "publisher": {"@id": BUSINESS_ID}},
        BUSINESS, webpage, faq(page)]}
    new = '<script type="application/ld+json">' + json.dumps(graph, ensure_ascii=False, indent=1) + "</script>"
    first = LD.search(page)
    return page[:first.start()] + new + page[first.end():]


def breadcrumb(path, page):
    parts = path.split("/")[:-1]  # sem o index.html
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", re.sub(r"<template[\s\S]*?</template>", "", page), re.S)
    items = [("Início", BASE)]
    name, url = SECTIONS[parts[0]]
    if len(parts) > 1 and url:
        items.append((name, url))
    items.append((text(h1.group(1)) if h1 else name, BASE + "/".join(parts) + "/"))
    data = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}
    return GENERATED + json.dumps(data, ensure_ascii=False) + "</script>"


def main():
    changed = 0
    for path in pages():
        file = ROOT / path
        page = file.read_text(encoding="utf-8")
        before = page
        page = re.sub(re.escape(GENERATED) + r".*?</script>", "", page, flags=re.S)
        if path == "index.html":
            page = home(page)
        else:
            def fix(m):
                return '<script type="application/ld+json">' + json.dumps(
                    swap_business(json.loads(m.group(1))), ensure_ascii=False, indent=1) + "</script>"
            page = LD.sub(fix, page)
            page = page.replace("</head>", breadcrumb(path, page) + "</head>", 1)
        if page != before:
            file.write_text(page, encoding="utf-8", newline="")
            changed += 1

    # Sitemap com a data da última mudança de cada página
    today = date.today().isoformat()
    dirty = set(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.split())
    entries = []
    for path in sorted(pages(), key=lambda p: (p != "index.html", p.count("/"), p)):
        last = subprocess.run(["git", "log", "-1", "--format=%cs", "--", path], cwd=ROOT,
                              capture_output=True, text=True).stdout.strip()
        when = today if path in dirty or not last else last
        loc = BASE + path.replace("index.html", "")
        entries.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{when}</lastmod>\n  </url>")
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "\n".join(entries) + "\n</urlset>\n", encoding="utf-8", newline="\n")
    print(f"páginas atualizadas: {changed}; sitemap: {len(entries)} endereços")


if __name__ == "__main__":
    main()
