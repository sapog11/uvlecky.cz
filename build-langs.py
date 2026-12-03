# -*- coding: utf-8 -*-
"""
Generuje všechny stránky webu ve čtyřech jazycích.

Zdroje:
  src/index.html          hlavní stránka (celá, se šablonou webu)
  src/pages/<slug>.html   vnitřní stránky — jen obsah; hlavičku, patičku,
                          styly a skripty si vezmou z src/index.html

Překlady jsou v atributech data-lang-ru / data-lang-ua / data-lang-en.
Tento skript je "zapeče" přímo do HTML, aby je Googlebot viděl jako
skutečný text stránky (atributy se neindexují).

Prvky s data-only="tr" (témata pro cizince) jsou jen v překladech,
z české verze se vypustí; data-only="cs" naopak jen v české.

Výstup: public/index.html (cs), public/ru/, public/ua/, public/en/
        a pro každou vnitřní stránku public/<slug>/, public/ru/<slug>/ …

Spuštění po každé změně ve src/ (soubory v public/ needitovat, přepíší se):
    python build-langs.py
"""

import html
import json
import re
import os
from bs4 import BeautifulSoup

ROOT   = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(ROOT, "public")
MASTER = os.path.join(ROOT, "src", "index.html")
PAGES  = os.path.join(ROOT, "src", "pages")
SITE   = "https://uvlecky.cz"

# kód v data-lang-* -> (adresář, hreflang, html lang)
LANGS = {
    "ru": ("ru", "ru", "ru"),
    "ua": ("ua", "uk", "uk"),
    "en": ("en", "en", "en"),
    "de": ("de", "de", "de"),
}

# titulek a popis hlavní stránky v překladech (česká verze je ve src/index.html)
TITLES = {
    "ru": "Терапевт для иностранцев, Усти-над-Лабем — по-русски | U Vlečky",
    "ua": "Терапевт Ústí nad Labem — україномовний сімейний лікар | U Vlečky",
    "en": "English-speaking doctor in Ústí nad Labem – PVZP and VZP accepted",
    # Pozor na délku: co je přes ~65 znaků, Google v výsledcích ořízne.
    "de": "Blutuntersuchung ohne Überweisung — Ústí nad Labem | U Vlečky",
}

DESCRIPTIONS = {
    "ru": ("Русскоговорящий терапевт в Усти-над-Лабем принимает новых пациентов из всего Устецкого края. Все страховые и PVZP для иностранцев. Анализы крови без направления от 22 Kč."),
    "ua": ("Україномовний сімейний лікар-терапевт реєструє нових пацієнтів з "
           "Ústí nad Labem, Děčín, Litoměřice та всього Устецького краю. "
           "Приймаємо VZP і PVZP для іноземців. Аналізи крові без направлення від 22 Kč. "
           "U Vlečky 3086/6."),
    "en": ("English-speaking general practitioner in Ústí nad Labem accepting new "
           "patients. We take VZP and PVZP insurance for foreigners. Russian and "
           "Ukrainian spoken too. Blood tests without a referral from 22 CZK. "
           "U Vlečky 3086/6."),
    "de": ("Russischsprachige Ärztin und Blutuntersuchungen ohne Überweisung in Ústí nad Labem — ca. 25 Minuten hinter der sächsischen Grenze. Tests ab 22 Kč, Termin online."),
}

