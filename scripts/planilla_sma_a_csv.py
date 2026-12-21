#!/usr/bin/env python3
"""
Convierte planillas "FormatoSMA_Agua superficial" (Excel que el titular entrega a la SMA)
al mismo formato largo de mediciones.csv, y exporta los puntos con coordenadas.

Uso:
    pip install pandas openpyxl pyproj
    python planilla_sma_a_csv.py planilla1.xlsx [planilla2.xlsx ...] --salida planilla

Genera:
    planilla_mediciones.csv   una fila por medicion (fechas dd-mm-aaaa HH:MM, como mediciones.csv)
    planilla_puntos.csv       puntos con UTM (huso 19 S, WGS84) y latitud/longitud
"""
import argparse
import re
import warnings
from pathlib import Path

import pandas as pd
from pyproj import Transformer

warnings.filterwarnings("ignore")

RE_COD = re.compile(r"\(([^)]+)\)")
RE_FRAC = re.compile(r"^(.*?)\s+(Total|Disuelto|Disuelta)$", re.I)
# Puntos nuevos del 17-12 que la planilla no trae con codigo. Verificados contra los informes PDF
# (mismo valor de manganeso total: 1,46 mg/L en San Enrique y 0,0069 mg/L en Valenzuela).
ALIAS_CODIGO = {
    "Aguas arriba planta San Enrique": "9-268",
    "Quebrada Valenzuela antes Estero San Francisco": "9-13",
}
UTM19S = {19: Transformer.from_crs("EPSG:32719", "EPSG:4326", always_xy=True)}


def parametro_y_fraccion(nombre: str):
    nombre = nombre.strip()
    if nombre.lower().startswith("oxígeno disuelto"):      # "Disuelto" aqui no es una fraccion
        return "Oxígeno disuelto", ""
    if nombre == "Potencial de Hidrógeno":
        return "pH", ""
    m = RE_FRAC.match(nombre)
    return (m.group(1), m.group(2).lower().replace("disuelta", "disuelto")) if m else (nombre, "")


def leer(xlsx: Path):
    pts = pd.read_excel(xlsx, sheet_name="PuntosMonitoreo")
    dat = pd.read_excel(xlsx, sheet_name="DatosMonitoreo").dropna(how="all", axis=1)
    dat = dat.dropna(subset=["PuntoMonitoreo", "Parametro"])
    pts["archivo"] = xlsx.name
    dat["archivo"] = xlsx.name
    return pts, dat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx", nargs="+", type=Path)
    ap.add_argument("--salida", default="planilla")
    a = ap.parse_args()

    puntos, datos = [], []
    for f in a.xlsx:
        p, d = leer(f)
        puntos.append(p)
        datos.append(d)
    puntos = pd.concat(puntos, ignore_index=True)
    datos = pd.concat(datos, ignore_index=True)

    # codigo del punto (ej. "9-12") sale de la columna Observaciones de PuntosMonitoreo
    puntos["codigo_punto"] = puntos["Observaciones"].astype(str).str.extract(RE_COD, expand=False)
    cod_por_nombre = (puntos.dropna(subset=["codigo_punto"])
                      .drop_duplicates("PuntoMonitoreo").set_index("PuntoMonitoreo")["codigo_punto"].to_dict())
    cod_por_nombre.update(ALIAS_CODIGO)

    pf = datos["Parametro"].map(parametro_y_fraccion)
    out = pd.DataFrame({
        "archivo": datos["archivo"],
        "codigo_punto": datos["PuntoMonitoreo"].map(cod_por_nombre).fillna(""),
        "punto_muestreo": datos["PuntoMonitoreo"],
        "fecha_muestreo": pd.to_datetime(datos["Fecha"], errors="coerce").dt.strftime("%d-%m-%Y %H:%M"),
        "parametro": [x[0] for x in pf],
        "fraccion": [x[1] for x in pf],
        "valor": datos["Valor"],
        "unidad": datos["UnidadMedida"],
        "bajo_limite": datos["ValorTipo"].map({"Menor a": "si", "Igual": "no", "Mayor a": "mayor"}).fillna(""),
        "tipo_muestra": datos["TipoMuestra"],
        "grupo": datos["Grupo"],
        "id_etfa_analisis": datos["IdETFAAnalisis"],
        "observaciones": datos["Observaciones"],
    })
    out.to_csv(f"{a.salida}_mediciones.csv", index=False, encoding="utf-8-sig")

    # Puntos con coordenadas (si un punto aparece en varias planillas con coordenadas distintas, se conservan ambas)
    puntos = puntos.drop_duplicates(["PuntoMonitoreo", "CoordenadaUTMEste", "CoordenadaUTMNorte"]).copy()
    lon_lat = [UTM19S[int(h)].transform(e, n) for e, n, h in
               zip(puntos["CoordenadaUTMEste"], puntos["CoordenadaUTMNorte"], puntos["Huso"])]
    puntos["lon"] = [round(x[0], 6) for x in lon_lat]
    puntos["lat"] = [round(x[1], 6) for x in lon_lat]
    sin_coord = sorted(set(datos["PuntoMonitoreo"]) - set(puntos["PuntoMonitoreo"]))
    puntos = puntos.rename(columns={"PuntoMonitoreo": "punto_muestreo", "CoordenadaUTMEste": "utm_este",
                                    "CoordenadaUTMNorte": "utm_norte", "Huso": "huso"})
    puntos[["codigo_punto", "punto_muestreo", "utm_este", "utm_norte", "huso", "lat", "lon", "archivo"]] \
        .to_csv(f"{a.salida}_puntos.csv", index=False, encoding="utf-8-sig")

    print(f"{len(out)} mediciones, {puntos['punto_muestreo'].nunique()} puntos con coordenadas")
    print("Puntos con datos pero SIN coordenadas:", sin_coord or "ninguno")


if __name__ == "__main__":
    main()
