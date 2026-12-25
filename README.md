# ⚡ Portal energètic

Portal web sobre la transició energètica. Reuneix sis apartats, un agent que respon preguntes amb la clau d'OpenAI de cada visitant, i té alertes automàtiques amb GitHub Actions.

| # | Panell | Què hi trobareu |
|---|---|---|
| 1 | **Observatori normatiu elèctric** | Normativa de la UE, l'Estat, Catalunya i Redeia, amb el recull de novetats. |
| 2 | **Energia a Catalunya: consum i generació** | La cadena de l'energia, dels recursos al consum final, filtrable per font: energia primària, generació elèctrica, consum final per fonts i sectors, dades en temps real i el bombeig hidràulic dels darrers dies. Explica també l'emmagatzematge i l'aerotèrmia. |
| 3 | **Mapa energètic** | Xarxa de transport, centrals, projectes renovables i emmagatzematge (bombeig hidràulic i bateries). |
| 4 | **Hidrogen a Catalunya i l'Ebre** | La tecnologia de l'hidrogen, els projectes, els electrolitzadors, la xarxa, les cavitats, la comparació amb bateries i bombeig, els vectors, el CO₂ i l'acer. |
| 5 | **Geopolítica** | El poder energètic de cada país i la cadena de valor (`economia/geopolitica.html`). |
| 6 | **Terres rares** | Què són, d'on surten, on s'usen i qui les controla (`economia/terres-rares.html`). |

---

## 📁 Contingut del repositori

```
portal-electric/
├── index.html                      ← pàgina del portal (GitHub Pages)
├── README.md
├── LICENSE.md                      ← llicència CC BY-ND 4.0
├── .gitignore
├── .github/
│   └── workflows/
│       ├── normativa-setmanal.yml  ← alertes de normativa (cada dilluns)
│       ├── energia-mensual.yml     ← alertes de dades d'energia (dia 5)
│       ├── hidrogen-mensual.yml    ← alertes d'hidrogen (dia 10)
│       └── emmagatzematge-mensual.yml ← alertes de bateries i bombeig (dia 15)
├── scripts/
│   ├── config.json                 ← paraules clau, feeds i cerques
│   ├── normativa.py
│   ├── energia.py
│   └── alerta_tematica.py          ← hidrogen i emmagatzematge (--seccio)
└── data/
    ├── normativa.json              ← estat que llegeix el portal
    ├── energia.json
    ├── hidrogen.json
    └── emmagatzematge.json
```

Els scripts només fan servir la biblioteca estàndard de Python, així que no cal instal·lar cap dependència.

---

## 🚀 Posada en marxa

### 1. Crear el repositori i pujar-hi els fitxers

**Opció A: des del web de GitHub**

1. A GitHub, premeu **New repository**, poseu-li de nom `portal-electric` i marqueu-lo com a **Public**. GitHub Pages és gratuït en repositoris públics.
2. Descomprimiu el zip a l'ordinador.
3. Al repositori, aneu a **Add file → Upload files** i arrossegueu-hi **el contingut** de la carpeta `portal-electric`, no la carpeta mateixa.
4. ⚠️ La carpeta `.github` és oculta. Comproveu que s'ha pujat:
   - **macOS:** al Finder, premeu `Cmd + Maj + .` per veure les carpetes ocultes.
   - **Windows:** a l'Explorador, aneu a *Visualitza → Mostra → Elements ocults*.

   Si no s'hi pugen, creeu cada workflow a mà: **Add file → Create new file**, escriviu el nom `.github/workflows/normativa-setmanal.yml` i enganxeu-hi el contingut. Repetiu-ho per als altres tres workflows.

**Opció B: amb git**

```bash
cd portal-electric
git init -b main
git add .
git commit -m "Portal energètic"
git remote add origin https://github.com/<usuari>/portal-electric.git
git push -u origin main
```

### 2. Activar GitHub Pages

A **Settings → Pages**:

- *Source*: **Deploy from a branch**
- *Branch*: `main` i la carpeta `/ (root)`

Al cap d'un minut o dos, el portal es pot consultar a `https://<usuari>.github.io/portal-electric/`.

### 3. Donar permisos a les Actions

A **Settings → Actions → General → Workflow permissions**, marqueu **Read and write permissions** i deseu. Aquest permís cal perquè les tasques puguin obrir issues i actualitzar els fitxers de `data/`.

### 4. Primera execució

A la pestanya **Actions**:

