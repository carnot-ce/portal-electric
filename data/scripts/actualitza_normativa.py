#!/usr/bin/env python3
"""Afegeix a normativa/data/normes.json les disposicions d'energia publicades al BOE.

Substitueix l'alarma setmanal que abans feia Claude. Revisa els sumaris del BOE dels darrers
N dies (per defecte 7) amb l'API de dades obertes, filtra les disposicions del sector energètic
i les afegeix com a fitxes noves marcades «Nova» (revisar: true), amb el títol oficial en castellà.
Les fitxes que afegeix aquest script deixen de sortir com a noves al cap de 28 dies.
També desa el balanç de la setmana a normativa/data/alarmes.json.

Ús: python scripts/actualitza_normativa.py [--dies 7]
"""
import json, os, re, sys, unicodedata, urllib.request, urllib.error
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ARREL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ARREL, "normativa", "data")
API = "https://www.boe.es/datosabiertos/api/boe/sumario/{}"
UA = {"User-Agent": "portal-electric/1.0 (+GitHub Actions)", "Accept": "application/json"}

# Departaments que sempre interessen (secció I i III)
DEP_CLAU = ("transicion ecologica", "comision nacional de los mercados", "consejo de seguridad nuclear")
# Paraules clau al títol
PARAULES = ["energia electrica", "sector electrico", "sistema electrico", "electricidad", "autoconsumo", "comunidades energeticas",
            "comunidades de energias renovables", "almacenamiento", "baterias", "bombeo", "hidrogeno", "renovables", "fotovoltaic",
            "eolic", "nuclear", "gas natural", "gases renovables", "biogas", "biometano", "hidrocarburos", "combustibles",
            "peajes", "cargos del sistema", "procedimientos de operacion", "operador del sistema", "red de transporte",
            "redes de distribucion", "acceso y conexion", "mercado de produccion", "capacidad de acceso", "cogeneracion",
            "eficiencia energetica", "certificados de ahorro energetico", "emisiones", "derechos de emision", "puntos de recarga"]
# Coses que el filtre de paraules agafa però no són normes del sector
EXCLOU = ["anuncio", "convocatoria de oposiciones", "nombramiento", "cese", "becas", "premio", "oferta de empleo", "personal",
          "concurso de traslados", "subvencion nominativa"]

RANGS = [("real decreto-ley", "Reial decret llei"), ("real decreto legislativo", "Reial decret legislatiu"), ("real decreto", "Reial decret"),
         ("decreto-ley", "Decret llei"), ("ley organica", "Llei"), ("ley", "Llei"), ("orden", "Ordre"), ("circular", "Circular CNMC"),
         ("resolucion", "Resolució"), ("acuerdo", "Resolució"), ("instruccion", "Resolució"), ("correccion de errores", "Resolució")]
SUBS = [("autoconsumo", "Autoconsum"), ("comunidad", "Comunitats energètiques"), ("almacenamiento", "Emmagatzematge"), ("bateria", "Emmagatzematge"),
        ("bombeo", "Emmagatzematge"), ("hidrogeno", "Emmagatzematge"), ("transporte", "Transport"), ("distribucion", "Distribució"),
        ("comercializ", "Comercialització"), ("consumidor", "Consumidors"), ("vulnerable", "Consumidors"), ("mercado", "Mercat"),
        ("procedimientos de operacion", "Operació del sistema"), ("operacion del sistema", "Operació del sistema"), ("planificacion", "Planificació"),
        ("peajes", "Regulador"), ("cargos", "Regulador"), ("retribucion", "Regulador"), ("produccion", "Generació"), ("generacion", "Generació"),
        ("renovable", "Generació"), ("nuclear", "Generació")]
FONTS = [("fotovoltaic", "Solar FV"), ("solar", "Solar FV"), ("eolica marina", "Eòlica marina"), ("eolic", "Eòlica"), ("hidraulic", "Hidràulica"),
         ("nuclear", "Nuclear"), ("gas natural", "Gas natural"), ("hidrocarburos", "Petroli"), ("petrol", "Petroli"), ("combustibles", "Petroli"),
         ("hidrogeno", "Hidrogen i gasos renovables"), ("gases renovables", "Hidrogen i gasos renovables"), ("biometano", "Hidrogen i gasos renovables"),
         ("biomasa", "Biomassa i biogàs"), ("biogas", "Biomassa i biogàs"), ("bateria", "Bateries"), ("cogeneracion", "Cogeneració"),
         ("emision", "CO₂ i emissions")]


