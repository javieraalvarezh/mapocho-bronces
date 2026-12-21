#!/usr/bin/env python3
"""Une los datos de los informes PDF (extraer_informes.py) con los de la planilla
SMA (planilla_sma_a_csv.py) y genera data/mediciones.csv para el panel.

Regla: los informes de laboratorio (PDF) tienen prioridad. Una fila de la planilla se
descarta si ya existe en los PDF el mismo punto, parametro/fraccion, dia y valor, o si es
una copia dentro de la propia planilla (mismo punto, parametro, valor y dia, a menos de
30 minutos). Lo que queda de la planilla se marca con fuente=planilla.

Uso: python construir_datos_panel.py MEDICIONES_PDF.csv PLANILLA_MEDICIONES.csv SALIDA.csv [--desde 2026-11-23]
"""
import argparse
import pandas as pd

PARAMS = [("Manganeso", "total"), ("Manganeso", "disuelto"), ("Cobre", "total"), ("Hierro", "total"),
          ("Arsénico", "total"), ("Cadmio", "total"), ("Molibdeno", "total"), ("pH", "")]
SALIDA_COLS = ["codigo_punto", "fecha_hora_muestreo", "parametro", "fraccion", "valor", "unidad",
               "bajo_limite", "lq", "fuente", "tipo_servicio", "referencia"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf_csv"); ap.add_argument("planilla_csv"); ap.add_argument("salida")
    ap.add_argument("--desde", default="2026-11-23")
    a = ap.parse_args()

    pdf = pd.read_csv(a.pdf_csv, dtype=str, encoding="utf-8-sig").fillna("")
    pdf = pdf.rename(columns={"informe": "referencia"})
    pdf["fuente"] = "pdf"
    pdf = pdf[SALIDA_COLS]

    pl = pd.read_csv(a.planilla_csv, dtype=str, encoding="utf-8-sig").fillna("")
    pl["ts"] = pd.to_datetime(pl.fecha_muestreo, format="%d-%m-%Y %H:%M")
    pl = pl[pl.ts >= a.desde]
    pl["fraccion"] = pl["fraccion"].fillna("")
    ok = pd.Series(False, index=pl.index)
    for par, fr in PARAMS:
        m = (pl.parametro == par) & (pl.fraccion == fr)
        if par == "pH":
            m &= pl.grupo == "Parámetros de Laboratorio"
        ok |= m
    pl = pl[ok].copy()
    pl["fecha_hora_muestreo"] = pl.ts.dt.strftime("%Y-%m-%d %H:%M")
    pl["lq"] = ""
    pl["fuente"] = "planilla"
    pl["tipo_servicio"] = ""
    pl["referencia"] = pl["observaciones"]
    pl["unidad"] = pl["unidad"].str.replace("unidad pH", "UpH").str.strip()
    pl["v"] = pl.valor.astype(float)

    # 1) copias dentro de la planilla
    pl = pl.sort_values(["codigo_punto", "parametro", "fraccion", "ts"])
    keep = []
    last = {}
    for i, r in pl.iterrows():
        k = (r.codigo_punto, r.parametro, r.fraccion, r.v, r.bajo_limite)
        t = last.get(k)
        if t is not None and (r.ts - t).total_seconds() <= 1800:
            keep.append(False)
        else:
            keep.append(True); last[k] = r.ts
    n0 = len(pl); pl = pl[keep]; dup_int = n0 - len(pl)

    # 2) filas que ya estan en los PDF (mismo punto, parametro, dia y valor)
    pdf_k = set((r.codigo_punto, r.parametro, r.fraccion, r.fecha_hora_muestreo[:10], float(r.valor)) for r in pdf.itertuples())
    mask = [(r.codigo_punto, r.parametro, r.fraccion, r.fecha_hora_muestreo[:10], r.v) not in pdf_k for r in pl.itertuples()]
    n1 = len(pl); pl = pl[mask]; dup_pdf = n1 - len(pl)

    out = pd.concat([pdf[pdf.fecha_hora_muestreo >= a.desde], pl[SALIDA_COLS]]).sort_values(
        ["fecha_hora_muestreo", "codigo_punto", "parametro", "fraccion"])
    out.to_csv(a.salida, index=False, encoding="utf-8")
    print(f"PDF: {len(pdf)} filas | planilla usada: {len(pl)} filas "
          f"(copias internas descartadas: {dup_int}; ya presentes en PDF: {dup_pdf})")
    print(f"Salida: {len(out)} filas, {out.fecha_hora_muestreo.min()} a {out.fecha_hora_muestreo.max()}")


if __name__ == "__main__":
    main()
