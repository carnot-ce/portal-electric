"""Vigilància setmanal de normativa del sistema elèctric.

Consulta el sumari diari del BOE (API de dades obertes) i els feeds RSS/Atom
configurats a scripts/config.json, filtra per paraules clau, descarta el que ja
s'havia vist i escriu:
  - data/normativa.json  (estat que llegeix el portal)
  - un informe Markdown   (cos de la issue d'alerta)
  - la sortida 'novetats' per a GitHub Actions
Només fa servir la biblioteca estàndard de Python.
"""
import argparse, datetime as dt, json, os, sys, unicodedata, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

ARREL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ARREL, "scripts", "config.json")
ESTAT = os.path.join(ARREL, "data", "normativa.json")
UA = {"User-Agent": "portal-electric/1.0 (+github actions)"}


def normalitza(t):
    t = unicodedata.normalize("NFD", t or "").encode("ascii", "ignore").decode()
    return t.lower()


LIMIT_ISSUE = 60000  # GitHub no accepta cossos d'issue de més de 65.536 caràcters


def retalla(text, limit=LIMIT_ISSUE):
    """Escurça l'informe perquè càpiga en una issue, tallant per línies."""
    if len(text) <= limit:
        return text
    nota = "\n\n> L'informe era massa llarg per a una issue i s'ha escurçat. La llista completa és a data/ del repositori.\n"
    tall = text[: limit - len(nota)].rsplit("\n", 1)[0]
    return tall + nota


