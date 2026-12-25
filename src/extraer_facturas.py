"""Extrae los datos de las facturas PDF de luz y gas (formato de una comercializadora concreta) a CSV.

Uso:
    python src/extraer_facturas.py

Lee  data/real_local/facturas_luz/*.pdf y data/real_local/facturas_gas/*.pdf
y escribe data/real_local/procesado/facturas_luz.csv y facturas_gas.csv.
No guarda datos personales (titular, NIF, dirección, CUPS, cuenta bancaria, nº de factura).
"""
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pandas as pd
import pdfplumber

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / "data" / "real_local"
SALIDA = ENTRADA / "procesado"

NUM = r"(-?[\d\.]+,\d+|-?\d+)"  # número en formato español: 1.234,56
FECHA = r"(\d{2}/\d{2}/\d{4})"


def num(texto):
    return float(texto.replace(".", "").replace(",", "."))


def fecha(texto):
    return datetime.strptime(texto, "%d/%m/%Y").date()


def texto_pdf(ruta):
    with pdfplumber.open(ruta) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages[:2])


def buscar(patron, texto, conv=num, obligatorio=True):
    m = re.search(patron, texto)
    if not m:
        if obligatorio:
            raise ValueError(f"No encuentro: {patron}")
        return None
    return conv(m.group(1))


def comun(texto, ruta):
    """Campos que comparten luz y gas."""
    m = re.search(rf"Periodo de consumo:\s*{FECHA} a {FECHA}", texto)
    inicio, fin = fecha(m.group(1)), fecha(m.group(2))
    return {
        "archivo": ruta.name,
        "fecha_factura": buscar(rf"Fecha de factura\s*:\s*{FECHA}", texto, fecha),
        "inicio": inicio,
        "fin": fin,
        "dias": (fin - inicio).days + 1,
        "alquiler_contador": buscar(rf"Alquiler de equipos de medida y control \(.*?\)\s*{NUM} €", texto),
        "base_imponible": buscar(rf"Base imponible\s*{NUM} €", texto),
        "iva_pct": buscar(r"IVA[^\n]*?\(([\d,]+)%\)", texto),
        # Puede haber varias líneas de IVA (p. ej. 10 % energía y 21 % alquiler del contador)
        "iva": round(sum(num(i) for i in re.findall(rf"IVA[^\n]*s/[\d\.,]+ €\s*{NUM} €", texto)), 2),
        "total": buscar(rf"TOTAL IMPORTE FACTURA\s*{NUM} €", texto),
    }


def factura_luz(ruta):
    t = texto_pdf(ruta)
    fila = comun(t, ruta)

    # Potencia: puede haber varias líneas por periodo si cambia el precio a mitad de factura
    pot = defaultdict(lambda: {"kw": 0.0, "importe": 0.0, "precio_dia": 0.0})
    for p, kw, precio, dias, imp in re.findall(
        rf"Periodo (P\d) \(.*?\): {NUM} kW \* {NUM} €/kW día \* (\d+) días {NUM} €", t
    ):
        pot[p]["kw"] = num(kw)
        pot[p]["precio_dia"] = num(precio)
        pot[p]["importe"] += num(imp)
    for p in ("P1", "P2"):
        fila[f"potencia_kw_{p}"] = pot[p]["kw"]
        fila[f"precio_potencia_{p}_eur_kw_dia"] = pot[p]["precio_dia"]
        fila[f"importe_potencia_{p}"] = round(pot[p]["importe"], 2)

    # Energía: tres bloques (peaje, cargos y coste de la energía), cada uno con P1-P3
    bloques = {
        "peaje": r"Importe por peaje de acceso:(.*?)Importe por cargos",
        "cargos": r"Importe por cargos del sistema eléctrico:(.*?)Importe por coste",
        "energia": r"Importe por coste de la energia:(.*?)Subtotal",
    }
    kwh = defaultdict(float)
    for nombre, patron in bloques.items():
        seccion = re.search(patron, t, re.S).group(1)
        importes = defaultdict(float)
        for p, q, precio, imp in re.findall(
            rf"Periodo (P\d) \(.*?\): {NUM} kWh \* {NUM} €/kWh {NUM} €", seccion
        ):
            importes[p] += num(imp)
            fila[f"precio_{nombre}_{p}_eur_kwh"] = num(precio)
            if nombre == "energia":
                kwh[p] += num(q)
        for p in ("P1", "P2", "P3"):
            fila[f"importe_{nombre}_{p}"] = round(importes[p], 2)
    for p in ("P1", "P2", "P3"):
        fila[f"kwh_{p}"] = kwh[p]
    fila["kwh_total"] = sum(kwh.values())

    fila["impuesto_electricidad"] = buscar(rf"Impuesto electricidad \(.*?\)\s*{NUM} €", t)
    fila["potencia_max_anio_movil_P1_w"] = buscar(r"año movil: P1 (\d+)", t, int, False)
    fila["potencia_max_anio_movil_P2_w"] = buscar(r"año movil: P1 \d+ / P2 (\d+)", t, int, False)
    return fila