1. Si GitHub ho demana, activeu els workflows.
2. Obriu cadascun dels quatre workflows i premeu **Run workflow**.

Si tot funciona, apareixeran issues noves i el portal mostrarà la data de l'última revisió.

### 5. Rebre els avisos

- **Mòbil:** instal·leu l'app de GitHub i activeu-hi les notificacions push.
- **Correu:** aneu a **Settings → Notifications** del vostre compte i activeu *Issues* a l'apartat *Watching*. Comproveu també que seguiu el repositori: botó **Watch → All activity**.

---

## 🔔 Alertes i alarmes

| Workflow | Quan s'executa | Què fa | Etiqueta |
|---|---|---|---|
| `normativa-setmanal.yml` | Dilluns, 06:00 UTC | Revisa el BOE amb la seva API de dades obertes i els feeds de `config.json`. Si troba novetats, obre una issue. | `normativa` |
| `energia-mensual.yml` | Dia 5, 06:00 UTC | Descarrega el balanç elèctric de Catalunya de l'API REData de REE i avisa que hi ha dades noves. L'informe inclou una taula d'emmagatzematge (bombeig) i avisa si REE comença a publicar les bateries. | `energia` |
| `hidrogen-mensual.yml` | Dia 10, 06:00 UTC | Revisa el BOE i Google News: projectes de Catalunya, l'Aragó, Navarra i La Rioja, la xarxa troncal, el BarMar i les subhastes. | `hidrogen` |
| `emmagatzematge-mensual.yml` | Dia 15, 06:00 UTC | Revisa el BOE i Google News: projectes de bateries a Catalunya i l'Aragó, centrals reversibles (la Baells, l'Ebre, Moralets), mercat de capacitat i ajuts. | `emmagatzematge` |

Si alguna execució falla, s'obre una issue amb l'etiqueta **`alarma`** 🚨 i l'enllaç al registre de l'error.

Les hores són UTC: a Catalunya és una hora més a l'hivern i dues a l'estiu. Per canviar-les, editeu la línia `cron:` de cada fitxer `.yml`.

> GitHub desactiva les tasques programades d'un repositori públic si passa 60 dies sense cap activitat. Si passa, entreu a **Actions** i torneu-les a activar.

---

## ⚙️ Configuració

Tota la configuració és a `scripts/config.json`:

- **Paraules clau** del filtre de normativa.
- **Feeds opcionals** per ampliar les fonts:
  - **EUR-Lex (DOUE):** feu una cerca a eur-lex.europa.eu (per exemple, al domini «Energia»), deseu-la a *My EUR-Lex* i enganxeu l'URL del seu feed RSS al camp `url`.
  - **DOGC:** enganxeu l'URL d'un feed RSS del DOGC al camp `url`.
- **Hidrogen** i **emmagatzematge:** les cerques de notícies i les paraules clau del BOE de cada alerta (seccions `hidrogen` i `emmagatzematge`). Per crear una altra alerta temàtica, afegiu-hi una secció amb el mateix format i un workflow que cridi `alerta_tematica.py --seccio <nom>`.
- **REE:** `geo_id` de Catalunya per a l'API REData.

El BOE ja inclou les lleis i els decrets llei de Catalunya, les circulars de la CNMC i les resolucions que aproven els procediments d'operació de Redeia.

### Provar-ho a l'ordinador

```bash
python scripts/normativa.py --dies 7 --informe informe.md
python scripts/energia.py
python scripts/alerta_tematica.py --seccio hidrogen
python scripts/alerta_tematica.py --seccio emmagatzematge
```

---

## 📜 Llicència

<img src="assets/ecour.svg" alt="Ecour, transició energètica" height="48">

© **[Ecour](https://www.instagram.com/ecourtransicio/), transició energètica**

[![CC BY-ND 4.0](https://licensebuttons.net/l/by-nd/4.0/88x31.png)](https://creativecommons.org/licenses/by-nd/4.0/deed.ca)

Aquesta obra està subjecta a una llicència [Creative Commons Reconeixement-SenseObraDerivada 4.0 Internacional (CC BY-ND 4.0)](https://creativecommons.org/licenses/by-nd/4.0/deed.ca). Es pot copiar i distribuir lliurement, sense modificar-la i citant-ne l'autoria.

Les dades que mostren els panells pertanyen a les seves fonts (BOE, DOUE, DOGC, REE/Redeia, Icaen, Idescat, MITECO, entre d'altres) i se citen a cada panell.
