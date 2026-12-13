#!/usr/bin/env python3
"""Actualitza les dades dels panells «Energia a Catalunya» i «Mapa energètic» (carpeta dades/).

Substitueix les tasques programades que abans feia Claude. Només fa servir la biblioteca estàndard.

Ordres:
  temps-real   Demanda peninsular de les darreres 24 hores (REE). Cada hora.
               A les 00, 06, 12 i 18 h (hora de Madrid) també fa «generacio».
  generacio    Estructura diària de la generació i bombeig dels darrers 40 dies (REE).
  mensual      Sèrie «Catalunya mes a mes» de l'ICAEN (dades obertes de la Generalitat).
  renovables   Projectes eòlics i fotovoltaics de la Generalitat.
  tot          mensual + renovables + generacio + temps-real.

Les sèries anuals (Idescat/ICAEN, informe anual de REE i xarxa) no tenen API estable:
`revisio-anual` només comprova si cal revisar-les i ho escriu al resum.
"""
import csv, io, json, os, sys, unicodedata, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Madrid")
ARREL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADES = os.path.join(ARREL, "dades")
UA = {"User-Agent": "portal-electric/1.0 (+GitHub Actions)", "Accept": "application/json, text/csv, */*"}
RESUM = []


def avis(txt):
    print(txt)
    RESUM.append(txt)


def baixa(url, intents=3):
    err = None
    for i in range(intents):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            err = e
    raise RuntimeError(f"No s'ha pogut baixar {url}: {err}")


def llegeix(nom):
    with open(os.path.join(DADES, nom + ".json"), encoding="utf-8") as f:
        return json.load(f)


def desa(nom, rows, extra=None):
    obj = {"rows": rows}
    if extra:
        obj.update(extra)
    camí = os.path.join(DADES, nom + ".json")
    nou = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    try:
        with open(camí, encoding="utf-8") as f:
            if f.read() == nou:
                return False
    except FileNotFoundError:
        pass
    with open(camí, "w", encoding="utf-8") as f:
        f.write(nou)
    return True


def ara():
    return datetime.now(TZ).replace(microsecond=0)


def iso(dt):
    return dt.isoformat()


def estat(font, **camps):
    """Actualitza la fila d'una font a dades/actualitzacio.json."""
    d = llegeix("actualitzacio")
    for r in d["rows"]:
        if r.get("font") == font:
            r.update({k: v for k, v in camps.items() if v is not None})
            break
    desa("actualitzacio", d["rows"])


def num(x):
    if x is None:
        return None
    s = str(x).strip()
    if s == "":
        return None
    s = s.replace(",", "")  # separador de milers
    try:
        return float(s)
    except ValueError:
        return None


def num_coma(x):
    """Nombres de les dades obertes de la Generalitat amb coma decimal: «21,71» o «1.234,5»."""
    if x is None:
        return None
    s = str(x).strip().replace(" ", "")
    if s == "":
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def r2(x):
    return None if x is None else round(x, 2)


def dmy(d):
    return f"{d.day}/{d.month}/{d.year}"


# ---------------------------------------------------------------- REE
REE = "https://apidatos.ree.es/es/datos/"


def ree(ruta, inici, fi, trunc):
    url = f"{REE}{ruta}?start_date={inici}&end_date={fi}&time_trunc={trunc}"
    return json.loads(baixa(url))


def series(js):
    """Retorna {títol: [(datetime, valor), ...]} de qualsevol resposta de REData (amb o sense grups)."""
    out = {}
    for it in js.get("included", []):
        a = it.get("attributes", {})
        if "content" in a:
            for s in a["content"]:
                sa = s.get("attributes", {})
                out[sa.get("title") or s.get("type")] = [(v["datetime"], v.get("value")) for v in sa.get("values", [])]
        else:
            out[a.get("title") or it.get("type")] = [(v["datetime"], v.get("value")) for v in a.get("values", [])]
    return out