def factura_gas(ruta):
    t = texto_pdf(ruta)
    fila = comun(t, ruta)
    fila["m3"] = buscar(rf"Consumo \(m3\)\s*{NUM} m3", t)
    fila["kwh"] = buscar(rf"Consumo \(m3\)\s*[\d\.,]+ m3\s*{NUM} kWh", t)
    fila["factor_conversion"] = buscar(r"factor de conversión de referencia del\s*periodo \(([\d,\.]+)\)", t)

    # Término fijo y energía pueden venir partidos en varias líneas (cambio de precio)
    fijo = re.findall(rf"{NUM} €/día \* \d+ días {NUM} €", t)
    fila["importe_termino_fijo"] = round(sum(num(imp) for _, imp in fijo), 2)
    fila["precio_termino_fijo_eur_dia"] = num(fijo[-1][0])

    def bloque(patron):
        seccion = re.search(patron, t, re.S).group(1)
        lineas = re.findall(rf"{NUM} kWh \* {NUM} €/kWh {NUM} €", seccion)
        return round(sum(num(l[2]) for l in lineas), 2), (num(lineas[-1][1]) if lineas else None)

    fila["importe_energia"], fila["precio_energia_eur_kwh"] = bloque(r"Importe por coste de la energia:(.*?)(?:Importe por peaje|Subtotal)")
    fila["importe_peaje"], fila["precio_peaje_eur_kwh"] = bloque(r"Importe por peaje de acceso:(.*?)Subtotal")
    fila["impuesto_hidrocarburos"] = buscar(rf"Impuesto hidrocarburo \(.*?\)\s*{NUM} €", t)
    fila["cuota_gts"] = buscar(rf"Cuota GTS[^\n]*?\s{NUM} €", t, obligatorio=False)
    fila["tasa_cnmc"] = buscar(rf"Tasa CNMC[^\n]*?\s{NUM} €", t, obligatorio=False)

    # Cargos puntuales (p. ej. inspección periódica de la instalación)
    otros = re.search(r"\nOtros:\n(.*?)Subtotal otros conceptos", t, re.S)
    fila["otros_cargos"] = round(sum(num(i) for i in re.findall(rf"{NUM} €", otros.group(1))), 2) if otros else 0.0
    fila["otros_cargos_detalle"] = " | ".join(l.strip() for l in otros.group(1).strip().splitlines()) if otros else ""
    return fila


def comprobar(df, conceptos):
    """La suma de conceptos + IVA debe dar el total de la factura (±2 céntimos)."""
    suma = df[conceptos].sum(axis=1) + df["iva"]
    df["cuadra"] = (suma - df["total"]).abs() <= 0.02
    return df


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)

    luz = pd.DataFrame([factura_luz(r) for r in sorted(ENTRADA.glob("facturas_luz/*.pdf"))])
    luz = luz.sort_values("inicio").reset_index(drop=True)
    conceptos_luz = [c for c in luz.columns if c.startswith("importe_")] + ["impuesto_electricidad", "alquiler_contador"]
    luz = comprobar(luz, conceptos_luz)
    luz.to_csv(SALIDA / "facturas_luz.csv", index=False)

    gas = pd.DataFrame([factura_gas(r) for r in sorted(ENTRADA.glob("facturas_gas/*.pdf"))])
    gas = gas.sort_values("inicio").reset_index(drop=True)
    conceptos_gas = ["importe_termino_fijo", "importe_energia", "importe_peaje", "impuesto_hidrocarburos",
                     "alquiler_contador", "cuota_gts", "tasa_cnmc", "otros_cargos"]
    gas = comprobar(gas, conceptos_gas)
    gas.to_csv(SALIDA / "facturas_gas.csv", index=False)

    print(f"Luz: {len(luz)} facturas, {int(luz['cuadra'].sum())} cuadran con el total")
    print(f"Gas: {len(gas)} facturas, {int(gas['cuadra'].sum())} cuadran con el total")


if __name__ == "__main__":
    main()
