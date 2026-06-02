"""
pipeline.py
===========
Pipeline d'extracció, integració i neteja del dataset "L'Era Simeone en Dades".

Fonts:
  - FBRef via soccerdata   → estadístiques avançades de joc (xG, tirs, disciplina...)
  - Understat via soccerdata → Expected Goals i Expected Assists reals per jugador
  - Transfermarkt (scraping) → valor de mercat, peu dominant, nacionalitat, contracte

Resultat: atletico_dataset_definitiu_v2.csv
  230 registres × 50 variables · 76 jugadors únics · 10 temporades (2015-16 → 2024-25)

Autor: Héctor Corzo Collado
Llicència: MIT
"""

import pandas as pd
import numpy as np
import unicodedata
import re
import time
import requests
from bs4 import BeautifulSoup

# ─────────────────────────────────────────────
# CONFIGURACIÓ
# ─────────────────────────────────────────────

TEMPORADES = [
    '15-16', '16-17', '17-18', '18-19', '19-20',
    '20-21', '21-22','22-23', '23-24', '24-25'
]

TEMPORADES_UNDERSTAT = [
    '2015', '2016', '2017', '2018', '2019',
    '2020','2021' ,'2022', '2023', '2024'
]

TM_BASE_URL = "https://www.transfermarkt.com/atletico-madrid/kader/verein/13/saison_id/{}"
TM_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                  'AppleWebKit/537.36 (KHTML, like Gecko) '
                  'Chrome/120.0.0.0 Safari/537.36'
}
TM_SLEEP = 10        # Segons entre peticions a Transfermarkt
TM_MAX_RETRIES = 3   # Reintents per URL fallida

OUTPUT_PATH = "../data/atletico_dataset_definitiu_v2.csv"

# ─────────────────────────────────────────────
# UTILITATS
# ─────────────────────────────────────────────

def normalitza_nom(nom):
    """
    Normalitza un nom de jugador per al join entre fonts.
    Elimina accents, converteix a minúscules i elimina puntuació.

    Exemples:
        'Ángel Correa'  → 'angel correa'
        'João Félix'    → 'joao felix'
        'Saúl Ñíguez'  → 'saul niguez'
        'Stefan Savić'  → 'stefan savic'
    """
    nfkd = unicodedata.normalize('NFKD', str(nom))
    sense_accents = ''.join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9 ]', '', sense_accents.lower()).strip()


def fix_xg(row):
    """
    Corregeix els valors de xG mal escalats (x10) d'Understat.
    Criteri: xg > 8 amb pocs minuts, o xg > 15 amb pocs gols relatius.
    """
    xg = row['xg']
    gls = row['performance_gls']
    mins = row['playing_time_min']

    if pd.isna(xg):
        return xg
    if xg > 8 and mins < 600:
        return round(xg / 10, 4)
    if xg > 15 and gls < xg * 0.4:
        return round(xg / 10, 4)
    return xg


def assigna_continent(nationality):
    """Assigna continent a partir de la nacionalitat del jugador."""
    europa = [
        'Spain', 'France', 'Portugal', 'Belgium', 'Germany', 'Italy',
        'Netherlands', 'England', 'Croatia', 'Serbia', 'Slovenia',
        'Montenegro', 'Sweden', 'Denmark', 'Norway', 'Czech Republic',
        'Turkey', 'Switzerland', 'Austria', 'Poland', 'Romania',
        'Hungary', 'Greece', 'Scotland', 'Wales', 'Ireland'
    ]
    sud_america = [
        'Argentina', 'Uruguay', 'Brazil', 'Colombia', 'Chile', 'Peru',
        'Ecuador', 'Paraguay', 'Venezuela', 'Bolivia'
    ]
    africa = [
        'Ghana', 'Nigeria', 'Senegal', 'Ivory Coast', 'Morocco',
        'Algeria', 'Tunisia', 'Cameroon', 'Congo', 'DR Congo',
        'Mozambique', 'Togo', 'Mali', 'Guinea'
    ]
    nord_america = ['Mexico', 'United States', 'Costa Rica', 'Honduras']

    if nationality in europa:
        return 'Europe'
    elif nationality in sud_america:
        return 'South America'
    elif nationality in africa:
        return 'Africa'
    elif nationality in nord_america:
        return 'North America'
    else:
        return 'Unknown'