def obte(url, accept="application/json"):
    req = urllib.request.Request(url, headers={**UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def coincideix(titol, claus):
    n = normalitza(titol)
    return [c for c in claus if c in n]


# ---------- BOE ----------
def recorre(node, ctx, sortida, clau=""):
    """Recorre el JSON del sumari sense dependre de l'estructura exacta.
    Desa el nom de la secció i del departament a mesura que hi entra."""
    if isinstance(node, list):
        for v in node:
            recorre(v, ctx, sortida, clau)
        return
    if not isinstance(node, dict):
        return
    if "identificador" in node and "titulo" in node:
        sortida.append((node, ctx))
        return
    if clau in ("seccion", "departamento") and node.get("nombre"):
        ctx = {**ctx, clau: node["nombre"]}
    for k, v in node.items():
        recorre(v, ctx, sortida, k)


def url_de(item):
    for k in ("url_html", "url_xml"):
        v = item.get(k)
        if isinstance(v, str) and v:
            return v
    pdf = item.get("url_pdf")
    if isinstance(pdf, dict) and pdf.get("texto"):
        return pdf["texto"]
    return f"https://www.boe.es/diario_boe/txt.php?id={item['identificador']}"


def boe(dia, claus, errors):
    url = f"https://www.boe.es/datosabiertos/api/boe/sumario/{dia:%Y%m%d}"
    try:
        dades = json.loads(obte(url))
    except urllib.error.HTTPError as e:
        if e.code == 404:  # dies sense BOE
            return []
        errors.append(f"BOE {dia:%d/%m/%Y}: HTTP {e.code}")
        return []
    except Exception as e:  # noqa: BLE001
        errors.append(f"BOE {dia:%d/%m/%Y}: {e}")
        return []
    trobats = []
    items = []
    recorre(dades.get("data", dades), {}, items)
    for item, ctx in items:
        claus_ok = coincideix(item.get("titulo", ""), claus)
        if not claus_ok:
            continue
        dep = ctx.get("departamento", "")
        ambit = "CAT" if "catalu" in normalitza(dep) else "ES"
        trobats.append({
            "id": item["identificador"],
            "data": dia.isoformat(),
            "ambit": ambit,
            "font": "BOE",
            "seccio": ctx.get("seccion", ""),
            "organisme": dep,
            "titol": item["titulo"].strip(),
            "url": url_de(item),
            "claus": claus_ok[:4],
        })
    return trobats


# ---------- RSS / Atom ----------
def text(el, *noms):
    for n in noms:
        f = el.find(n)
        if f is not None:
            if f.text and f.text.strip():
                return f.text.strip()
            if f.get("href"):
                return f.get("href")
    return ""


def data_feed(s):
    if not s:
        return None
    try:
        return parsedate_to_datetime(s).date()
    except Exception:  # noqa: BLE001
        try:
            return dt.date.fromisoformat(s[:10])
        except ValueError:
            return None


def feed(cfg, desde, claus, errors):
    if not cfg.get("url"):
        return []
    try:
        arrel = ET.fromstring(obte(cfg["url"], "application/rss+xml, application/atom+xml, */*"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"{cfg['nom']}: {e}")
        return []
    A = "{http://www.w3.org/2005/Atom}"
    entrades = arrel.findall(".//item") or arrel.findall(f".//{A}entry")
    trobats = []
    for e in entrades:
        titol = text(e, "title", f"{A}title")
        enllac = text(e, "link", f"{A}link")
        data = data_feed(text(e, "pubDate", f"{A}updated", f"{A}published", "{http://purl.org/dc/elements/1.1/}date"))
        if data and data < desde:
            continue
        claus_ok = coincideix(titol, claus) if cfg.get("filtrar", True) else ["feed"]
        if not claus_ok:
            continue
        trobats.append({
            "id": text(e, "guid", f"{A}id") or enllac,
            "data": (data or dt.date.today()).isoformat(),
            "ambit": cfg.get("ambit", ""),
            "font": cfg["nom"],
            "seccio": "",
            "organisme": "",
            "titol": titol,
            "url": enllac,
            "claus": claus_ok[:4],
        })
    return trobats


# ---------- principal ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dies", type=int, default=7)
    ap.add_argument("--informe", default="informe.md")
    a = ap.parse_args()

    cfg = json.load(open(CONFIG, encoding="utf-8"))
    claus = [normalitza(c) for c in cfg["paraules_clau"]]
    avui = dt.date.today()
    desde = avui - dt.timedelta(days=a.dies - 1)

    estat = {"vistos": [], "historic": []}
    if os.path.exists(ESTAT):
        estat = json.load(open(ESTAT, encoding="utf-8"))
    vistos = set(estat.get("vistos", []))

    errors, trobats = [], []
    for i in range(a.dies):
        trobats += boe(desde + dt.timedelta(days=i), claus, errors)
    for f in cfg.get("feeds", []):
        trobats += feed(f, desde, claus, errors)

    novetats, ids = [], set()
    for t in trobats:
        if t["id"] in vistos or t["id"] in ids:
            continue
        ids.add(t["id"])
        novetats.append(t)
    ordre = {"UE": 0, "ES": 1, "CAT": 2}
    novetats.sort(key=lambda t: (ordre.get(t["ambit"], 9), t["data"]), reverse=False)

    historic = (novetats + estat.get("historic", []))[:300]
    nou_estat = {
        "actualitzat": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "periode": [desde.isoformat(), avui.isoformat()],
        "novetats": len(novetats),
        "errors": errors,
        "historic": historic,
        "vistos": (list(ids) + estat.get("vistos", []))[:3000],
    }
    os.makedirs(os.path.dirname(ESTAT), exist_ok=True)
    json.dump(nou_estat, open(ESTAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # Informe Markdown per a la issue
    linies = [f"Període revisat: **{desde:%d/%m/%Y} – {avui:%d/%m/%Y}** · {len(novetats)} novetats\n"]
    noms = {"UE": "Unió Europea", "ES": "Estat", "CAT": "Catalunya"}
    for amb in ("UE", "ES", "CAT", ""):
        grup = [t for t in novetats if t["ambit"] == amb]
        if not grup:
            continue
        linies.append(f"\n### {noms.get(amb, 'Altres')}\n")
        for t in grup:
            org = f" — {t['organisme']}" if t["organisme"] else ""
            linies.append(f"- [ ] **{dt.date.fromisoformat(t['data']):%d/%m}** · [{t['titol']}]({t['url']}) _({t['font']}{org})_")
    if errors:
        linies.append("\n> Avisos de fonts: " + "; ".join(errors))
    open(a.informe, "w", encoding="utf-8").write(retalla("\n".join(linies) + "\n"))

    sortida = os.environ.get("GITHUB_OUTPUT")
    if sortida:
        with open(sortida, "a") as fh:
            fh.write(f"novetats={len(novetats)}\nerrors={len(errors)}\n")
    print(f"{len(novetats)} novetats, {len(errors)} avisos")
    # Si totes les consultes al BOE han fallat, és una alarma
    if errors and len([e for e in errors if e.startswith("BOE")]) >= a.dies - 2:
        sys.exit(2)


if __name__ == "__main__":
    main()