# Klíčová slova hlavní stránky. Dřív tu byl jeden společný česko-ruský seznam,
# který dostaly i ukrajinská, anglická a německá verze — ty tak neměly ani jedno
# slovo ve svém jazyce. Každá verze má teď vlastní sadu: lékař a registrace,
# odběry včetně názvů vyšetření (TSH, CRP, PSA, HbA1c…), žádanka, potvrzení
# a okolní města. Názvy jednotlivých testů na /odbery/ doplňuje request_form_seo
# rovnou z ceníku, tady jsou jen ty nejhledanější.
KEYWORDS = {
    "cs": (
        "praktický lékař Ústí nad Labem, praktická lékařka Ústí nad Labem, "
        "poliklinika U Vlečky, uvlecky.cz, registrace k praktickému lékaři Ústí, "
        "volná místa praktický lékař Ústecký kraj, lékař přijímá nové pacienty Ústí, "
        "odběry krve Ústí nad Labem, odběr krve bez žádanky, krevní testy samoplátce, "
        "laboratorní vyšetření Ústí nad Labem, žádanka od lékaře, vyšetření se žádankou, "
        "odběrová místnost U Vlečky, DIAGNOSTIKA s.r.o. Ústí nad Labem, "
        "vitamín D vyšetření, TSH štítná žláza, protilátky anti-TPO, cholesterol a lipidy, "
        "jaterní testy ALT AST GGT, kreatinin a urea, krevní obraz, glykémie HbA1c, "
        "ferritin a železo, vitamín B12, kyselina listová, CRP zánět, PSA prostata, "
        "onkomarkery CEA CA 125 CA 19-9, hormony testosteron estradiol, kortizol prolaktin, "
        "hepatitida B a C, borelióza test, PCR vyšetření, alergie IgE, "
        "preventivní prohlídka, pracovnělékařská prohlídka Ústí nad Labem, "
        "posudek do autoškoly, potvrzení pro zaměstnavatele, zdravotní průkaz, "
        "předoperační vyšetření, neschopenka, výpis ze zdravotní dokumentace, "
        "očkování Ústí nad Labem, praktický lékař Děčín, praktický lékař Teplice, "
        "praktický lékař Litoměřice, praktický lékař Most, praktický lékař Lovosice, "
        "pronájem ordinace Ústí nad Labem, parkování u polikliniky"
    ),
    "ru": (
        "терапевт Усти-над-Лабем, русскоговорящий врач Чехия, врач для иностранцев Чехия, "
        "регистрация к терапевту Чехия, поликлиника U Vlečky, врач принимает новых пациентов, "
        "анализы крови Усти-над-Лабем, анализы крови без направления, платные анализы Чехия, "
        "žádanka направление от врача, направление на анализы Чехия, "
        "лаборатория Усти-над-Лабем, DIAGNOSTIKA Усти-над-Лабем, "
        "анализ на витамин D, анализ ТТГ щитовидная железа, антитела анти-ТПО, "
        "холестерин ЛПНП ЛПВП, печёночные пробы АЛТ АСТ ГГТ, креатинин и мочевина, "
        "общий анализ крови, глюкоза и гликированный гемоглобин HbA1c, ферритин и железо, "
        "витамин B12, фолиевая кислота, СРБ воспаление, ПСА простата, "
        "онкомаркеры РЭА CA 125 CA 19-9, гормоны тестостерон эстрадиол, кортизол пролактин, "
        "гепатит B и C, боррелиоз после клеща, ПЦР анализ, аллергия IgE, "
        "профилактический осмотр, медосмотр на работу Усти-над-Лабем, "
        "справка в автошколу Чехия, справка для работодателя, санитарная книжка, "
        "предоперационное обследование, больничный, выписка из медкарты, "
        "прививки Чехия, страховки VZP OZP ČPZP PVZP, терапевт Дечин, терапевт Теплице, "
        "терапевт Литомержице, терапевт Мост, аренда кабинета Усти-над-Лабем, "
        "парковка у поликлиники"
    ),
    "ua": (
        "терапевт Усті-над-Лабем, україномовний лікар Чехія, сімейний лікар для іноземців, "
        "реєстрація до терапевта Чехія, поліклініка U Vlečky, лікар приймає нових пацієнтів, "
        "аналізи крові Усті-над-Лабем, аналізи крові без направлення, платні аналізи Чехія, "
        "žádanka направлення від лікаря, направлення на аналізи Чехія, "
        "лабораторія Усті-над-Лабем, DIAGNOSTIKA Усті-над-Лабем, "
        "аналіз на вітамін D, аналіз ТТГ щитоподібна залоза, антитіла анти-ТПО, "
        "холестерин ЛПНЩ ЛПВЩ, печінкові проби АЛТ АСТ ГГТ, креатинін і сечовина, "
        "загальний аналіз крові, глюкоза та глікований гемоглобін HbA1c, феритин і залізо, "
        "вітамін B12, фолієва кислота, СРБ запалення, ПСА простата, "
        "онкомаркери РЕА CA 125 CA 19-9, гормони тестостерон естрадіол, кортизол пролактин, "
        "гепатит B і C, бореліоз після кліща, ПЛР аналіз, алергія IgE, "
        "профілактичний огляд, медогляд на роботу Усті-над-Лабем, "
        "довідка в автошколу Чехія, довідка для роботодавця, санітарна книжка, "
        "передопераційне обстеження, лікарняний, виписка з медкартки, "
        "щеплення Чехія, страховки VZP OZP ČPZP PVZP, терапевт Дечин, терапевт Тепліце, "
        "терапевт Літомержице, терапевт Мост, оренда кабінету Усті-над-Лабем, "
        "паркування біля поліклініки"
    ),
    "en": (
        "English-speaking doctor Ústí nad Labem, GP for foreigners Czech Republic, "
        "register with a GP in Czechia, Poliklinika U Vlečky, doctor accepting new patients, "
        "blood tests Ústí nad Labem, blood tests without a referral, self-pay blood tests Czechia, "
        "žádanka doctor referral, lab tests without insurance, "
        "laboratory Ústí nad Labem, DIAGNOSTIKA Ústí nad Labem, "
        "vitamin D test, TSH thyroid test, anti-TPO antibodies, cholesterol LDL HDL, "
        "liver tests ALT AST GGT, creatinine and urea, full blood count, "
        "glucose and HbA1c, ferritin and iron, vitamin B12, folate, CRP inflammation, "
        "PSA prostate test, tumour markers CEA CA 125 CA 19-9, "
        "hormones testosterone oestradiol, cortisol prolactin, hepatitis B and C, "
        "Lyme disease test, PCR test, allergy IgE, preventive check-up, "
        "occupational medical examination, driving licence medical certificate, "
        "certificate for an employer, food handler certificate, pre-operative examination, "
        "sick note, medical records extract, vaccination Czech Republic, "
        "VZP OZP ČPZP PVZP insurance, doctor Děčín, doctor Teplice, doctor Litoměřice, "
        "doctor Most, medical office to rent Ústí nad Labem, parking at the clinic"
    ),
    "de": (
        "Hausarzt Ústí nad Labem, Arzt Aussig, russischsprachige Ärztin Tschechien, "
        "Arzt für Ausländer Tschechien, Arzt nahe der sächsischen Grenze, Arzt nahe Dresden, "
        "Poliklinika U Vlečky, Blutuntersuchung ohne Überweisung, Bluttest Selbstzahler Tschechien, "
        "Laborwerte ohne Überweisung, žádanka Überweisungsschein, Labor Ústí nad Labem, "
        "DIAGNOSTIKA Ústí nad Labem, Vitamin-D-Test, TSH Schilddrüse, anti-TPO Antikörper, "
        "Cholesterin LDL HDL, Leberwerte ALT AST GGT, Kreatinin und Harnstoff, "
        "großes Blutbild, Blutzucker und HbA1c, Ferritin und Eisen, Vitamin B12, Folsäure, "
        "CRP Entzündungswert, PSA Prostata, Tumormarker CEA CA 125 CA 19-9, "
        "Hormone Testosteron Östradiol, Cortisol Prolaktin, Hepatitis B und C, "
        "Borreliose Test nach Zeckenbiss, PCR Test, Allergie IgE, Vorsorgeuntersuchung, "
        "arbeitsmedizinische Untersuchung, Führerschein ärztliches Gutachten, "
        "Bescheinigung für den Arbeitgeber, Gesundheitszeugnis, Voruntersuchung vor OP, "
        "Krankschreibung, Auszug aus der Krankenakte, Impfung Tschechien, "
        "Blutuntersuchung günstig Tschechien, Arzt ohne Wartezeit, Praxisräume zu vermieten "
        "Ústí nad Labem, Parkplatz an der Poliklinik"
    ),
}

