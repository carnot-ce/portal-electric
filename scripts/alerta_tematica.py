"""Alertes mensuals temàtiques (Catalunya i vall de l'Ebre): hidrogen i emmagatzematge.

Per a la secció triada amb --seccio (una clau de scripts/config.json), revisa:
  - el sumari del BOE dels darrers dies, amb les paraules clau de la secció;
  - cerques de Google News (RSS) sobre projectes, ajuts i xarxa.
Descarta el que ja s'havia vist i escriu data/<seccio>.json (estat que llegeix el
portal) i un informe Markdown per a la issue. Només biblioteca estàndard.
"""
import argparse, datetime as dt, json, os, sys, urllib.parse
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import normativa as N  # reutilitza la descàrrega i el filtre del BOE

ARREL = N.ARREL
MAX_PER_CERCA = 8      # notícies com a màxim per cerca de Google News
MAX_A_INFORME = 80     # elements com a màxim a l'informe de la issue


def noticies(consulta, desde, errors):
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(consulta + " when:31d")
           + "&hl=es&gl=ES&ceid=ES:es")
    try:
        arrel = ET.fromstring(N.obte(url, "application/rss+xml"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"Google News «{consulta}»: {e}")
        return []
    out = []
    for it in arrel.findall(".//item")[:MAX_PER_CERCA]:
        titol = (it.findtext("title") or "").strip()
        enllac = (it.findtext("link") or "").strip()
        try:
            data = parsedate_to_datetime(it.findtext("pubDate") or "").date()
        except Exception:  # noqa: BLE001
            data = None
        if data and data < desde:
            continue
        font = (it.findtext("source") or "").strip()
        out.append({"id": enllac, "data": (data or dt.date.today()).isoformat(), "tipus": "Notícia",
                    "font": font or "Google News", "titol": titol, "url": enllac, "cerca": consulta})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seccio", default="hidrogen", help="hidrogen o emmagatzematge")
    ap.add_argument("--dies", type=int, default=31)
    ap.add_argument("--informe", default="informe.md")
    a = ap.parse_args()
    cfg = json.load(open(N.CONFIG, encoding="utf-8"))[a.seccio]
    ESTAT = os.path.join(ARREL, "data", a.seccio + ".json")
    claus = [N.normalitza(c) for c in cfg["claus_boe"]]
    avui = dt.date.today()
    desde = avui - dt.timedelta(days=a.dies - 1)

    estat = {"vistos": [], "historic": []}
    if os.path.exists(ESTAT):
        estat = json.load(open(ESTAT, encoding="utf-8"))
    vistos = set(estat.get("vistos", []))
    titols_vistos = set(N.normalitza(t.get("titol", ""))[:90] for t in estat.get("historic", []))

    errors, trobats = [], []
    for i in range(a.dies):
        for t in N.boe(desde + dt.timedelta(days=i), claus, errors):
            t["tipus"] = "BOE"
            trobats.append(t)
    for q in cfg["noticies"]:
        trobats += noticies(q, desde, errors)

    novetats, ids, titols = [], set(), set(titols_vistos)
    for t in trobats:
        clau_t = N.normalitza(t["titol"])[:90]
        if t["id"] in vistos or t["id"] in ids or clau_t in titols:
            continue
        ids.add(t["id"]); titols.add(clau_t)
        novetats.append(t)
    novetats.sort(key=lambda t: t["data"], reverse=True)

    nou = {
        "actualitzat": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "periode": [desde.isoformat(), avui.isoformat()],
        "novetats": len(novetats),
        "errors": errors,
        "historic": (novetats + estat.get("historic", []))[:300],
        "vistos": (list(ids) + estat.get("vistos", []))[:5000],
    }
    os.makedirs(os.path.dirname(ESTAT), exist_ok=True)
    json.dump(nou, open(ESTAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = [f"Període revisat: **{desde:%d/%m/%Y} – {avui:%d/%m/%Y}** · {len(novetats)} novetats\n",
         f"Revisa si alguna canvia l'estat, la potència o l'ajut d'un projecte del panell «{cfg.get('panell', a.seccio)}».\n"]
    llista = [t for t in novetats if t["tipus"] == "BOE"] + [t for t in novetats if t["tipus"] != "BOE"]
    if len(llista) > MAX_A_INFORME:
        L.append(f"_Se'n mostren les {MAX_A_INFORME} primeres (primer el BOE i després les notícies més recents); la resta queden marcades com a vistes._\n")
        llista = llista[:MAX_A_INFORME]
    for tipus, nom in (("BOE", "Disposicions al BOE"), ("Notícia", "Notícies")):
        grup = [t for t in llista if t["tipus"] == tipus]
        if not grup:
            continue
        L.append(f"\n### {nom}\n")
        for t in grup:
            L.append(f"- [ ] **{dt.date.fromisoformat(t['data']):%d/%m}** · [{t['titol']}]({t['url']}) _({t['font']})_")
    if errors:
        L.append("\n> Avisos de fonts: " + "; ".join(errors[:10]))
    open(a.informe, "w", encoding="utf-8").write(N.retalla("\n".join(L) + "\n"))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"novetats={len(novetats)}\n")
    print(f"{len(novetats)} novetats, {len(errors)} avisos")
    if len(errors) >= len(cfg["noticies"]) + a.dies - 2:
        sys.exit(2)  # totes les fonts han fallat: alarma


if __name__ == "__main__":
    main()