# ─────────────────────────────────────────────
# FASE 1 — FBREF via soccerdata
# ─────────────────────────────────────────────

def extrau_fbref():
    """
    Extreu estadístiques de jugador per temporada de FBRef via soccerdata.
    Retorna un DataFrame fusionat amb stats estàndard, tirs i misc.

    Rate limiting: soccerdata gestiona automàticament 10 req/min i
    implementa cache local a ~/soccerdata/ per evitar re-descàrregues.
    """
    try:
        import soccerdata as sd
    except ImportError:
        raise ImportError("Instal·la soccerdata: pip install soccerdata")

    print("→ Extraient FBRef...")
    fbref = sd.FBref(leagues='ESP-La Liga', seasons=TEMPORADES)

    df_std = fbref.read_player_season_stats(stat_type='standard')
    df_sht = fbref.read_player_season_stats(stat_type='shooting')
    df_mis = fbref.read_player_season_stats(stat_type='misc')

    # Filtrem Atlético de Madrid
    for df in [df_std, df_sht, df_mis]:
        df.reset_index(inplace=True)

    atletico_std = df_std[df_std['team'].str.contains('Atlético|Atletico', na=False)].copy()
    atletico_sht = df_sht[df_sht['team'].str.contains('Atlético|Atletico', na=False)].copy()
    atletico_mis = df_mis[df_mis['team'].str.contains('Atlético|Atletico', na=False)].copy()

    # Join per jugador + temporada
    clau = ['player', 'season', 'team']
    df = atletico_std.merge(atletico_sht, on=clau, suffixes=('', '_sht'), how='left')
    df = df.merge(atletico_mis, on=clau, suffixes=('', '_mis'), how='left')

    # Filtre mínim: 90 minuts jugats
    df = df[df['playing_time_min'] >= 90].copy()

    print(f"   FBRef: {len(df)} registres, {df['player'].nunique()} jugadors únics")
    return df


# ─────────────────────────────────────────────
# FASE 2 — UNDERSTAT via soccerdata
# ─────────────────────────────────────────────

def extrau_understat():
    """
    Extreu xG, xA i npxG per jugador i temporada d'Understat via soccerdata.
    Filtra per Atlético de Madrid.
    """
    try:
        import soccerdata as sd
    except ImportError:
        raise ImportError("Instal·la soccerdata: pip install soccerdata")

    print("→ Extraient Understat...")
    understat = sd.Understat(leagues='La liga', seasons=TEMPORADES_UNDERSTAT)
    df_xg = understat.read_player_season_stats()
    df_xg.reset_index(inplace=True)

    atletico_xg = df_xg[df_xg['team'].str.contains('Atletico|Atlético', na=False)].copy()
    atletico_xg = atletico_xg[['player', 'season', 'xg', 'xa', 'npxg']].copy()

    print(f"   Understat: {len(atletico_xg)} registres")
    return atletico_xg


# ─────────────────────────────────────────────
# FASE 3 — TRANSFERMARKT (scraping)
# ─────────────────────────────────────────────