OG_LOCALE = {"ru": "ru_RU", "ua": "uk_UA", "en": "en_GB", "de": "de_DE"}
HREFLANG_TO_DIR = {"cs": "", "ru": "ru/", "uk": "ua/", "en": "en/", "de": "de/"}


def page_paths():
    """Cesty všech stránek webu: "/" a "/<slug>/"."""
    out = ["/"]
    if os.path.isdir(PAGES):
        for name in sorted(os.listdir(PAGES)):
            if name.endswith(".html"):
                out.append("/%s/" % name[:-5])
    return out


def url(lang_dir, path):
    """"ru/" + "/odbery/" -> "/ru/odbery/"."""
    return "/" + lang_dir + path.lstrip("/")


def hreflang_block(soup, path):
    """Sada <link rel=alternate> na jazykové verze TÉTO stránky."""
    out = []
    for code, d in (("cs", ""), ("ru", "ru/"), ("uk", "ua/"), ("en", "en/"), ("de", "de/"), ("x-default", "")):
        tag = soup.new_tag("link", rel="alternate", href=SITE + url(d, path))
        tag["hreflang"] = code
        out.append(tag)
    return out


def fix_head(soup, lang, path, title=None, desc=None):
    """Sjednotí hlavičku: title, description, canonical, hreflang, og."""
    canonical = SITE + url(LANGS[lang][0] + "/" if lang else "", path)
    if lang:
        soup.html["lang"] = LANGS[lang][2]
    if title and soup.title:
        soup.title.string = title
    if desc:
        d = soup.find("meta", attrs={"name": "description"})
        if d:
            d["content"] = desc

    can = soup.find("link", attrs={"rel": "canonical"})
    if can:
        can["href"] = canonical

    for old in soup.find_all("link", attrs={"rel": "alternate"}):
        old.decompose()
    anchor = soup.find("link", attrs={"rel": "canonical"})
    for tag in reversed(hreflang_block(soup, path)):
        anchor.insert_after(tag)

    og_url = soup.find("meta", attrs={"property": "og:url"})
    if og_url:
        og_url["content"] = canonical
    if title:
        og_t = soup.find("meta", attrs={"property": "og:title"})
        if og_t:
            og_t["content"] = title
    if desc:
        og_d = soup.find("meta", attrs={"property": "og:description"})
        if og_d:
            og_d["content"] = desc
    if lang and not soup.find("meta", attrs={"property": "og:locale"}):
        loc = soup.new_tag("meta")
        loc["property"] = "og:locale"
        loc["content"] = OG_LOCALE[lang]
        soup.find("meta", attrs={"property": "og:url"}).insert_after(loc)


