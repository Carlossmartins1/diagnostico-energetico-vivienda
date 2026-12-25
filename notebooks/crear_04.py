"""Genera notebooks/04_autoconsumo.ipynb (se ejecuta después con nbconvert)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell

nb.cells = [
    md("""# 04 · Autoconsumo solar

**Pregunta:** ¿me compensaría producir mi propia electricidad con placas solares?

Vivo de alquiler, así que lo planteo con **supuestos**, sin la azotea ni el balcón medidos:
- **Kit de balcón de 800 W** (dos paneles que se enchufan): lo más realista en un piso. Pruebo orientación sur y oeste, con los paneles en vertical (90°).
- **Tejado de 1,5 kWp al sur con 30° de inclinación**: escenario hipotético, por si fuera mi vivienda.

**Por qué importan la superficie, la orientación y la inclinación:** la superficie limita cuántos paneles caben (los kWp); la orientación y la inclinación deciden cuánta luz reciben. Un panel vertical en un balcón produce bastante menos por kWp que uno inclinado a 30° en un tejado.

**Datos:**
- Producción hora a hora de un año tipo (2023) con **PVGIS** de la Comisión Europea, con coordenadas genéricas del centro de Madrid (`src/pvgis.py`).
- Mi curva horaria de Datadis.
- Los cálculos están en `src/analisis.py`.

**Supuestos (a confirmar con presupuestos reales):**
- Coste orientativo: 800 € el kit de balcón y 2.700 € el tejado.
- Vida útil: 20 años el balcón y 25 el tejado.
- Pérdida de rendimiento del 0,5 % al año y tasa de descuento del 3 %.
- El balcón no cobra los excedentes. El tejado los compensa a 0,05 €/kWh."""),
    code("""import os
import sys
from pathlib import Path
RAIZ = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(RAIZ / "src"))
import analisis as a
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3, "font.size": 10})
MODO = os.environ.get("DIAG_DATOS", "real_local")
FIG = RAIZ / "informe" / ("figuras" if MODO == "real_local" else "figuras_sintetico")
FIG.mkdir(parents=True, exist_ok=True)

luz, gas = a.cargar_facturas()
curva = a.cargar_curva()
precio_actual = a.precios_periodo(luz)
precio_fija = a.precios_periodo_fija(luz, 0.14)
tabla, horario = a.solar(curva, precio_actual)
print("Precio variable por kWh (con impuestos):")
print("  Tarifa actual:", {k: round(float(v), 3) for k, v in precio_actual.items()})
print("  Con tarifa fija a 0,14:", {k: round(float(v), 3) for k, v in precio_fija.items()})"""),

    md("""## 1. Producción y autoconsumo
Cruzo cada hora de producción solar con mi consumo de esa misma hora. Solo ahorro la energía que consumo **en el momento** en que se produce (autoconsumo). Lo que sobra son excedentes."""),
    code("""cols = ["instalacion", "produccion_kwh", "autoconsumo_kwh", "autoconsumo_pct", "cubre_consumo_pct"]
print(tabla[tabla.precio_luz == "Precio actual"][cols].to_string(index=False))

fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
for ax, esc, titulo in [(axes[0], "balcon_sur", "Kit de balcón 800 W (sur)"), (axes[1], "tejado_sur", "Tejado 1,5 kWp (sur, 30°)")]:
    h = horario[esc] * 1000
    ax.fill_between(h.index, h.pv, color="#ffd166", alpha=0.6, label="Producción solar")
    ax.plot(h.index, h.kwh, color="#2a6f97", lw=2, label="Mi consumo")
    ax.fill_between(h.index, h.auto, color="#2a9d8f", alpha=0.7, label="Autoconsumo")
    ax.set_title(titulo); ax.set_xlabel("Hora del día"); ax.set_xticks(range(0, 24, 3))
axes[0].set_ylabel("Wh (media de cada hora)")
axes[0].legend(frameon=False, loc="upper left")
plt.tight_layout(); plt.savefig(FIG / "04_solar_perfil.png"); plt.show()"""),

    md("""## 2. Rentabilidad
Calculo el ahorro anual, el plazo de retorno, el VAN y la TIR con tres niveles de precio de la luz. La rentabilidad depende mucho del precio: si la luz baja, cada kWh autoconsumido vale menos."""),
    code("""cols = ["instalacion", "precio_luz", "ahorro_eur_anio", "retorno_anios", "van_eur", "tir_pct"]
print(tabla[cols].to_string(index=False))

fig, ax = plt.subplots(figsize=(9, 3.6))
for esc, color in [("balcon_sur", "#2a9d8f"), ("balcon_oeste", "#8d99ae"), ("tejado_sur", "#f4a259")]:
    t = tabla[tabla.escenario == esc]
    ax.plot(t.precio_luz, t.retorno_anios, "o-", color=color, label=t.instalacion.iloc[0])
ax.set_ylabel("Años para recuperar la inversión"); ax.set_title("Plazo de retorno según el precio de la luz")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(FIG / "04_solar_retorno.png"); plt.show()"""),

    md("""## 3. Si antes cambio a una tarifa fija
Si primero me cambio a una tarifa fija más barata (recomendación del notebook 03), cada kWh que dejo de comprar vale menos, y la placa rinde menos dinero. Lo calculo para no contar dos veces el mismo ahorro."""),
    code("""con_fija, _ = a.solar(curva, precio_fija, {"Con tarifa fija a 0,14 €/kWh": 1.0})
print(con_fija[["instalacion", "ahorro_eur_anio", "retorno_anios", "van_eur", "tir_pct"]].to_string(index=False))"""),

    md("""## Conclusiones (caso real)
1. **Un kit de balcón de 800 W al sur produciría unos 900 kWh/año.** Aprovecharía en el momento menos de la mitad (unos 410 kWh), porque en días laborables el consumo es bajo a mediodía. Cubriría cerca del 23 % de mi consumo.
2. **Con la tarifa actual se recupera en unos 5–6 años.** Si antes me cambio a una tarifa fija más barata, el plazo pasa a unos 8–9 años: sigue siendo rentable en 20 años, pero con menos margen.
3. **Al oeste rinde algo menos en total, pero produce por la tarde, cuando estoy en casa.** Por eso se aprovecha un porcentaje mayor de lo que produce.
4. **El tejado hipotético produce casi tres veces más, pero desperdicia tres cuartas partes** (solo autoconsume un 26 %) con mi patrón de consumo. Para que compensara habría que consumir más a mediodía o cobrar mejor los excedentes.
5. **Antes de comprar nada:**
   - Pedir permiso al casero y a la comunidad.
   - Confirmar que el balcón da al sur o al oeste y no tiene sombras.
   - Pedir 2 presupuestos reales.
   - Comunicar la instalación como exige la normativa de autoconsumo.

   Los costes de este notebook son orientativos.

*Estas conclusiones describen el caso real. En el repositorio público los notebooks se ejecutan con datos sintéticos, así que las cifras de arriba no coinciden con ellas.*"""),
]

nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
salida = Path(__file__).with_name("04_autoconsumo.ipynb")
nbf.write(nb, salida)
print("Escrito", salida)
