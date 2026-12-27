"""Build the bilingual static site using only Python's standard library."""
import argparse
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote, quote_plus, urlsplit
import xml.etree.ElementTree as ET
from security_policy import digest, policy

ROOT = Path(__file__).resolve().parents[1]
ROUTES = [
    ("index.html", "es/index.html", "Home", "Inicio"),
    ("about.html", "es/nosotros.html", "About", "Nosotros"),
    ("services.html", "es/servicios.html", "Services", "Servicios"),
    ("plants.html", "es/plantas.html", "Plants", "Plantas"),
    ("gallery.html", "es/galeria.html", "Gallery", "Galería"),
    ("contact.html", "es/contacto.html", "Contact", "Contacto"),
    ("privacy.html", "es/privacidad.html", "Privacy", "Privacidad"),
    ("clusia-hedge-homestead.html", "es/setos-clusia-homestead.html", "Clusia", "Clusia"),
    ("podocarpus-hedge-homestead.html", "es/setos-podocarpus-homestead.html", "Podocarpus", "Podocarpus"),
    ("cocoplum-hedge-homestead.html", "es/setos-cocoplum-homestead.html", "Cocoplum", "Cocoplum"),
    ("wholesale-nursery-homestead.html", "es/vivero-mayorista-homestead.html", "Wholesale", "Venta mayorista"),
]


def location_values(config):
    values = {}
    for key in ("retail", "wholesale"):
        site = config[key]
        phone = site["phone"]
        if not re.fullmatch(r"1[0-9]{10}", phone):
            raise ValueError("Expected a US number with country code")
        prefix = key.upper()
        values[prefix] = phone
        values[prefix + "_DISPLAY"] = f"({phone[1:4]}) {phone[4:7]}-{phone[7:]}"
        values[prefix + "_STREET"] = site["street"]
        values[prefix + "_ZIP"] = site["zip"]
        address = site["street"] + ", Homestead, FL " + site["zip"]
        values[prefix + "_ADDRESS"] = address
        values[prefix + "_MAP"] = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(address)
    values["HOURS"] = config["retail"]["hours"]
    return values


def route_url(path):
    return "/" + path.removesuffix("index.html")