def make_switcher_links(soup, lang, path):
    """Přepínač jazyků = skutečné odkazy na jazykové verze TÉTO stránky."""
    menu = soup.select_one(".lang-menu")
    if not menu:
        return
    current = {None: "cs", "ru": "ru", "ua": "uk", "en": "en", "de": "de"}[lang]
    for a in menu.find_all("a"):
        code = a.get("hreflang")
        if code not in HREFLANG_TO_DIR:
            continue
        a["href"] = url(HREFLANG_TO_DIR[code], path)
        if code == current:
            a["class"] = "active"
        elif a.has_attr("class"):
            del a["class"]
    cur = soup.find(id="langCur")
    if cur:
        cur.string = {"cs": "CS", "ru": "RU", "uk": "UA", "en": "EN", "de": "DE"}[current]


def localize_links(soup, lang):
    """Odkazy mezi stránkami webu vedou v překladu na stejnou jazykovou verzi."""
    paths = page_paths()
    d = LANGS[lang][0] + "/"
    for a in soup.find_all(href=True):
        if a.find_parent(class_="lang-menu"):
            continue
        href = a["href"]
        base, _, frag = href.partition("#")
        if base in paths:
            a["href"] = url(d, base) + ("#" + frag if frag else "")


def apply_only(soup, keep):
    """Vypustí prvky určené jen pro druhou skupinu jazyků (data-only="cs"|"tr"|"de"|"tr-not-de").

    keep je množina hodnot, které na stránce zůstanou: čeština {"cs"},
    překlady {"tr", "tr-not-de"}, němčina {"tr", "de"} — německá verze má
    navíc vlastní bloky pro návštěvníky z Německa."""
    if isinstance(keep, str):
        keep = {keep}
    removed = 0
    for el in soup.select("[data-only]"):
        if el.get("data-only") not in keep:
            el.decompose()
            removed += 1
        else:
            del el["data-only"]
    return removed


