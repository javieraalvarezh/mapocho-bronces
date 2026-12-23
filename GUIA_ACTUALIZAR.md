# Cómo agregar informes nuevos al panel

Reglas de trabajo: solo se **agregan** filas; lo ya incorporado no se modifica sin decidirlo tú; si algo no
cuadra con los datos previos, el script lo avisa y lo dejas decidir. Los PDF no se suben al repositorio.

## Una sola vez
1. Instala Python 3 (python.org) y, en una terminal: `pip install pdfplumber pandas`
2. Abre una terminal en la carpeta del proyecto (`mapocho-bronces`).

## Cada vez que lleguen informes nuevos
**Paso 1. Revisar (no modifica nada).** Pon entre comillas la carpeta con los PDF nuevos (pueden ser varias, separadas por espacio):

    python scripts/agregar_informes.py "C:\Users\JAVIT\Downloads\Informes_ejemplo\01_SF\21122026_Anexo_2_Calidad Agua Superficial SF"

Lee solo los PDF cuyo nombre empieza con `Informe de An` y compara con `data/mediciones.csv`.
Imprime un resumen (filas nuevas, ya existentes, conflictos) y deja en `revision_nuevos/`:
- `alertas.csv`: lo que hay que mirar antes de seguir (ábrelo con Excel).
- `filas_nuevas.csv`: exactamente lo que se agregaría.
- `extraido.csv` y `extraido_revision.csv`: la extracción completa y sus observaciones.

**Paso 2. Revisar las alertas.**
| Alerta | Qué significa | Qué hacer |
|---|---|---|
| CONFLICTO | Misma muestra, mismo parámetro, valor distinto al ya cargado | No se toca. Compara con el PDF y decide |
| INFORME REPETIDO / "YA ESTA" | El informe ya estaba | Normal si repites una carpeta |
| PUNTO NUEVO / SIN COORDENADAS | Punto que no está (o sin coordenadas) en `data/puntos.csv` | Agrégalo o complétalo; sin coordenadas no sale en el mapa |
| INFORME INCOMPLETO | Menos de 8 parámetros en una muestra | Revisa el PDF a mano |
| UNIDAD | Unidad distinta de mg/L o UpH | Revisa el PDF |
| SALTO / SALTO pH | Cambio de más de 5 veces (o 1,5 unidades de pH) frente a la última medición del punto | Ver si lo explica un evento real (p. ej. un nuevo derrame) o es un error |
| COINCIDE CON PLANILLA | Hay una fila de la planilla del mismo día y valor | Decide si se reemplaza por la del PDF (eso se hace a mano) |
| EXTRACCION | El lector de PDF dejó observaciones | Revisa `extraido_revision.csv` |

**Paso 3. Agregar.** Si todo está bien, repite el comando con `--aplicar` al final. Hace una copia
de seguridad (`data/mediciones.respaldo_FECHA.csv`) y agrega solo las filas nuevas.

**Paso 4. Ajustes manuales (el script no los hace).**
- Puntos nuevos: añade la fila a `data/puntos.csv` (código, sigla, nombre, UTM huso 19 S / WGS 84, lat/lon).
- Eventos: `data/eventos.csv` solo cuando tú decidas agregar uno.
- Textos con la fecha de corte, en `index.html` (busca "20 de diciembre" / "20 dic", 2 lugares) y `README.md` (2 lugares).
  El encabezado "Datos hasta…" y el eje del gráfico se actualizan solos con los datos.

**Paso 5. Probar y publicar.** Abre el panel localmente (`python -m http.server 8000` en la carpeta y entra a
`http://localhost:8000`) y mira el gráfico y el mapa. Luego:

    git add .
    git commit -m "Agrega informes del DD-MM-2026"
    git push

## Si quieres ver cada pieza por separado
- `scripts/extraer_informes.py CARPETA --salida extraido.csv`: solo lee los PDF.
- `scripts/planilla_sma_a_csv.py` y `scripts/construir_datos_panel.py`: se usaron para el tramo inicial desde la
  planilla Excel de la SMA. No hacen falta para agregar PDF nuevos.