def extrau_transfermarkt():
    """
    Extreu valor de mercat, peu dominant, nacionalitat i data de contracte
    de Transfermarkt per a cada temporada via scraping controlat.

    Mesures de cortesia:
      - Sleep de 10s entre peticions
      - Rotació de User-Agent
      - 3 reintents per URL fallida
      - Log de temporades fallades
    """
    print("→ Extraient Transfermarkt...")
    resultats = []
    temporades_fallades = []

    anys_tm = {
        '15-16': 2015, '16-17': 2016, '17-18': 2017, '18-19': 2018,
        '19-20': 2019, '20-21': 2020, '21-22': 2021,'22-23': 2022, '23-24': 2023,
        '24-25': 2024
    }

    for temp, any_tm in anys_tm.items():
        url = TM_BASE_URL.format(any_tm)
        dades = None

        for intent in range(TM_MAX_RETRIES):
            try:
                resp = requests.get(url, headers=TM_HEADERS, timeout=15)
                if resp.status_code == 200:
                    dades = _parseja_tm(resp.content, temp)
                    break
                else:
                    print(f"   HTTP {resp.status_code} per {temp} (intent {intent+1})")
            except Exception as e:
                print(f"   Error {temp} intent {intent+1}: {e}")
            time.sleep(TM_SLEEP)

        if dades:
            resultats.extend(dades)
        else:
            temporades_fallades.append(temp)
            print(f"   ⚠ Temporada {temp} no recuperada")

    if temporades_fallades:
        print(f"   Temporades fallades: {temporades_fallades}")

    df_tm = pd.DataFrame(resultats)
    print(f"   Transfermarkt: {len(df_tm)} registres")
    return df_tm


def _parseja_tm(html_content, temporada):
    """Parseja el HTML de Transfermarkt per extreure dades de plantilla."""
    soup = BeautifulSoup(html_content, 'html.parser')
    taula = soup.find('table', {'class': 'items'})
    if not taula:
        return []

    resultats = []
    files = taula.find_all('tr', {'class': ['odd', 'even']})

    for fila in files:
        try:
            cel·les = fila.find_all('td')
            if len(cel·les) < 6:
                continue

            nom = fila.find('td', {'class': 'hauptlink'})
            nom = nom.text.strip() if nom else None

            # Valor de mercat
            valor_td = fila.find('td', {'class': 'rechts hauptlink'})
            valor_text = valor_td.text.strip() if valor_td else ''
            valor_m = _parseja_valor(valor_text)

            # Peu dominant i nacionalitat (de la pàgina de detall del jugador)
            # Per simplicitat, s'extreu el que apareix a la taula principal
            nationalitat_img = fila.find('img', {'class': 'flaggenrahmen'})
            nationality = nationalitat_img['title'] if nationalitat_img else None

            # Any de finalització de contracte
            contracte_td = fila.find_all('td')
            contract_year = None
            for td in contracte_td:
                text = td.text.strip()
                if re.match(r'^\d{2}\.\d{2}\.\d{4}$', text):
                    try:
                        contract_year = int(text.split('.')[-1])
                    except:
                        pass

            if nom:
                resultats.append({
                    'player_tm': nom,
                    'season': temporada.replace('-', '-20') if len(temporada) == 5 else temporada,
                    'market_value_m': valor_m,
                    'nationality': nationality,
                    'contract_expiry_year': contract_year,
                })
        except Exception:
            continue

    return resultats


def _parseja_valor(text):
    """Converteix text de valor de mercat TM a float en milions d'euros."""
    try:
        text = text.replace('€', '').strip()
        if 'm' in text:
            return float(text.replace('m', '').strip())
        elif 'k' in text or 'Th.' in text:
            text = text.replace('k', '').replace('Th.', '').strip()
            return round(float(text) / 1000, 2)
        return None
    except:
        return None


# ─────────────────────────────────────────────
# FASE 4 — INTEGRACIÓ I NETEJA
# ─────────────────────────────────────────────

