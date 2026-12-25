"""Descarga precios horarios de REE ESIOS y los guarda en data/precios/.

Uso:
    ESIOS_API_TOKEN=... python src/precios_esios.py 2026-01-29 2026-12-20

Indicadores:
    1001  PVPC 2.0TD: término de energía activa (energía + peajes + cargos), €/MWh, Península (geo 8741)
    600   Precio del mercado diario OMIE, €/MWh, España (geo 3)

Basado en el conector del proyecto Power Pricing.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "data" / "precios"
URL = "https://api.esios.ree.es/indicators/{id}"
INDICADORES = {"pvpc_2_0td": (1001, 8741), "omie": (600, 3)}
TROZO_DIAS = 21


def descargar(indicador, geo, inicio, fin, token):
    sesion = requests.Session()
    sesion.headers.update({"Accept": "application/json; application/vnd.esios-api-v1+json",
                           "Content-Type": "application/json", "x-api-key": token})
    trozos = []
    cursor = inicio
    while cursor < fin:
        hasta = min(cursor + timedelta(days=TROZO_DIAS), fin)
        r = sesion.get(URL.format(id=indicador), timeout=30, params=[
            ("start_date", cursor.strftime("%Y-%m-%dT%H:%M:%SZ")),
            ("end_date", hasta.strftime("%Y-%m-%dT%H:%M:%SZ")),
            ("time_trunc", "hour"), ("time_agg", "average"), ("geo_ids[]", str(geo)),
        ])
        r.raise_for_status()
        valores = pd.DataFrame(r.json()["indicator"]["values"])
        if not valores.empty:
            if "geo_id" in valores:
                valores = valores[valores.geo_id == geo]
            trozos.append(valores[["datetime_utc", "value"]])
        cursor = hasta
    serie = pd.concat(trozos)
    serie["datetime_utc"] = pd.to_datetime(serie["datetime_utc"], utc=True)
    return serie.drop_duplicates("datetime_utc").sort_values("datetime_utc")


def main():
    token = os.environ.get("ESIOS_API_TOKEN")
    if not token:
        sys.exit("Falta la variable de entorno ESIOS_API_TOKEN")
    inicio = datetime.fromisoformat(sys.argv[1]).replace(tzinfo=timezone.utc) - timedelta(hours=2)
    fin = datetime.fromisoformat(sys.argv[2]).replace(tzinfo=timezone.utc)
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, (indicador, geo) in INDICADORES.items():
        serie = descargar(indicador, geo, inicio, fin, token)
        serie["hora_local"] = serie["datetime_utc"].dt.tz_convert("Europe/Madrid")
        serie = serie.rename(columns={"value": "eur_mwh"})
        serie.to_csv(SALIDA / f"{nombre}.csv", index=False)
        print(f"{nombre}: {len(serie)} horas, {serie.hora_local.min():%d/%m/%Y %H:%M} → {serie.hora_local.max():%d/%m/%Y %H:%M}, "
              f"media {serie.eur_mwh.mean():.1f} €/MWh")


if __name__ == "__main__":
    main()
