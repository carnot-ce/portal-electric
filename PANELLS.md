# Panells del Portal energètic a GitHub Pages

Els quatre panells que abans vivien a claude.ai ara són pàgines del repositori i llegeixen les dades de fitxers JSON. GitHub Actions els manté al dia, sense dependre de Claude.

| Panell | Pàgina | Dades |
|---|---|---|
| Observatori normatiu elèctric | `normativa/` | `normativa/data/normes.json`, `alarmes.json` |
| Energia a Catalunya | `energia/` | `dades/` (compartida amb el mapa) |
| Mapa energètic de Catalunya | `mapa/` | `dades/` |
| Hidrogen a Catalunya i l'Ebre | `hidrogen/` | `hidrogen/dades/` |

El portal (`index.html`) enllaça cada botó amb la pàgina corresponent.

## Com s'actualitzen

| Workflow | Quan | Què fa |
|---|---|---|
| `dades-temps-real.yml` | Cada hora, al minut 7 | Demanda de les darreres 24 h (REE). A les 00, 06, 12 i 18 h, també la generació diària i el bombeig dels darrers 40 dies. |
| `dades-mensuals.yml` | Dies 2 i 16 | Sèrie «Catalunya mes a mes» de l'ICAEN i projectes eòlics i fotovoltaics de la Generalitat. Si falla, obre una issue amb l'etiqueta `alarma`. |
| `normativa-fitxes.yml` | Dilluns, 07:35 UTC | Afegeix a l'Observatori les disposicions d'energia del BOE de la setmana. |

Cada execució només fa un commit si les dades han canviat. El resum de cada execució surt a la pestanya **Actions**.

Els workflows d'avisos que ja hi havia (`normativa-setmanal`, `energia-mensual`, `hidrogen-mensual` i el d'emmagatzematge) continuen igual.

## Què no és automàtic

- **Fitxes de normativa.** L'script afegeix cada disposició amb el títol oficial en castellà, el rang, l'àmbit i una classificació per paraules clau, i la marca com a «Nova». No escriu el resum en català ni les relacions amb altres normes: això cal fer-ho a mà a `normativa/data/normes.json`, o demanar-ho a Claude. Les fitxes automàtiques deixen de sortir com a noves al cap de 28 dies.
- **DOGC, DOUE i CNMC fora del BOE.** Només es revisa el BOE, que ja inclou les lleis i decrets llei catalans, les circulars de la CNMC i els procediments d'operació.
- **Sèries anuals** (balanç energètic de l'ICAEN a Idescat, informe anual de REE, xarxa de transport) i **panell d'hidrogen**. No tenen una font automatitzable. El workflow mensual avisa al resum quan toca revisar-les.

## Fitxers

- `assets/dash.js` fa que les pàgines, escrites per a claude.ai, funcionin aquí: implementa les funcions de dibuix i de càrrega de dades llegint els JSON.
- `assets/dash.css` conté els colors i les mides dels panells, amb mode clar i fosc.
- `assets/d3.min.js` és la biblioteca de gràfics, inclosa al repositori.
- `scripts/actualitza_energia.py` i `scripts/actualitza_normativa.py` són els scripts d'actualització. Només fan servir la biblioteca estàndard de Python.

Per provar-ho a l'ordinador:

```bash
python scripts/actualitza_energia.py temps-real
python scripts/actualitza_normativa.py --dies 7
python -m http.server 8000   # i obre http://localhost:8000
```