def temps_real():
    t = ara()
    inici = (t - timedelta(hours=24)).replace(minute=0, second=0)
    fi = t.strftime("%Y-%m-%dT23:59")
    try:
        js = ree("demanda/demanda-tiempo-real", inici.strftime("%Y-%m-%dT%H:%M"), fi, "hour")
    except Exception:
        js = ree("demanda/demanda-tiempo-real", inici.strftime("%Y-%m-%dT%H:%M"), t.strftime("%Y-%m-%dT23:58"), "hour")
    ss = series(js)
    taula = {}
    darrer_real = None
    for nom, clau in (("Real", "real"), ("Prevista", "prevista"), ("Programada", "programada")):
        for dt, v in ss.get(nom, []):
            d = datetime.fromisoformat(dt).astimezone(TZ)
            if d < inici:
                continue
            if clau == "real" and v is not None and (darrer_real is None or d > darrer_real[0]):
                darrer_real = (d, v)
            if d.minute != 0:
                continue
            taula.setdefault(d.strftime("%Y-%m-%dT%H:%M"), {})[clau] = v
    if darrer_real and darrer_real[0].minute != 0:
        taula.setdefault(darrer_real[0].strftime("%Y-%m-%dT%H:%M"), {})["real"] = darrer_real[1]
    rows = [{"hora": h, "real": v.get("real"), "prevista": v.get("prevista"), "programada": v.get("programada")} for h, v in sorted(taula.items())]
    if not any(r["real"] is not None for r in rows):
        raise RuntimeError("REE no ha retornat cap valor real de demanda")
    vell = {r["hora"]: r.get("real") for r in llegeix("temps_real")["rows"]}
    nou_real = any(r["real"] is not None and vell.get(r["hora"]) != r["real"] for r in rows)
    canviat = nou_real and desa("temps_real", rows)
    seg = (t + timedelta(hours=1)).replace(minute=0, second=0)
    estat("temps_real", comprovat=iso(t), propera=iso(seg),
          actualitzat=iso(t) if canviat else None, periode="Darreres 24 hores" if canviat else None)
    if darrer_real:
        avis(f"Demanda real fins a les {darrer_real[0]:%H:%M}: {darrer_real[1]:,.0f} MW".replace(",", "."))


MAP_GEN = {"Nuclear": ["Nuclear"], "Eòlica": ["Eólica"], "Fotovoltaica": ["Solar fotovoltaica"], "Hidràulica": ["Hidráulica"],
           "Cicle combinat": ["Ciclo combinado"], "Cogeneració": ["Cogeneración"], "Solar tèrmica": ["Solar térmica"], "Carbó": ["Carbón"],
           "Altres": ["Motores diésel", "Motor combustión interna", "Turbina de gas", "Turbina de vapor", "Residuos no renovables",
                      "Residuos renovables", "Biocombustibles", "Otras renovables", "Fuel + Gas", "Hidroeólica"],
           "Total": ["Generación total"]}


def propera_6h(t):
    for h in (0, 6, 12, 18, 24):
        c = t.replace(hour=0, minute=0, second=0) + timedelta(hours=h)
        if c > t:
            return c


