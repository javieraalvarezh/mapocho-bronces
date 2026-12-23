# Derrames de Los Bronces en el río Mapocho: panel de calidad del agua

Panel interactivo con las concentraciones de manganeso, cobre, hierro, arsénico, cadmio, molibdeno y pH medidas en el Estero San Francisco y el río Mapocho entre el 9 de enero y el 22 de diciembre de 2026, comparadas con la NCh 1333 (riego) y la NCh 409 (agua potable).

**Proyecto personal e independiente. No es un sitio oficial.**

## Qué hay en el repositorio

```
index.html                    el panel (Plotly + Leaflet, sin servidor)
data/mediciones.csv           mediciones que lee el panel
data/puntos.csv               puntos de muestreo: UTM de origen (este, norte, huso, datum) y lat/lon calculadas
data/eventos.csv              eventos clave de la crisis (fecha, evento, fuentes), dibujados sobre el gráfico
scripts/extraer_informes.py   PDF de laboratorio -> CSV
scripts/planilla_sma_a_csv.py planilla Excel del titular -> CSV (+ coordenadas UTM -> lat/lon)
scripts/construir_datos_panel.py  une ambas fuentes y genera data/mediciones.csv
```

## Origen de los datos

- **Informes PDF de laboratorio** (laboratorio CEA, para Anglo American Sur), adjuntos a la ficha de la medida provisional MP-016-2026 en SNIFA: https://snifa.sma.gob.cl/MedidaProvisional/Ficha/536 . Cubren muestras del 3 al 22 de diciembre, salvo los días 7, 8 y 14 y las segundas muestras del 3 al 5 de diciembre, que solo están en la planilla.
- **Planilla Excel** `FormatoSMA_Agua superficial2026_complementaria.xlsx`, que el titular entregó a la SMA (adjunta al informe del 17 de diciembre en la misma ficha). Se usa para todo lo anterior al 6 de diciembre (desde el 9 de enero) y para los días 7, 8 y 14. En el panel esos valores se marcan con un cuadrado, porque no se pudo contrastar con el informe PDF.
- Cuando ambas fuentes coinciden (mismo punto, parámetro, día y valor), se usa el PDF y no se duplica la fila. La columna `fuente` de `mediciones.csv` indica `pdf` o `planilla`.

Los PDF no se incluyen en este repositorio: las declaraciones juradas de los informes ETFA contienen datos personales. Cada informe se identifica por su número en la columna `referencia`, para buscarlo en SNIFA.

## Cómo actualizar los datos

Requisitos: Python 3.10+ y `pip install pdfplumber pandas openpyxl pyproj`.

```bash
mkdir salida

# 1. PDF de laboratorio (todos en una carpeta, o en subcarpetas)
python scripts/extraer_informes.py informes/ --salida salida/mediciones_pdf.csv

# 2. Planilla Excel del titular
python scripts/planilla_sma_a_csv.py planilla.xlsx --salida salida/planilla

# 3. Unir y generar el archivo del panel
python scripts/construir_datos_panel.py salida/mediciones_pdf.csv salida/planilla_mediciones.csv data/mediciones.csv --desde 2026-01-01
```

Revisa `salida/mediciones_pdf_revision.csv`: debe quedar vacío. Si no, hay informes con datos ilegibles o duplicados con valores distintos. El script se detiene si una carpeta de entrada no existe o no tiene informes.

## Cómo leer los valores

- La **norma de riego (NCh 1333)** es la referencia principal. La **NCh 409** es para agua potable ya tratada y se muestra solo como referencia visual.
- Los valores "menor a" (bajo el límite de cuantificación) se dibujan con relleno vacío.
- Si un punto tuvo varias muestras el mismo día, el mapa muestra la de mayor valor (en pH, la más baja) con contorno punteado. El gráfico y la tabla muestran todas.

## Limitaciones conocidas

- Los puntos 9-268 y 9-13 no tienen coordenadas en la fuente, y el punto SF-VTO (9-12) tiene dos coordenadas distintas a unos 450 m entre sí. Se usa la del archivo complementario.
- Las horas de los informes dicen "UTC-04:00 Santiago" aunque en diciembre Santiago está en UTC-3. Se muestran como las imprime el laboratorio.
- Los límites de cada parámetro se tomaron de las normas citadas; compruébalos con el texto oficial vigente antes de usarlos para una decisión.
- No incluye muestreos de otras instituciones aguas abajo.

## Puntos y coordenadas

Los nombres, siglas y coordenadas de los 15 puntos salen de la Tabla 2 de la RCA N° 3159/2007 (considerando 8.3.1), reproducida en el reporte diario MUT N° 16 de la Res. Ex. SMA N° 3291/2026 (17-12-2026). Las coordenadas están en UTM (este, norte), huso 19, hemisferio sur, datum WGS 84, según ese mismo reporte. `data/puntos.csv` las conserva tal como vienen y agrega la latitud y longitud que usa el mapa, calculadas con EPSG:32719 (WGS84 / UTM 19S).

La planilla complementaria de la SMA da para SF-VTO una coordenada distinta (a unos 470 m); se usa la del reporte oficial, que coincide con la planilla del 17 de diciembre. Los puntos 9-13 y 9-268 no traen coordenadas en las planillas, solo en el reporte.

## Licencias

El código se publica bajo licencia MIT (`LICENSE`). Los datos y textos, bajo CC BY 4.0 (`LICENSE-datos.md`).

## Período que muestra el gráfico

La vista inicial parte el 23 de noviembre (crisis). El selector "Período" permite ver todo 2026 o solo el tramo anterior al 23 de noviembre. Hasta el 2 de diciembre todos los valores vienen de la planilla Excel del titular. Muchos de ellos ya superan los límites de riego (por ejemplo, el manganeso total en los 5 puntos con serie), y el panel lo informa tal como viene en la planilla, sin interpretar la causa.

## Actualizar con informes nuevos
Ver [GUIA_ACTUALIZAR.md](GUIA_ACTUALIZAR.md): un solo comando revisa los PDF nuevos, levanta alertas y agrega solo las filas nuevas.