def bake_translations(soup, lang):
    """Nahradí obsah prvků překladem z data-lang-<lang>; atributy (alt, aria-label,
    placeholder, title) se berou z data-lang-<lang>-<atribut>."""
    attr = "data-lang-" + lang
    count = 0
    for el in soup.select("[%s]" % attr):
        val = el.get(attr)
        if not val:
            continue
        frag = BeautifulSoup(val, "html.parser")
        el.clear()
        for child in list(frag.contents):
            el.append(child)
        count += 1
    for name in ("alt", "aria-label", "placeholder", "title"):
        key = "%s-%s" % (attr, name)
        for el in soup.select("[%s]" % key):
            el[name] = el[key]
            count += 1
    return count


def inject_faq_schema(soup):
    """FAQPage JSON-LD sestavené přímo z přeložených <details class="faq-item">.

    Schéma tak vždy odpovídá viditelnému textu dané stránky a jazyka —
    Google nesoulad mezi schématem a obsahem penalizuje.
    Funkce je idempotentní (starý FAQPage blok nejdřív odstraní).
    """
    for old in soup.find_all("script", attrs={"type": "application/ld+json"}):
        if old.string and '"FAQPage"' in old.string:
            old.decompose()

    items = []
    for d in soup.select("details.faq-item"):
        s = d.find("summary")
        p = d.find("p")
        if not (s and p):
            continue
        items.append({
            "@type": "Question",
            "name": s.get_text(" ", strip=True),
            "acceptedAnswer": {"@type": "Answer", "text": p.get_text(" ", strip=True)},
        })
    if not items:
        return 0

    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": items}
    tag = soup.new_tag("script", type="application/ld+json")
    tag.string = json.dumps(data, ensure_ascii=False, indent=2)
    anchors = soup.find_all("script", attrs={"type": "application/ld+json"})
    if anchors:
        anchors[-1].insert_after(tag)
    else:
        soup.head.append(tag)
    return len(items)


def tag_schema_entity(soup):
    """Přidá @id, aby Google chápal všechny mutace jako JEDEN podnik, ne čtyři."""
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        txt = script.string or ""
        if '"@type": "MedicalBusiness"' in txt and '"@id"' not in txt:
            txt = txt.replace('"@type": "MedicalBusiness",',
                              '"@type": "MedicalBusiness",\n  "@id": "%s/#organization",' % SITE, 1)
        if '"@type": "LocalBusiness"' in txt and '"@id"' not in txt:
            txt = txt.replace('"@type": "LocalBusiness",',
                              '"@type": "LocalBusiness",\n  "@id": "%s/#localbusiness",' % SITE, 1)
        script.string = txt