def generacio():
    t = ara()
    a = (t - timedelta(days=40)).strftime("%Y-%m-%dT00:00")
    b = t.strftime("%Y-%m-%dT23:59")
    # Estructura de la generació
    ss = series(ree("generacion/estructura-generacion", a, b, "day"))
    dies = {}
    for nom, vals in ss.items():
        for dt, v in vals:
            dies.setdefault(dt[:10], {})[nom] = v
    rows = []
    for dia in sorted(dies):
        f = dies[dia]
        r = {"dia": dia}
        for clau, noms in MAP_GEN.items():
            vs = [f[n] for n in noms if f.get(n) is not None]
            r[clau] = r2(sum(vs)) if vs else None
        if r["Total"] is None:
            continue
        rows.append(r)
    vell = {r["dia"] for r in llegeix("gen_diaria")["rows"]}
    if rows and any(r["dia"] not in vell for r in rows):
        desa("gen_diaria", rows)
        estat("gen_diaria", actualitzat=iso(t), periode=f"{dmy(datetime.fromisoformat(rows[0]['dia']))} – {dmy(datetime.fromisoformat(rows[-1]['dia']))}")
    estat("gen_diaria", comprovat=iso(t), propera=iso(propera_6h(t)))
    # Bombeig
    ss = series(ree("balance/balance-electrico", a, b, "day"))
    tb, cb, sb = ss.get("Turbinación bombeo", []), ss.get("Consumo bombeo", []), ss.get("Saldo almacenamiento", [])
    bat = [k for k in ss if "bater" in k.lower()]
    dd = {}
    for dt, v in tb:
        dd.setdefault(dt[:10], {})["turbinacio"] = v
    for dt, v in cb:
        dd.setdefault(dt[:10], {})["bombeig"] = abs(v) if v is not None else None
    for dt, v in sb:
        dd.setdefault(dt[:10], {})["saldo"] = v
    erows = [{"dia": k, "turbinacio": r2(v.get("turbinacio")), "bombeig": r2(v.get("bombeig")), "saldo": r2(v.get("saldo"))} for k, v in sorted(dd.items())]
    vell = {r["dia"] for r in llegeix("emm_diari")["rows"]}
    if erows and any(r["dia"] not in vell for r in erows):
        desa("emm_diari", erows)
        estat("emm_diari", actualitzat=iso(t), periode=f"{dmy(datetime.fromisoformat(erows[0]['dia']))} – {dmy(datetime.fromisoformat(erows[-1]['dia']))}")
    estat("emm_diari", comprovat=iso(t), propera=iso(propera_6h(t)))
    msg = f"Generació fins al {rows[-1]['dia'] if rows else '—'}; bombeig fins al {erows[-1]['dia'] if erows else '—'}."
    if bat:
        msg += " REE ja publica sèries de bateries: " + ", ".join(bat) + " (no s'han afegit al panell)."
    avis(msg)


# ---------------------------------------------------------------- Generalitat (dades obertes)
SOCRATA = "https://analisi.transparenciacatalunya.cat/api/v3/views/{}/export.csv?accessType=DOWNLOAD"
MESOS = ["gen.", "febr.", "març", "abr.", "maig", "juny", "jul.", "ag.", "set.", "oct.", "nov.", "des."]
MAP_MENS = [("Hidràulica", "PBEE_Hidroelectr"), ("Carbó", "PBEE_Carbo"), ("Gas natural (tèrmica)", "PBEE_GasNat"), ("Fuel", "PBEE_Fuel-Oil"),
            ("Cicle combinat", "PBEE_CiclComb"), ("Nuclear", "PBEE_Nuclear"), ("Producció règim ordinari", "CDEEBC_ProdBruta"),
            ("Renovables i cogeneració (règim especial)", "CDEEBC_TotVendesXarxaCentral"), ("Saldo d'intercanvis", "CDEEBC_SaldoIntercanviElectr"),
            ("Demanda elèctrica", "CDEEBC_DemandaElectr"), ("Indústria", "FEE_Industria"), ("Terciari", "FEE_Terciari"), ("Domèstic", "FEE_Domestic"),
            ("Primari", "FEE_Primari"), ("Sector energètic", "FEE_Energetic"), ("Demanda de gas natural", "DGGN_PuntFrontEnagas"),
            ("Gasolina", "CCAC_GasolinaAuto"), ("Gasoil A", "CCAC_GasoilA")]


def csv_files(dataset):
    txt = baixa(SOCRATA.format(dataset)).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(txt)))