def build(output):
    config = json.loads((ROOT / "config/site.json").read_text(encoding="utf-8"))
    base = config["url"].rstrip("/")
    parts = urlsplit(base)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.path or parts.query or parts.fragment:
        raise ValueError("site.url must be an absolute HTTPS URL")
    if config["analytics_id"] and not re.fullmatch(r"G-[A-Z0-9]+", config["analytics_id"]):
        raise ValueError("Invalid GA4 measurement ID")
    if not re.fullmatch(r"[0-9]{8,15}", config["retail"]["phone"]):
        raise ValueError("WhatsApp number must contain international digits only")
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", config["email"]):
        raise ValueError("Invalid contact email")
    esc = html.escape
    script_hash = digest((ROOT / "main.js").read_bytes())
    assistant_hash = digest((ROOT / "assistant.js").read_bytes())
    style_hash = digest((ROOT / "main.css").read_bytes())
    script_version = script_hash.removeprefix("sha256-")[:12].replace("/", "_").replace("+", "-")
    style_version = style_hash.removeprefix("sha256-")[:12].replace("/", "_").replace("+", "-")
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for pair in ROUTES:
        for lang_index, lang in enumerate(("en", "es")):
            path = pair[lang_index]
            page = json.loads((ROOT / "src/pages" / (path + ".json")).read_text(encoding="utf-8"))
            spanish = lang == "es"
            contact = route_url(ROUTES[5][lang_index])
            privacy = route_url(ROUTES[6][lang_index])
            nav = "\n".join(
                f'<a href="{route_url(item[lang_index])}"' + (' aria-current="page"' if item == pair else '') + f'>{item[2 + lang_index]}</a>'
                for item in ROUTES[:6]
            )
            alternate = pair[1 - lang_index]
            nav += f'\n<a href="{route_url(alternate)}" lang="{"en" if spanish else "es"}" hreflang="{"en" if spanish else "es"}">{"EN" if spanish else "ES"}</a>'
            locations = location_values(config)
            topic = pair[2 + lang_index]
            if topic in ("Clusia", "Podocarpus", "Cocoplum"):
                message = (f"Hola, me interesa {topic}. Tamaño, cantidad y ciudad: " if spanish else
                           f"Hi, I'm interested in {topic}. Size, quantity and city: ")
            else:
                message = ("Hola, quisiera consultar sobre plantas. Mi ciudad: " if spanish else
                           "Hi, I have a plant inquiry. My city: ")
                if pair[0].startswith("wholesale"):
                    message = ("Hola, quisiera cotizar al por mayor. Lista y ciudad: " if spanish else
                               "Hi, I'd like a wholesale quote. Plant list and city: ")
                elif pair[0] == "services.html":
                    message = ("Hola, me interesa la entrega o instalación en " if spanish else
                               "Hi, I need delivery or installation in ")
            tracking = '<script>document.documentElement.classList.add("js")</script>'
            if config.get("google_verification"):
                tracking += f'<meta name="google-site-verification" content="{esc(config["google_verification"])}">'
            if config["analytics_id"]:
                analytics = json.dumps(config["analytics_id"])
                tracking += f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(config["analytics_id"])}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config",{analytics},{{page_location:location.origin+location.pathname,page_referrer:""}});</script>'
            if config["bing_verification"]:
                tracking += f'<meta name="msvalidate.01" content="{esc(config["bing_verification"])}">'
            tokens = {**locations, "EMAIL": config["email"], "WHATSAPP": locations["RETAIL"],
                      "WA_LINK": "https://wa.me/" + locations["RETAIL"] + "?text=" + quote(message),
                      "CALL": "Llamar" if spanish else "Call", "DIRECTIONS": "Cómo llegar" if spanish else "Directions",
                      "SHOP": "Venta al público" if spanish else "Retail", "TRADE": "Mayorista" if spanish else "Wholesale"}
            def expand(text):
                return re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: tokens[m[1]], text)
            schema_data = json.loads(expand(json.dumps(page["schema"])))
            schemas = "\n".join('<script type="application/ld+json">' + json.dumps(s, ensure_ascii=False).replace("<", "\\u003c") + '</script>' for s in schema_data)
            inline_scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", schemas + tracking, re.S)
            csp = policy(script_hash, inline_scripts, bool(config["analytics_id"]), extra_hashes=(assistant_hash,))
            document = (ROOT / "src/layout.html").read_text(encoding="utf-8")
            values = {
                **{k: esc(v) for k, v in tokens.items()},
                "ASSISTANT": (ROOT / f"src/assistant-{lang}.html").read_text(encoding="utf-8"),
                "ASSISTANT_HASH": assistant_hash, "ASSISTANT_VERSION": assistant_hash[7:19].replace("/", "_").replace("+", "-"),
                "LANG": lang, "TITLE": esc(page["title"]), "DESCRIPTION": esc(page["description"]),
                "CANONICAL": base + route_url(path), "EN_URL": base + route_url(pair[0]),
                "ES_URL": base + route_url(pair[1]), "BASE": base,
                "NAV": nav, "MAIN": re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: esc(tokens[m[1]]), page["main"]), "SCHEMA": schemas, "TRACKING": tracking,
                "HOME": "/es/" if spanish else "/", "MENU": "Menú" if spanish else "Menu",
                "SKIP": "Ir al contenido principal" if spanish else "Skip to main content",
                "CONTACT": contact, "PRIVACY": privacy,
                "CONTACT_LABEL": "Contacto" if spanish else "Contact",
                "PRIVACY_LABEL": "Privacidad" if spanish else "Privacy",
                "CTA": "Consultar por WhatsApp" if spanish else "Ask on WhatsApp",
                "EMAIL": esc(config["email"]), "WHATSAPP": config["retail"]["phone"],
                "YEAR": str(date.today().year),
                "CSP": esc(csp, quote=True), "SCRIPT_HASH": script_hash, "STYLE_HASH": style_hash,
                "OG_LOCALE": "es_US" if spanish else "en_US", "OG_ALTERNATE": "en_US" if spanish else "es_US",
                "SCRIPT_VERSION": script_version, "STYLE_VERSION": style_version,
                "RIGHTS": "Todos los derechos reservados." if spanish else "All rights reserved.",
            }
            document = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: values[m[1]], document)
            document = document.replace(f'href="tel:+{locations["WHOLESALE"]}"', f'data-trade="true" href="tel:+{locations["WHOLESALE"]}"')
            document = "\n".join(line.rstrip() for line in document.splitlines()) + "\n"
            target = output / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(document, encoding="utf-8", newline="\n")
            url = ET.SubElement(sitemap, "url")
            ET.SubElement(url, "loc").text = base + route_url(path)
    ET.indent(sitemap)
    (output / "sitemap.xml").write_bytes(ET.tostring(sitemap, encoding="utf-8", xml_declaration=True))
    not_found = (ROOT / "src/404.html").read_text(encoding="utf-8")
    replacements = {"CSP": esc(policy(script_hash), quote=True), "STYLE_HASH": style_hash, "STYLE_VERSION": style_version}
    not_found = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: replacements[m[1]], not_found)
    (output / "404.html").write_text(not_found, encoding="utf-8", newline="\n")
    print(f"Built {2 * len(ROUTES)} pages in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT)
    args = parser.parse_args()
    build(args.output.resolve())