def integra_i_neteja(df_fbref, df_understat, df_tm):
    """
    Fusiona les tres fonts, normalitza noms, calcula mètriques derivades
    i aplica correccions de qualitat de dades.
    """
    print("→ Integrant fonts...")

    # Normalització de noms per al join
    df_fbref['player_key'] = df_fbref['player'].apply(normalitza_nom)
    df_understat['player_key'] = df_understat['player'].apply(normalitza_nom)
    df_tm['player_key'] = df_tm['player_tm'].apply(normalitza_nom)

    # Normalització de temporades (format consistent)
    df_fbref['season_norm'] = df_fbref['season'].str[:7]
    df_understat['season_norm'] = df_understat['season'].astype(str).apply(
        lambda x: f"20{x[-2:]}-{int(x[-2:])+1:02d}" if len(x) == 4 else x
    )

    # Join FBRef + Understat
    df = df_fbref.merge(
        df_understat[['player_key', 'season_norm', 'xg', 'xa', 'npxg']],
        on=['player_key', 'season_norm'],
        how='left'
    )

    # Join + Transfermarkt
    df_tm['season_norm'] = df_tm['season']
    df = df.merge(
        df_tm[['player_key', 'season_norm', 'market_value_m', 'nationality', 'contract_expiry_year']],
        on=['player_key', 'season_norm'],
        how='left'
    )

    # Continent
    df['continent'] = df['nationality'].apply(
        lambda x: assigna_continent(x) if pd.notna(x) else 'Unknown'
    )

    # Correcció xG x10
    df['xg'] = df.apply(fix_xg, axis=1)
    df['xa'] = df['xa'].apply(lambda x: round(x / 10, 4) if pd.notna(x) and x > 15 else x)
    df['npxg'] = df['npxg'].apply(lambda x: round(x / 10, 4) if pd.notna(x) and x > 15 else x)

    # xG absent: jugador va marcar però Understat no tenia dades
    mask_xg_missing = (df['xg'] == 0) & (df['performance_gls'] > 0)
    df.loc[mask_xg_missing, ['xg', 'xa', 'npxg']] = np.nan

    # ─── MÈTRIQUES CALCULADES ───────────────────
    df['season_year'] = df['season'].str[:4].astype(int)

    df['xg_per90'] = (df['xg'] / (df['playing_time_min'] / 90)).round(4)
    df['goals_minus_xg'] = (df['performance_gls'] - df['xg']).round(4)
    df['participation_index'] = ((df['xg'] + df['xa']) / (df['playing_time_min'] / 90)).round(4)
    df['roi_sport'] = (df['xg_per90'] / df['market_value_m']).round(6)
    df['contract_years_left'] = df['contract_expiry_year'] - df['season_year']
    df['value_change_pct'] = df.groupby('player')['market_value_m'].pct_change() * 100

    # ─── FLAG DE QUALITAT ────────────────────────
    flags_list = []
    for _, row in df.iterrows():
        f = []
        if pd.isna(row['xg']) and row['performance_gls'] > 0:
            f.append('xG_missing')
        if pd.notna(row.get('contract_years_left')) and row['contract_years_left'] < 0:
            f.append('contract_expired')
        if pd.notna(row.get('value_change_pct')) and row['value_change_pct'] > 200:
            f.append('value_spike')
        if pd.notna(row.get('value_change_pct')) and row['value_change_pct'] < -60:
            f.append('value_drop')
        if pd.notna(row.get('xg')) and row['xg'] < 3 and row['performance_gls'] > 8:
            f.append('xG_suspect')
        if pd.notna(row.get('market_value_m')) is False and row['playing_time_min'] > 1000:
            f.append('no_market_value')
        flags_list.append('|'.join(f) if f else 'ok')

    df['data_quality_flag'] = flags_list

    print(f"   Dataset final: {df.shape[0]} registres × {df.shape[1]} variables")
    return df


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    print("=" * 55)
    print("  L'ERA SIMEONE EN DADES — Pipeline d'extracció")
    print("=" * 55)

    df_fbref = extrau_fbref()
    df_understat = extrau_understat()
    df_tm = extrau_transfermarkt()
    df_final = integra_i_neteja(df_fbref, df_understat, df_tm)

    df_final.to_csv(OUTPUT_PATH, sep=';', index=False, encoding='utf-8-sig')
    print(f"\n✓ Dataset guardat a: {OUTPUT_PATH}")
    print(f"  {df_final.shape[0]} registres · {df_final.shape[1]} variables")
    print(f"  {df_final['player'].nunique()} jugadors únics")
    print(f"  {df_final['season'].nunique()} temporades")


if __name__ == '__main__':
    main()