def mensual():
    t = ara()
    files = csv_files("j7xc-3kfh")
    exist = {r["mes"]: r for r in llegeix("mensual")["rows"]}
    afegits, corregits, rebutjats = [], [], []
    for f in files:
        m, a = f["Data"].strip().split("/")
        mes = f"{a}-{int(m):02d}"
        r = {"mes": mes}
        for clau, col in MAP_MENS:
            v = num(f.get(col))
            r[clau] = None if v is None else round(v, 1)
        tec = [r[k] for k in ("Hidràulica", "Carbó", "Gas natural (tèrmica)", "Fuel", "Cicle combinat", "Nuclear")]
        if r["Producció règim ordinari"] is not None and all(v is not None for v in tec) and abs(sum(tec) - r["Producció règim ordinari"]) > 1.5:
            rebutjats.append(mes)
            continue
        if mes not in exist:
            exist[mes] = r
            afegits.append(mes)
        elif exist[mes] != r:
            exist[mes] = r
            corregits.append(mes)
    rows = [exist[k] for k in sorted(exist)]
    darrer = rows[-1]["mes"]
    y, m = map(int, darrer.split("-"))
    seg = (t.replace(day=1) + timedelta(days=32)).replace(day=3).date().isoformat()
    if afegits or corregits:
        desa("mensual", rows)
        estat("mensual", actualitzat=t.date().isoformat(), periode=f"Gen. 2005 – {MESOS[m - 1]} {y}")
    estat("mensual", comprovat=t.date().isoformat(), propera=seg)
    msg = f"Mes a mes: darrer mes {darrer}; afegits {len(afegits)}, corregits {len(corregits)}."
    dem = {r["mes"]: r["Demanda elèctrica"] for r in rows}
    ant = f"{y - 1}-{m:02d}"
    if dem.get(darrer) and dem.get(ant):
        msg += f" Demanda elèctrica {dem[darrer]:.1f} GWh ({(dem[darrer] / dem[ant] - 1) * 100:+.1f} % respecte de {ant})."
    if rebutjats:
        msg += f" No s'han afegit {', '.join(rebutjats)}: la suma de tecnologies no quadra."
    avis(msg)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("'", " ").split())


def col(cap, *paraules, excepte=()):
    for c in cap:
        n = norm(c)
        if all(p in n for p in paraules) and not any(e in n for e in excepte):
            return c
    return None


def municipi_net(m):
    m = (m or "").strip()
    for art in ("el", "la", "els", "les", "l'"):
        suf = ", " + art
        if m.lower().endswith(suf):
            base = m[: -len(suf)].strip()
            return (art + base) if art == "l'" else (art.capitalize() + " " + base)
    return m


ESTATS = {"en servei": "En servei", "autoritzat": "Autoritzat", "aprovat": "Autoritzat", "en tramitacio": "En tràmit",
          "no autoritzat": "Descartat", "desistit": "Descartat"}