def page_from_master(master_html, page_html):
    """Vnitřní stránka = šablona hlavní stránky bez jejího obsahu + obsah stránky.

    Zdroj stránky obsahuje:
      <script type="application/json" id="page-meta"> {title:{cs..}, description:{cs..}}
      <style id="page-style">          přidá se do <head>
      <div id="page-main">             obsah, vloží se do <main> před patičku
      <script id="page-script">        přidá se na konec <body>
    """
    soup = BeautifulSoup(master_html, "html.parser")
    page = BeautifulSoup(page_html, "html.parser")
    meta = json.loads(page.find(id="page-meta").string)

    hero = soup.select_one("section.hero-pin")
    if hero:
        hero.decompose()
    main = soup.select_one("main.page")
    footer = main.select_one("footer.site-footer")
    for child in list(main.children):
        if child is not footer:
            child.extract()
    content = page.find(id="page-main")
    for child in list(content.children):
        footer.insert_before(child)

    style = page.find(id="page-style")
    if style:
        del style["id"]
        soup.head.append(style)
    script = page.find(id="page-script")
    if script:
        del script["id"]
        soup.body.append(script)

    # navigace v hlavičce míří na sekce hlavní stránky
    for a in soup.select("header.site-header a[href^='#']"):
        a["href"] = "/" + a["href"] if a["href"] != "#top" else "/"

    return soup, meta


def write(soup, lang, path):
    rel = (LANGS[lang][0] + "/" if lang else "") + path.lstrip("/")
    outdir = os.path.join(PUBLIC, rel)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "index.html"), "w", encoding="utf-8") as f:
        f.write(str(soup))


def request_form_seo(soup, lang, keywords, schema):
    """Stránka s žádankou (var FORM = [...] ve skriptu stránky): vyrenderuje
    všechna vyšetření, ceny a popisy bloků přímo do HTML (#groups), aby je
    vyhledávače viděly i bez JavaScriptu, a doplní je do keywords a do
    katalogu nabídek ve schema. Skript stránky obsah po načtení nahradí
    interaktivní žádankou."""
    host = soup.find(id="groups")
    script = next((t for t in soup.find_all("script") if t.string and "var FORM = " in t.string), None)
    if host is None or script is None:
        return keywords, schema
    m = re.search(r"var FORM = (\[.*?\]);\n", script.string)
    if not m:
        return keywords, schema
    form = json.loads(m.group(1))
    key = lang or "cs"
    czk = "CZK" if key == "en" else "Kč"
    ask = {"cs": "na dotaz", "en": "on request", "ru": "по запросу", "ua": "за запитом", "de": "auf Anfrage"}[key]
    def price(p):
        return ask if p is None else "{:,}".format(p).replace(",", " ") + " " + czk
    def t(d):
        return d.get(key) or d.get("cs", "")
    out = []
    for sh in form:
        cols = []
        for sec in sh["secs"]:
            rows = "".join('<div class="zf-row"><span class="zf-n">%s</span><span class="zf-p">%s</span><span class="zf-dot"><i></i></span></div>'
                           % (html.escape(r[1]), price(r[2])) for r in sec["rows"])
            desc = '<p class="zf-d">%s</p>' % html.escape(t(sec["d"])) if sec.get("d") else ""
            cols.append('<section class="zf-sec"><header class="zf-h"><h3 style="font:inherit;margin:0">%s</h3></header>%s%s</section>'
                        % (html.escape(t(sec["n"])), desc, rows))
        out.append('<div class="zf-paper" style="--tint:%s;--acc:%s"><div class="zf-brand"><div><strong>DIAGNOSTIKA</strong></div>'
                   '<h3 class="zf-title" style="margin:0">%s<small>%s</small></h3></div><div class="zf-cols">%s</div></div>'
                   % (sh["tint"], sh["acc"], html.escape(t(sh["n"])), html.escape(sh["form"]), "".join(cols)))
    host.clear()
    host.append(BeautifulSoup("".join(out), "html.parser"))

    words = []
    for sh in form:
        words.append(t(sh["n"]))
        for sec in sh["secs"]:
            words.append(t(sec["n"]))
            words.extend(r[1] for r in sec["rows"])
    if keywords is not None:
        have = {w.strip().lower() for w in keywords.split(",")}
        extra = []
        for w in words:
            w = w.replace("  ", " ").strip()
            if w and w.lower() not in have:
                have.add(w.lower()); extra.append(w)
        keywords = keywords.rstrip(", ") + ", " + ", ".join(extra)

    if isinstance(schema, dict):
        cats, prices = [], []
        for sh in form:
            for sec in sh["secs"]:
                offers = []
                for r in sec["rows"]:
                    offer = {"@type": "Offer", "priceCurrency": "CZK",
                             "itemOffered": {"@type": "MedicalTest", "name": r[1]}}
                    if r[2] is not None:
                        offer["price"] = str(r[2]); prices.append(r[2])
                    offers.append(offer)
                cat = {"@type": "OfferCatalog", "name": "%s — %s" % (t(sh["n"]), t(sec["n"])), "itemListElement": offers}
                if sec.get("d"):
                    cat["description"] = t(sec["d"])
                cats.append(cat)
        schema = dict(schema)
        oc = dict(schema.get("hasOfferCatalog") or {"@type": "OfferCatalog", "name": schema.get("name", "")})
        oc["itemListElement"] = cats
        schema["hasOfferCatalog"] = oc
        if prices:
            schema["priceRange"] = "%d–%d CZK" % (min(prices), max(prices))
    return keywords, schema