def n(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def baixa(dia):
    req = urllib.request.Request(API.format(dia.strftime("%Y%m%d")), headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:  # diumenges i dies sense BOE
            return None
        raise


def items(js):
    """Recorre el sumari i retorna (secció, departament, item)."""
    out = []
    def llista(x):
        return x if isinstance(x, list) else ([x] if x else [])
    data = (js or {}).get("data", {}).get("sumario", {})
    for diari in llista(data.get("diario")):
        for sec in llista(diari.get("seccion")):
            for dep in llista(sec.get("departamento")):
                its = llista(dep.get("item"))
                for ep in llista(dep.get("epigrafe")):
                    its += llista(ep.get("item"))
                for it in its:
                    out.append((str(sec.get("codigo", "")), dep.get("nombre", ""), it))
    return out


def url_de(it):
    for k in ("url_html", "url_pdf"):
        v = it.get(k)
        if isinstance(v, dict):
            v = v.get("texto")
        if isinstance(v, str) and v.startswith("http"):
            return v
    ident = it.get("identificador", "")
    return f"https://www.boe.es/diario_boe/txt.php?id={ident}" if ident else ""


def interessa(sec, dep, titol):
    t, d = n(titol), n(dep)
    if any(x in t for x in EXCLOU):
        return False
    if sec == "1":
        return any(p in t for p in PARAULES) or any(k in d for k in DEP_CLAU) and "energ" in t
    if sec == "3":
        if "comision nacional de los mercados" in d:
            return any(p in t for p in ("circular", "procedimientos de operacion", "peajes", "metodologia", "energia", "electric", "gas"))
        if "transicion ecologica" in d:
            # Normes generals; no les autoritzacions administratives d'instal·lacions concretes
            if re.search(r"autoriza(cion)? administrativa|declara(cion)? de utilidad publica|evaluacion de impacto ambiental|se otorga", t):
                return False
            return any(p in t for p in PARAULES)
    return False


def fitxa(sec, dep, it, dia):
    titol = (it.get("titulo") or "").strip()
    t, d = n(titol), n(dep)
    rang = next((c for k, c in RANGS if t.startswith(k)), "Resolució")
    ambit = "Catalunya" if ("cataluna" in t or "catalunya" in t or "generalitat" in d) else "Estat"
    subs = sorted({c for k, c in SUBS if k in t}) or ["Regulador" if "mercados" in d else "Generació"]
    fonts = sorted({c for k, c in FONTS if k in t}) or ["Totes"]
    if "Bateries" in fonts or "Hidrogen i gasos renovables" in fonts:
        subs = sorted(set(subs) | {"Emmagatzematge"})
    m = re.search(r"de (\d{1,2}) de (\w+)(?: de (\d{4}))?", t)
    any_ = re.search(r"/(\d{4})", t)
    mesos = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    data_norma = dia.isoformat()
    if m and m.group(2) in mesos:
        try:
            a = int(m.group(3) or (any_.group(1) if any_ else dia.year))
            data_norma = date(a, mesos.index(m.group(2)) + 1, int(m.group(1))).isoformat()
        except ValueError:
            pass
    return {
        "id": n(it.get("identificador", "")).replace(" ", "") or f"boe-{dia:%Y%m%d}",
        "titol": titol,
        "ambit": ambit,
        "rang": rang,
        "data": data_norma,
        "estat": "Vigent",
        "subsectors": subs,
        "fonts": fonts,
        "resum": f"Publicada al BOE del {dia.day}/{dia.month}/{dia.year} ({dep.title()}). Fitxa afegida automàticament: pendent de revisar i resumir.",
        "relacions": "",
        "url": url_de(it),
        "origen": "github",
        "afegit": date.today().isoformat(),
        "revisar": True,
    }


def main():
    dies = 7
    if "--dies" in sys.argv:
        dies = int(sys.argv[sys.argv.index("--dies") + 1])
    avui = datetime.now(ZoneInfo("Europe/Madrid")).date()
    with open(os.path.join(DIR, "normes.json"), encoding="utf-8") as f:
        normes = json.load(f)
    ids = {x["id"] for x in normes}
    urls = " ".join(x.get("url", "") for x in normes)
    noves, errors, revisats = [], [], 0
    titols = {n(x.get("titol", "")) for x in normes}
    for i in range(dies, -1, -1):
        dia = avui - timedelta(days=i)
        try:
            js = baixa(dia)
        except Exception as e:
            errors.append(f"{dia}: {e}")
            continue
        for sec, dep, it in items(js):
            titol = it.get("titulo", "")
            ident = it.get("identificador", "")
            if not ident or not interessa(sec, dep, titol):
                continue
            fx = fitxa(sec, dep, it, dia)
            if fx["id"] in ids or ident in urls or n(fx["titol"]) in titols:
                continue
            titols.add(n(fx["titol"]))
            normes.append(fx)
            ids.add(fx["id"])
            noves.append(fx)
    # Les fitxes automàtiques deixen de ser «noves» al cap de 28 dies
    for x in normes:
        if x.get("origen") == "github" and x.get("revisar") and x.get("afegit", "9999") < (avui - timedelta(days=28)).isoformat():
            x["revisar"] = False
            revisats += 1
    if noves or revisats:
        normes.sort(key=lambda x: x.get("data", ""), reverse=True)
        with open(os.path.join(DIR, "normes.json"), "w", encoding="utf-8") as f:
            json.dump(normes, f, ensure_ascii=False, indent=1)
    # Balanç de la setmana
    with open(os.path.join(DIR, "alarmes.json"), encoding="utf-8") as f:
        alarmes = json.load(f)
    if noves:
        resum = f"El BOE dels darrers {dies} dies inclou {len(noves)} disposicions d'energia noves: " + \
                "; ".join(x["titol"].rstrip(".")[:110] + ("…" if len(x["titol"]) > 110 else "") for x in noves[:6]) + ("; entre d'altres." if len(noves) > 6 else ".")
    else:
        resum = f"Cap disposició d'energia nova al BOE dels darrers {dies} dies."
    if errors:
        resum += f" No s'han pogut llegir {len(errors)} sumaris."
    alarmes = [a for a in alarmes if a.get("id") != avui.isoformat()]
    alarmes.append({"id": avui.isoformat(), "data": avui.isoformat(), "fonts": "BOE (GitHub Actions)", "resum": resum, "noves": len(noves)})
    with open(os.path.join(DIR, "alarmes.json"), "w", encoding="utf-8") as f:
        json.dump(alarmes, f, ensure_ascii=False, indent=1)
    txt = resum + ("\n\n" + "\n".join(f"- [{x['titol']}]({x['url']})" for x in noves) if noves else "")
    if errors:
        txt += "\n\nErrors: " + "; ".join(errors)
    print(txt)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(txt + "\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"noves={len(noves)}\n")
    sys.exit(1 if errors and len(errors) > dies // 2 else 0)


if __name__ == "__main__":
    main()