def renovables():
    t = ara()
    munis = {norm(r["municipi"]): r for r in llegeix("municipis")["rows"]}
    rows, avisos, estranys = [], [], set()
    for tec, ds in (("Eòlica", "dh5g-4nit"), ("Fotovoltaica", "ggx8-jkp4")):
        files = csv_files(ds)
        if not files:
            raise RuntimeError(f"El conjunt {tec} ha arribat buit")
        cap = list(files[0].keys())
        cNom = col(cap, "nom") or col(cap, "parc")
        cMw = col(cap, "potencia")
        cMun = col(cap, "municipi", excepte=("codi", "superficie", "aerogeneradors"))
        cCom = col(cap, "comarca", excepte=("codi",))
        cEst = col(cap, "estat", excepte=("ambiental",))
        cAer = col(cap, "aerogeneradors", excepte=("municipi",)) if tec == "Eòlica" else None
        if not all([cNom, cMw, cMun, cCom, cEst]):
            raise RuntimeError(f"Han canviat les columnes del conjunt {tec}: {cap}")
        for f in files:
            orig = (f[cEst] or "").strip()
            e = ESTATS.get(norm(orig))
            if not e:
                e = "En tràmit"
                estranys.add(orig)
            mun = municipi_net(f[cMun])
            g = munis.get(norm(mun))
            if not g:
                avisos.append(mun)
            aer = None
            if cAer:
                try:
                    aer = int(num_coma(f[cAer]))
                except (TypeError, ValueError):
                    aer = None
            rows.append({"id": len(rows) + 1, "tecnologia": tec, "projecte": (f[cNom] or "").strip(), "mw": num_coma(f[cMw]),
                         "municipi": g["municipi"] if g else mun, "comarca": (f[cCom] or "").strip(), "estat": e, "estat_original": orig,
                         "aerogeneradors": aer, "ine": g["ine"] if g else None, "lat": g["lat"] if g else None, "lon": g["lon"] if g else None})
    massa = [r for r in rows if (r["mw"] or 0) > 1000]
    if massa:
        raise RuntimeError(f"Potències impossibles ({massa[0]['projecte']}: {massa[0]['mw']} MW): no se substitueix el fitxer")
    anterior = llegeix("renovables")["rows"]
    if len(rows) < 0.8 * len(anterior):
        raise RuntimeError(f"Només s'han rebut {len(rows)} projectes (abans {len(anterior)}): no se substitueix el fitxer")
    vell = {(r["tecnologia"], r["projecte"], r["municipi"]): r for r in anterior}
    nous = [r for r in rows if (r["tecnologia"], r["projecte"], r["municipi"]) not in vell]
    canvis = [r for r in rows if (k := (r["tecnologia"], r["projecte"], r["municipi"])) in vell and vell[k]["estat"] != r["estat"]]
    canviat = desa("renovables", rows)
    estat("renovables", comprovat=t.date().isoformat(), actualitzat=t.date().isoformat() if canviat else None,
          periode=f"Estat a {dmy(t)}", propera=(t.replace(day=1) + timedelta(days=32)).replace(day=2).date().isoformat())
    mw = {}
    for r in rows:
        mw[r["estat"]] = mw.get(r["estat"], 0) + (r["mw"] or 0)
    msg = f"Renovables: {len(rows)} projectes, {len(nous)} nous, {len(canvis)} canvis d'estat. MW per estat: " + \
          ", ".join(f"{k} {v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") for k, v in sorted(mw.items())) + "."
    for r in canvis[:20]:
        msg += f"\n- {r['projecte']}: {vell[(r['tecnologia'], r['projecte'], r['municipi'])]['estat']} → {r['estat']}"
    if estranys:
        msg += f"\nEstats nous tractats com a «En tràmit»: {', '.join(sorted(estranys))}."
    if avisos:
        msg += f"\nMunicipis sense coordenades: {', '.join(sorted(set(avisos))[:15])}."
    avis(msg)


def revisio_anual():
    t = ara()
    files = {r["font"]: r for r in llegeix("actualitzacio")["rows"]}
    pend = []
    for f in ("final_sector", "primaria", "electricitat"):
        p = files.get(f, {}).get("periode", "")
        if p[-4:].isdigit() and int(p[-4:]) < t.year - 2:
            pend.append(f"{files[f]['titol']} ({p})")
    if t.month in (3, 4) and "mix2025" in files and files["mix2025"].get("periode", "") < str(t.year - 1):
        pend.append("Mix anual de Red Eléctrica (l'informe del sistema elèctric surt al març)")
    if t.month in (7, 8):
        pend.append("Fullet «El sistema eléctrico en Cataluña» de REE (xarxa de transport)")
    for f in ("final_sector", "final_font", "final_matrix", "primaria", "electricitat", "mix2025", "xarxa"):
        estat(f, comprovat=t.date().isoformat(), propera=(t.replace(day=1) + timedelta(days=32)).replace(day=2).date().isoformat())
    if pend:
        avis("Revisió anual pendent (cal fer-la a mà o amb Claude):\n" + "\n".join("- " + p for p in pend))


def main():
    ordre = sys.argv[1] if len(sys.argv) > 1 else "tot"
    feina = {"temps-real": [temps_real], "generacio": [generacio], "mensual": [mensual], "renovables": [renovables],
             "revisio-anual": [revisio_anual], "tot": [mensual, renovables, generacio, temps_real]}[ordre]
    if ordre == "temps-real" and ara().hour in (0, 6, 12, 18):
        feina = [temps_real, generacio]
    errors = 0
    for f in feina:
        try:
            f()
        except Exception as e:
            errors += 1
            avis(f"⚠️ {f.__name__}: {e}")
    resum = os.environ.get("GITHUB_STEP_SUMMARY")
    if resum:
        with open(resum, "a", encoding="utf-8") as fh:
            fh.write("\n\n".join(RESUM) + "\n")
    sys.exit(1 if errors == len(feina) else 0)


if __name__ == "__main__":
    main()
