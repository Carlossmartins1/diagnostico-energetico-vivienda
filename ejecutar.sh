#!/usr/bin/env bash
# Ejecuta todo el diagnóstico de principio a fin.
#
#   ./ejecutar.sh real        → datos reales (data/real_local). Nada de lo que genera se sube a GitHub.
#   ./ejecutar.sh sintetico   → datos de ejemplo (data/sintetico). Es lo que se publica en GitHub.
#
# Requisitos: entorno .venv con requirements.txt instalado y Google Chrome (para el PDF).
# Los precios de REE se descargan aparte con src/precios_esios.py (necesita ESIOS_API_TOKEN).
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
MODO="${1:-real}"
NOTEBOOKS="01_factura_y_potencia 02_perfil_consumo 03_tarifas 04_autoconsumo"

case "$MODO" in
  real)
    export DIAG_DATOS=real_local
    if ls data/real_local/facturas_luz/*.pdf >/dev/null 2>&1; then $PY src/extraer_facturas.py; fi
    SALIDA=informe/notebooks_real
    ;;
  sintetico)
    export DIAG_DATOS=sintetico
    $PY src/generar_sintetico.py
    SALIDA=notebooks
    ;;
  *) echo "Uso: ./ejecutar.sh real|sintetico"; exit 1 ;;
esac

mkdir -p "$SALIDA"
for n in $NOTEBOOKS; do
  $PY notebooks/crear_${n:0:2}.py >/dev/null
  # Los notebooks del repositorio se ejecutan con datos sintéticos; los reales se guardan aparte
  .venv/bin/jupyter nbconvert --to notebook --execute notebooks/$n.ipynb --output-dir "$SALIDA" --log-level ERROR
  .venv/bin/jupyter nbconvert --to html "$SALIDA/$n.ipynb" --output-dir "$SALIDA" --log-level ERROR
done
$PY src/informe.py
$PY src/exportar_powerbi.py
echo "Hecho ($MODO). Cuadro de mando: .venv/bin/streamlit run app/streamlit_app.py"
