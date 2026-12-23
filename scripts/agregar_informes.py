#!/usr/bin/env python3
"""Agrega al panel los resultados de informes de laboratorio nuevos (PDF), SIN tocar lo ya incorporado.

Uso (desde la carpeta del proyecto, mapocho-bronces):

    # 1) Revision (no modifica nada): extrae, compara con data/mediciones.csv y escribe las alertas
    python scripts/agregar_informes.py "C:\\ruta\\01_SF\\21122026_Anexo_2_Calidad Agua Superficial SF"

    # 2) Cuando las alertas esten revisadas: agrega solo las filas nuevas
    python scripts/agregar_informes.py "C:\\ruta\\01_SF\\21122026_..." --aplicar

Se pueden dar varias carpetas a la vez. Requiere: pip install pdfplumber pandas

Que hace:
  - Lee los PDF "Informe de An*" con extraer_informes.py (mismo codigo de siempre).
  - Clasifica cada medicion: NUEVA, YA ESTA (identica) o CONFLICTO (misma muestra con otro valor).
  - Levanta alertas: puntos sin coordenadas, unidades raras, informes incompletos, saltos
    grandes respecto de la ultima medicion, muestras de la planilla que coinciden con un PDF, etc.
  - Con --aplicar: guarda una copia de seguridad de mediciones.csv y AGREGA solo las filas NUEVAS.
    Nunca modifica ni borra filas existentes; los conflictos quedan solo en el informe de alertas.
Los resultados quedan en la carpeta revision_nuevos/ (CSV de filas nuevas, alertas y observaciones).
"""
import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
COLS = ["codigo_punto", "fecha_hora_muestreo", "parametro", "fraccion", "valor", "unidad",
        "bajo_limite", "lq", "fuente", "tipo_servicio", "referencia"]
CLAVE = ["codigo_punto", "fecha_hora_muestreo", "parametro", "fraccion"]
FACTOR_SALTO = 5          # alerta si el valor cambia mas de 5 veces (sube o baja) vs la ultima medicion
PARAMETROS_ESPERADOS = 8  # As, Cd, Cu, Fe, Mn disuelto, Mn total, Mo, pH