def finish(soup, lang, path, title, desc, keywords=None, schema=None):
    """Společný závěr pro každou stránku a jazyk. Vrací (počet překladů, FAQ).

    keywords a schema (JSON-LD) přicházejí z page-meta vnitřní stránky, už v
    jazyce dané mutace."""
    if lang:
        apply_only(soup, {"tr", "de"} if lang == "de" else {"tr", "tr-not-de"})
        n = bake_translations(soup, lang)
        localize_links(soup, lang)
    else:
        n = apply_only(soup, {"cs"})
    fix_head(soup, lang, path, title, desc)
    make_switcher_links(soup, lang, path)
    keywords, schema = request_form_seo(soup, lang, keywords, schema)
    tag_schema_entity(soup)
    faq = inject_faq_schema(soup)
    if keywords:
        kw = soup.find("meta", attrs={"name": "keywords"})
        if kw:
            kw["content"] = keywords
    if schema:
        tag = soup.new_tag("script", type="application/ld+json")
        tag.string = json.dumps(schema, ensure_ascii=False, indent=2)
        soup.head.append(tag)
    write(soup, lang, path)
    return n, faq


if __name__ == "__main__":
    print("Generuji stranky...")
    with open(MASTER, encoding="utf-8") as f:
        master_html = f.read()

    for lang in LANGS:
        n, faq = finish(BeautifulSoup(master_html, "html.parser"), lang, "/",
                        TITLES[lang], DESCRIPTIONS[lang], KEYWORDS[lang])
        print("  /%s/  -> %d prvku prelozeno, FAQ %d otazek" % (LANGS[lang][0], n, faq))
    n, faq = finish(BeautifulSoup(master_html, "html.parser"), None, "/", None, None,
                    KEYWORDS["cs"])
    print("  /      -> cestina, vypusteno %d prvku pro cizince, FAQ %d otazek" % (n, faq))

    for path in page_paths()[1:]:
        with open(os.path.join(PAGES, path.strip("/") + ".html"), encoding="utf-8") as f:
            page_html = f.read()
        for lang in [None] + list(LANGS):
            soup, meta = page_from_master(master_html, page_html)
            key = lang or "cs"
            n, faq = finish(soup, lang, path, meta["title"][key], meta["description"][key],
                            meta.get("keywords", {}).get(key), meta.get("schema", {}).get(key))
            print("  %-22s %s: %d, FAQ %d" % (path, key, n, faq))
    print("Hotovo.")
