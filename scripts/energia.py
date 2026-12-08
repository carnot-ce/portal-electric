"""Actualització mensual de dades energètiques de Catalunya.

Descarrega el balanç elèctric mensual de Catalunya de l'API REData de Red
Eléctrica (apidatos.ree.es), inclòs l'emmagatzematge (bombeig i, quan n'hi hagi,
bateries), i escriu:
  - data/energia.json  (estat que llegeix el portal: data de les dades i propera actualització)
  - un informe Markdown (cos de la issue mensual)
Només fa servir la biblioteca estàndard de Python.
"""
import argparse, datetime as dt, json, os, sys, urllib.request

ARREL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ARREL, "scripts", "config.json")
ESTAT = os.path.join(ARREL, "data", "energia.json")
MESOS = ["gen", "febr", "març", "abr", "maig", "juny", "jul", "ag", "set", "oct", "nov", "des"]


def propera(avui, dia=5):
    any_, mes = (avui.year + (avui.month // 12), avui.month % 12 + 1)
    return dt.date(any_, mes, dia)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--informe", default="informe.md")
    a = ap.parse_args()
    cfg = json.load(open(CONFIG, encoding="utf-8"))["ree"]

    avui = dt.date.today()
    n = avui.year * 12 + avui.month - 1 - cfg["mesos"]
    inici = dt.date(n // 12, n % 12 + 1, 1)
    url = ("https://apidatos.ree.es/es/datos/balance/balance-electrico"
           f"?start_date={inici:%Y-%m-%d}T00:00&end_date={avui:%Y-%m-%d}T23:59&time_trunc=month"
           f"&geo_trunc=electric_system&geo_limit=ccaa&geo_ids={cfg['geo_id']}")
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "portal-electric/1.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        dades = json.load(r)

    series = {}  # tecnologia -> {mes: GWh}
    grups = {}
    for g in dades.get("included", []):
        grup = g.get("attributes", {}).get("title", g.get("type", ""))
        fills = g.get("attributes", {}).get("content") or [g]
        for c in fills:
            at = c.get("attributes", c)
            nom = at.get("title") or c.get("type")
            for v in at.get("values", []):
                mes = v["datetime"][:7]
                series.setdefault(nom, {})[mes] = round(v["value"] / 1000, 1)  # MWh -> GWh
                grups[nom] = grup
    if not series:
        print("L'API no ha retornat dades. Reviseu geo_id a scripts/config.json", file=sys.stderr)
        sys.exit(2)

    mesos = sorted({m for s in series.values() for m in s})
    darrer = mesos[-1]
    a_, m_ = map(int, darrer.split("-"))
    darrer_mes = {k: v[darrer] for k, v in series.items() if darrer in v}

    # Emmagatzematge: sèries del grup d'emmagatzematge (bombeig i, si n'hi ha, bateries)
    emm = {k: v for k, v in series.items()
           if "almacen" in (grups.get(k) or "").lower() or any(p in k.lower() for p in ("bombeo", "bater"))}
    emm_darrer = {k: v.get(darrer) for k, v in emm.items() if darrer in v}
    emm_any = {k: round(sum(v.get(m, 0) for m in mesos[-12:]), 1) for k, v in emm.items()}

    estat = {
        "emmagatzematge": {"darrer_mes": emm_darrer, "darrers_12_mesos": emm_any,
                           "bateries": any("bater" in k.lower() for k in emm)},
        "actualitzat": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "dades_fins": darrer,
        "dades_fins_text": f"{MESOS[m_-1]} {a_}",
        "propera_actualitzacio": propera(avui).isoformat(),
        "font": "Red Eléctrica (REData API) — balanç elèctric de Catalunya",
        "font_url": "https://www.ree.es/es/apidatos",
        "unitat": "GWh",
        "darrer_mes": darrer_mes,
        "grups": grups,
        "series": series,
    }
    os.makedirs(os.path.dirname(ESTAT), exist_ok=True)
    json.dump(estat, open(ESTAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    files = sorted(darrer_mes.items(), key=lambda kv: -abs(kv[1]))
    linies = [
        f"Dades disponibles fins a **{MESOS[m_-1]} {a_}** · Propera actualització: **{propera(avui):%d/%m/%Y}**\n",
        f"\n### Balanç elèctric de Catalunya, {MESOS[m_-1]} {a_} (GWh)\n",
        "| Concepte | Grup | GWh |", "|---|---|---:|",
    ] + [f"| {k} | {grups.get(k, '')} | {v:,.1f} |".replace(",", " ") for k, v in files]
    if emm:
        linies += [f"\n### Emmagatzematge a Catalunya (GWh)\n",
                   "| Sèrie | " + f"{MESOS[m_-1]} {a_}" + " | Darrers 12 mesos |", "|---|---:|---:|"]
        linies += [f"| {k} | {(emm_darrer.get(k) or 0):,.1f} | {emm_any[k]:,.1f} |".replace(",", " ") for k in emm]
        if not estat["emmagatzematge"]["bateries"]:
            linies.append("\nRed Eléctrica encara no hi separa les bateries: el bombeig és tot l'emmagatzematge que consta.")
        else:
            linies.append("\n**Novetat:** Red Eléctrica ja hi publica sèries de bateries. Cal afegir-les al panell.")
    linies += [
        f"\nFont: [Red Eléctrica — REData API]({estat['font_url']})",
    ]
    open(a.informe, "w", encoding="utf-8").write("\n".join(linies) + "\n")
    sortida = os.environ.get("GITHUB_OUTPUT")
    if sortida:
        with open(sortida, "a") as fh:
            fh.write(f"dades_fins={estat['dades_fins_text']}\n")
    print("Dades fins a", estat["dades_fins_text"])


if __name__ == "__main__":
    main()