def num(x):
    return format(Decimal(str(x)), "f") if str(x).strip() else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("carpetas", nargs="*", type=Path, help="carpetas con los PDF nuevos")
    ap.add_argument("--datos", type=Path, default=Path("data/mediciones.csv"))
    ap.add_argument("--puntos", type=Path, default=Path("data/puntos.csv"))
    ap.add_argument("--salida", type=Path, default=Path("revision_nuevos"))
    ap.add_argument("--csv-extraido", type=Path, help="usar un CSV ya extraido en vez de leer PDF (pruebas)")
    ap.add_argument("--aplicar", action="store_true", help="agregar las filas nuevas a --datos")
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)

    # 1) Extraccion
    if a.csv_extraido:
        ext_csv = a.csv_extraido
    else:
        if not a.carpetas:
            sys.exit("ERROR: indica al menos una carpeta con PDF (o --csv-extraido).")
        ext_csv = a.salida / "extraido.csv"
        r = subprocess.run([sys.executable, str(AQUI / "extraer_informes.py"), *map(str, a.carpetas),
                            "--salida", str(ext_csv)])
        if r.returncode:
            sys.exit("ERROR: fallo la extraccion de los PDF (ver mensaje arriba).")
    ext = pd.read_csv(ext_csv, dtype=str, encoding="utf-8-sig").fillna("")
    obs_path = ext_csv.with_name(ext_csv.stem + "_revision.csv")
    obs = pd.read_csv(obs_path, dtype=str, encoding="utf-8-sig").fillna("") if obs_path.exists() else pd.DataFrame()

    nuevo = pd.DataFrame({
        "codigo_punto": ext.codigo_punto, "fecha_hora_muestreo": ext.fecha_hora_muestreo,
        "parametro": ext.parametro, "fraccion": ext.fraccion, "valor": ext.valor.map(num),
        "unidad": ext.unidad, "bajo_limite": ext.bajo_limite, "lq": ext.lq.map(num),
        "fuente": "pdf", "tipo_servicio": ext.tipo_servicio, "referencia": ext.informe})
    nuevo["v"] = nuevo.valor.astype(float)

    hist = pd.read_csv(a.datos, dtype=str, encoding="utf-8").fillna("")
    hist["v"] = hist.valor.astype(float)
    hist["dia"] = hist.fecha_hora_muestreo.str[:10]
    nuevo["dia"] = nuevo.fecha_hora_muestreo.str[:10]

    alertas = []

    def alerta(tipo, detalle, fila=None):
        alertas.append({"tipo": tipo, "punto": "" if fila is None else fila.codigo_punto,
                        "fecha_hora": "" if fila is None else fila.fecha_hora_muestreo,
                        "parametro": "" if fila is None else f"{fila.parametro} {fila.fraccion}".strip(),
                        "detalle": detalle})

    # 2) Clasificar contra lo que ya esta
    h = hist.set_index(CLAVE).sort_index()
    estado = []
    for r in nuevo.itertuples():
        k = (r.codigo_punto, r.fecha_hora_muestreo, r.parametro, r.fraccion)
        if k in h.index:
            ya = h.loc[[k]]
            if (ya.v == r.v).any():
                estado.append("YA ESTA")
            else:
                estado.append("CONFLICTO")
                alerta("CONFLICTO", f"ya existe con valor {ya.valor.iloc[0]} ({ya.fuente.iloc[0]}); nuevo {r.valor}. No se toca.", r)
        else:
            estado.append("NUEVA")
    nuevo["estado"] = estado

    refs_hist = set(hist.referencia)
    for ref in sorted(set(nuevo.referencia) & refs_hist):
        alerta("INFORME REPETIDO", f"el informe {ref} ya figura en el panel")

    nv = nuevo[nuevo.estado == "NUEVA"].copy()

    # 3) Alertas sobre las filas nuevas
    puntos = (pd.read_csv(a.puntos, dtype=str, encoding="utf-8").fillna("") if a.puntos.exists()
              else pd.DataFrame(columns=["codigo", "lat"]))
    con_coord = set(puntos[puntos.lat != ""].codigo)
    conocidos = set(puntos.codigo)
    for cod in sorted(set(nv.codigo_punto)):
        f = nv[nv.codigo_punto == cod].iloc[0]
        if cod not in conocidos:
            alerta("PUNTO NUEVO", f"{cod} no esta en puntos.csv: agregarlo (sin coordenadas no se dibuja en el mapa)", f)
        elif cod not in con_coord:
            alerta("SIN COORDENADAS", f"{cod} esta en puntos.csv pero sin coordenadas", f)
    for r in nv.itertuples():
        if r.unidad not in ("mg/L", "UpH"):
            alerta("UNIDAD", f"unidad inusual: {r.unidad}", r)
    por_inf = nv.groupby(["referencia", "codigo_punto", "fecha_hora_muestreo"]).size()
    for (ref, cod, ts), n in por_inf.items():
        if n != PARAMETROS_ESPERADOS:
            alerta("INFORME INCOMPLETO", f"informe {ref}, {cod} {ts}: {n} parametros en vez de {PARAMETROS_ESPERADOS}")
    hist_ord = hist.sort_values("fecha_hora_muestreo")
    for r in nv.itertuples():
        prev = hist_ord[(hist_ord.codigo_punto == r.codigo_punto) & (hist_ord.parametro == r.parametro)
                        & (hist_ord.fraccion == r.fraccion) & (hist_ord.fecha_hora_muestreo < r.fecha_hora_muestreo)]
        if prev.empty:
            continue
        p = prev.v.iloc[-1]
        antes = f"{prev.valor.iloc[-1]} ({prev.fecha_hora_muestreo.iloc[-1]})"
        if r.parametro == "pH":
            if abs(r.v - p) >= 1.5:
                alerta("SALTO pH", f"{antes} -> {r.valor}", r)
        elif p > 0 and r.v > 0 and (r.v / p >= FACTOR_SALTO or r.v / p <= 1 / FACTOR_SALTO):
            alerta("SALTO", f"{antes} -> {r.valor} (x{r.v / p:.2g})", r)
    pl = hist[hist.fuente == "planilla"]
    pk = set(zip(pl.codigo_punto, pl.dia, pl.parametro, pl.fraccion, pl.v))
    for r in nv.itertuples():
        if (r.codigo_punto, r.dia, r.parametro, r.fraccion, r.v) in pk:
            alerta("COINCIDE CON PLANILLA", "mismo punto/dia/valor que una fila de la planilla (otra hora o fuente); decidir si se reemplaza", r)
    n_cen = int((nv.bajo_limite == "si").sum())
    if n_cen:
        alerta("INFO", f"{n_cen} valores bajo el limite de cuantificacion (se dibujan huecos)")
    if len(obs):
        alerta("EXTRACCION", f"{len(obs)} observaciones en {obs_path.name}: revisar a mano")

    # 4) Salidas
    nv[COLS].to_csv(a.salida / "filas_nuevas.csv", index=False, encoding="utf-8")
    al = pd.DataFrame(alertas, columns=["tipo", "punto", "fecha_hora", "parametro", "detalle"])
    al.to_csv(a.salida / "alertas.csv", index=False, encoding="utf-8-sig")

    print(f"\nExtraidas: {len(nuevo)} | NUEVAS: {len(nv)} | ya estaban: {(nuevo.estado == 'YA ESTA').sum()} | conflictos: {(nuevo.estado == 'CONFLICTO').sum()}")
    if len(nv):
        print(f"Muestreos nuevos: {nv.fecha_hora_muestreo.min()} a {nv.fecha_hora_muestreo.max()} | puntos: {nv.codigo_punto.nunique()}")
    print(f"Alertas: {len(al)}  ->  {a.salida / 'alertas.csv'}")
    if len(al):
        print(al.groupby("tipo").size().to_string())

    if not a.aplicar:
        print("\n(Solo revision. Nada se modifico. Si todo esta bien, repite el comando con --aplicar)")
        return
    if not len(nv):
        print("\nNo hay filas nuevas que agregar.")
        return
    copia = a.datos.with_name(f"{a.datos.stem}.respaldo_{datetime.now():%Y%m%d_%H%M%S}.csv")
    shutil.copy2(a.datos, copia)
    out = pd.concat([hist[COLS], nv[COLS]]).sort_values(
        ["fecha_hora_muestreo", "codigo_punto", "parametro", "fraccion"], kind="stable")
    out.to_csv(a.datos, index=False, encoding="utf-8")
    print(f"\nAgregadas {len(nv)} filas a {a.datos} (copia de seguridad: {copia.name}). Total: {len(out)} filas.")


if __name__ == "__main__":
    main()
