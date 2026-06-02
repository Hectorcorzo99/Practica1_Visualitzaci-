# L'Era Simeone en Dades

**Rendiment esportiu, valor econòmic i evolució tàctica de l'Atlético de Madrid**  
Temporades 2015–16 · 2024–25 (10 temporades completes)

---

## Visualització

🔗 **[Veure la visualització a Flourish](https://public.flourish.studio/story/3687692/)**

La visualització és accessible públicament sense necessitat de registre.

---

## Descripció del projecte

Projecte de visualització de dades desenvolupat com a pràctica final de l'assignatura **Visualització de Dades** del Grau en Ciència de Dades de la **Universitat Oberta de Catalunya (UOC)**

El dataset s'ha construït **ad-hoc** mitjançant un pipeline d'integració en Python que fusiona tres fonts heterogènies:

| Font | Variables principals | Accés |
|------|---------------------|-------|
| [FBRef](https://fbref.com) via `soccerdata` | Minuts, gols, assistències, tirs, targetes, intercepcions... | Gratuït |
| [Understat](https://understat.com) via `soccerdata` | xG, xA, npxG per jugador i temporada | Gratuït |
| [Transfermarkt](https://www.transfermarkt.com) (scraping) | Valor de mercat, peu dominant, nacionalitat, contracte | Gratuït |

**Dataset final:** 230 registres × 50 variables · 76 jugadors únics · 10 temporades completes

---

## Preguntes de recerca

### Eix A — Rendiment individual
- Quins jugadors han tingut el millor xG per 90 minuts al llarg de 10 temporades? Hi ha un patró per posició? Està correlacionat amb el valor de mercat?
- Qui consistentment supera el seu xG (`goals_minus_xg` positiu)? Qui el malbarata?

### Eix B — Eficiència econòmica
- Quin és el `roi_sport` de cada jugador? Qui aporta més rendiment per milió € invertit?

### Eix C — Evolució tàctica
- Com han evolucionat els tirs a porteria i la disciplina per temporada?
- Hi ha diferències de `xg_per90` per continent d'origen?

---

## Mètriques calculades

| Mètrica | Fórmula | Descripció |
|---------|---------|-----------|
| `xg_per90` | `xg / (min / 90)` | xG normalitzat pel temps jugat |
| `goals_minus_xg` | `gols - xg` | Sobrerendiment ofensiu |
| `participation_index` | `(xg + xa) / (min / 90)` | Contribució total a l'atac per 90 min |
| `roi_sport` | `xg_per90 / market_value_m` | Rendiment per milió € de valor de mercat |
| `value_change_pct` | `(VM_t - VM_{t-1}) / VM_{t-1} × 100` | Variació anual del valor de mercat |
| `contract_years_left` | `contract_expiry_year - season_year` | Anys de contracte restants |

---

## Estructura del repositori

```
atletico-simeone-dataviz/
│
├── README.md
├── LICENSE
│
├── data/
│   ├── atletico_dataset_definitiu.csv   ← Dataset final
│
└── src/
    └── practica1.py                         ← Pipeline d'extracció i neteja
```

---

## Com executar el pipeline

### Requisits

```bash
pip install soccerdata pandas numpy requests beautifulsoup4
```

### Execució

```bash
cd src
python pipeline.py
```

El pipeline extreu les dades de les tres fonts, les fusiona i genera el fitxer `data/atletico_dataset_definitiu_v2.csv`.

> ⚠️ **Nota:** L'extracció de Transfermarkt via scraping pot trigar entre 5 i 15 minuts per les mesures de rate limiting implementades (10s entre peticions). FBRef via `soccerdata` implementa cache local a `~/soccerdata/`, de manera que execucions posteriors són molt més ràpides.

---

## Qualitat de dades

El dataset inclou la columna `data_quality_flag` que documenta les anomalies de cada registre:

| Flag | Descripció |
|------|-----------|
| `ok` | Registre net, sense anomalies |
| `xG_missing` | xG absent per falta de cobertura d'Understat |
| `xG_suspect` | xG incoherent amb els gols marcats |
| `contract_expired` | Contracte ja expirat al moment del registre |
| `value_spike` | Variació de valor > 200% (real però extrema) |
| `value_drop` | Caiguda de valor > 60% |
| `no_market_value` | Jugador amb molts minuts però sense dada TM |

---

## Llicència

Aquest projecte està publicat sota la llicència [MIT](LICENSE).

Les dades provenen de fonts de lliure accés (FBRef CC BY-SA 4.0, Understat i Transfermarkt per a ús acadèmic).

---

## Autor

**Héctor Corzo Collado**  
Grau en Ciència de Dades · UOC · 2025–2026
