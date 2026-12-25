"""Crea un conjunto de datos sintético con la misma estructura que los reales, para publicar en GitHub.

Uso:
    python src/generar_sintetico.py

Lee data/real_local y escribe data/sintetico. Lo que cambia:
- La curva horaria se multiplica por un factor y por ruido aleatorio en cada hora: sigue el mismo
  tipo de patrón, pero ningún valor coincide con el real.
- Las facturas se recalculan con esa curva sintética y los mismos precios unitarios.
- El CUPS, los nombres de archivo y cualquier identificador son ficticios.
Los precios de mercado (REE, PVGIS) son públicos y se comparten tal cual en data/precios.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
REAL = RAIZ / "data" / "real_local"
SINT = RAIZ / "data" / "sintetico"
CUPS = "ES0000000000000000XX"
FACTOR, RUIDO, SEMILLA = 1.18, 0.35, 42
P = ["P1", "P2", "P3"]


def curva_sintetica(rng):
    c = pd.read_csv(next((REAL / "datadis").glob("Consumo_*.csv")), sep=";", decimal=",", dtype={"hora": str})
    # Barajo días enteros dentro de cada mes, sin mezclar laborables con fines de semana:
    # se conserva el patrón diario y estacional, pero no la secuencia real de cada día
    fechas = pd.to_datetime(c["fecha"])
    dias = pd.DataFrame({"fecha": fechas.drop_duplicates().sort_values().values})
    dias["grupo"] = dias.fecha.dt.strftime("%Y-%m") + (dias.fecha.dt.day_of_week >= 5).astype(str)
    dias["origen"] = dias.groupby("grupo").fecha.transform(lambda s: rng.permutation(s.values))
    # En el cambio de hora de octubre la hora "02:00" aparece dos veces: me quedo con la media
    perfil = c.assign(fecha_dt=fechas).groupby(["fecha_dt", "hora"])["consumo_kWh"].mean()
    origen = dict(zip(dias.fecha, dias.origen))
    c["consumo_kWh"] = [perfil.get((origen[f], h), np.nan) for f, h in zip(fechas, c["hora"])]
    c["consumo_kWh"] = c["consumo_kWh"].fillna(c["consumo_kWh"].median())  # días de 23/25 horas
    ruido = rng.lognormal(mean=0, sigma=RUIDO, size=len(c))
    c["consumo_kWh"] = (c["consumo_kWh"] * FACTOR * ruido).round(3)
    c["cups"] = CUPS
    salida = SINT / "datadis"
    salida.mkdir(parents=True, exist_ok=True)
    c.to_csv(salida / "Consumo_sintetico.csv", sep=";", decimal=",", index=False)

    pot = pd.read_csv(next((REAL / "datadis").glob("Potencias_*.csv")), sep=";", decimal=",")
    pot["cups"] = CUPS
    pot["maximoPotenciaDemandadaKW"] = (pot["maximoPotenciaDemandadaKW"] * rng.uniform(0.9, 1.05, len(pot))).round(3)
    pot.to_csv(salida / "Potencias_sintetico.csv", sep=";", decimal=",", index=False)
    return c


def periodos(c):
    fecha = pd.to_datetime(c["fecha"])
    hora = c["hora"].str.slice(0, 2).astype(int) - 1
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from analisis import periodo_2_0td
    return pd.DataFrame({"fecha": fecha, "kwh": c["consumo_kWh"], "periodo": periodo_2_0td(fecha, hora)})


def facturas_luz(curva):
    luz = pd.read_csv(REAL / "procesado" / "facturas_luz.csv", parse_dates=["inicio", "fin"])
    for i, f in luz.iterrows():
        tramo = curva[(curva.fecha >= f.inicio) & (curva.fecha <= f.fin)]
        kwh = tramo.groupby("periodo").kwh.sum().reindex(P, fill_value=0).round(0)
        for p in P:
            luz.at[i, f"kwh_{p}"] = kwh[p]
            for b in ("peaje", "cargos", "energia"):
                luz.at[i, f"importe_{b}_{p}"] = round(kwh[p] * f[f"precio_{b}_{p}_eur_kwh"], 2)
        luz.at[i, "kwh_total"] = kwh.sum()
    importes = [c for c in luz.columns if c.startswith("importe_")]
    # Impuesto eléctrico rebajado (0,5 %) en las mismas facturas que el IVA rebajado (10 %)
    tipo_iee = np.where(luz["iva_pct"] == 10, 0.005, 0.0511)
    luz["impuesto_electricidad"] = (luz[importes].sum(axis=1) * tipo_iee).round(2)
    luz["base_imponible"] = (luz[importes].sum(axis=1) + luz["impuesto_electricidad"] + luz["alquiler_contador"]).round(2)
    luz["iva"] = (luz["base_imponible"] * luz["iva_pct"] / 100).round(2)
    luz["total"] = (luz["base_imponible"] + luz["iva"]).round(2)
    luz["archivo"] = [f"luz_sintetica_{i + 1:02d}.pdf" for i in range(len(luz))]
    luz["cuadra"] = True
    return luz


def facturas_gas(rng):
    gas = pd.read_csv(REAL / "procesado" / "facturas_gas.csv", parse_dates=["inicio", "fin"])
    gas["kwh"] = (gas["kwh"] * FACTOR * rng.uniform(0.85, 1.15, len(gas))).round(0)
    gas["m3"] = (gas["kwh"] / gas["factor_conversion"]).round(0)
    gas["importe_energia"] = (gas["kwh"] * gas["precio_energia_eur_kwh"]).round(2)
    gas["importe_peaje"] = (gas["kwh"] * gas["precio_peaje_eur_kwh"]).round(2)
    gas["impuesto_hidrocarburos"] = (gas["kwh"] * 0.0014).round(2)
    conceptos = ["importe_termino_fijo", "importe_energia", "importe_peaje", "impuesto_hidrocarburos",
                 "alquiler_contador", "cuota_gts", "tasa_cnmc", "otros_cargos"]
    gas["base_imponible"] = gas[conceptos].sum(axis=1).round(2)
    gas["iva"] = (gas["base_imponible"] * gas["iva_pct"] / 100).round(2)
    gas["total"] = (gas["base_imponible"] + gas["iva"]).round(2)
    gas["archivo"] = [f"gas_sintetico_{i + 1:02d}.pdf" for i in range(len(gas))]
    gas["cuadra"] = True
    return gas


def main():
    rng = np.random.default_rng(SEMILLA)
    c = curva_sintetica(rng)
    curva = periodos(c)
    (SINT / "procesado").mkdir(parents=True, exist_ok=True)
    luz = facturas_luz(curva)
    luz.to_csv(SINT / "procesado" / "facturas_luz.csv", index=False)
    gas = facturas_gas(rng)
    gas.to_csv(SINT / "procesado" / "facturas_gas.csv", index=False)
    real = pd.read_csv(next((REAL / "datadis").glob("Consumo_*.csv")), sep=";", decimal=",")
    print(f"Curva sintética: {curva.kwh.sum():.0f} kWh (real {real.consumo_kWh.sum():.0f}) · "
          f"correlación hora a hora con la real: {np.corrcoef(curva.kwh, real.consumo_kWh)[0, 1]:.2f}")
    print(f"Luz sintética: {luz.total.sum():.2f} € · Gas sintético: {gas.total.sum():.2f} €")
    print("Escrito en", SINT)


if __name__ == "__main__":
    main()
