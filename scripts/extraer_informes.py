#!/usr/bin/env python3
"""
Extrae resultados de informes de laboratorio (formato CEA, publicados en SNIFA/SMA)
y los consolida en un CSV "largo": una fila por medicion.

Uso:
    pip install pdfplumber
    python extraer_informes.py CARPETA [CARPETA ...] --salida mediciones_consolidado.csv

- Recorre cada CARPETA (y sus subcarpetas) y lee solo los PDF cuyo nombre empieza con
  "Informe de An" (los informes de laboratorio). Ignora cartas, balances, fotos y los
  "Informe_IAT..." (informes de actividades en terreno).
- Si el mismo informe aparece en mas de una carpeta, deja una sola fila y lo anota en el
  archivo de revision.
- Genera ademas <salida>_revision.csv (lo que hay que mirar a mano) y <salida>_puntos.csv.
"""
import argparse
import csv
import re
from decimal import Decimal
from pathlib import Path

import pdfplumber

DT = r"\d{2}-\d{2}-\d{4} \d{2}:\d{2}"
PREFIJO_INFORME = "Informe de An"   # nombre de archivo de los informes de laboratorio
PARAMETROS_ESPERADOS = 8            # As, Cd, Cu, Fe, Mn disuelto, Mn total, Mo, pH

# Fila de resultado: <nombre> [<] valor unidad LD LQ [metodologia...] fecha_analisis fecha_fin
RE_FILA = re.compile(
    rf"^(?P<nombre>.+?)\s+(?P<menor><\s*)?(?P<valor>\d[\d.,]*)\s+(?P<unidad>\S+)\s+"
    rf"(?P<ld>-|\d[\d.,]*)\s+(?P<lq>-|\d[\d.,]*)\s+(?P<resto>.*?)"
    rf"(?P<f1>{DT})\s+(?P<f2>{DT})\s*$"
)
RE_FRACCION = re.compile(r"^(?P<param>.+?)\s+(?P<fraccion>total|disuelto|disuelta|total recuperable)$", re.I)

# La fecha y hora de muestreo va junto al punto y al valor; los metadatos del informe, al final.
COLUMNAS = [
    "codigo_punto", "punto_muestreo", "fecha_muestreo", "hora_muestreo", "fecha_hora_muestreo",
    "parametro", "fraccion", "valor", "unidad", "bajo_limite", "ld", "lq",
    "informe", "tipo_servicio", "num_muestra", "lugar_muestreo",
    "fecha_recepcion", "fecha_analisis", "fecha_fin_analisis", "fecha_publicacion",
    "carpeta", "subcarpeta", "archivo", "pagina",
]


def partir_fecha_hora(s):
    """'06-12-2026 09:48' -> ('06-12-2026', '09:48', '2026-12-06 09:48'). Vacio si no hay dato."""
    m = re.match(r"(\d{2})-(\d{2})-(\d{4}) (\d{2}:\d{2})", s or "")
    if not m:
        return "", "", ""
    d, mes, a, h = m.groups()
    return f"{d}-{mes}-{a}", h, f"{a}-{mes}-{d} {h}"


def num(s):
    """'0,894' -> Decimal('0.894'). Formato CEA: coma decimal. Decimal evita notacion cientifica."""
    if s in (None, "", "-"):
        return None
    s = s.strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return Decimal(s)


def buscar(patron, texto):
    m = re.search(patron, texto, re.M)
    return m.group(1).strip() if m else ""


def procesar_pdf(pdf_path: Path, carpeta: str, subcarpeta: str, filas: list, revision: list):
    with pdfplumber.open(pdf_path) as pdf:
        paginas = [(i + 1, p.extract_text() or "") for i, p in enumerate(pdf.pages)]
    texto = "\n".join(t for _, t in paginas)

    informe = buscar(r"Informe de An[aá]lisis\s+(\S+)", texto)
    muestra = buscar(r"N[ºo°] Muestra:\s*(.+)", texto)
    if not informe or not muestra:
        revision.append((carpeta, pdf_path.name, "", "No se encontro numero de informe o de muestra (formato distinto?)"))
        return
    # "68932-1/2026.0 - (99-113) PLS Afluente ..." -> codigo de muestra y nombre del punto
    num_muestra, _, punto = muestra.partition(" - ")
    m_cod = re.match(r"\(([^)]+)\)\s*(.*)", punto.strip())
    f_mue, h_mue, iso_mue = partir_fecha_hora(buscar(r"Fecha y hora de Muestreo:\s*(" + DT + ")", texto))
    if not f_mue:
        revision.append((carpeta, pdf_path.name, informe, "No se encontro la fecha y hora de muestreo"))
    meta = {
        "carpeta": carpeta,
        "subcarpeta": subcarpeta,
        "informe": informe,
        "tipo_servicio": buscar(r"Tipo de Servicio:\s*(\S+)", texto),
        "fecha_publicacion": buscar(r"Fecha de Publicaci[oó]n:\s*(" + DT + ")", texto),
        "num_muestra": num_muestra.strip(),
        "codigo_punto": m_cod.group(1) if m_cod else "",
        "punto_muestreo": punto.strip(),
        "lugar_muestreo": buscar(r"Lugar de Muestreo:\s*(.+?)(?:\s+C[oó]digo Proyecto:.*)?$", texto),
        "fecha_muestreo": f_mue,
        "hora_muestreo": h_mue,
        "fecha_hora_muestreo": iso_mue,
        "fecha_recepcion": buscar(r"Fecha y hora de Recepci[oó]n:\s*(" + DT + ")", texto),
        "archivo": pdf_path.name,
    }

    n_antes = len(filas)
    for pag, t in paginas:
        for linea in t.splitlines():
            m = RE_FILA.match(linea.strip())
            if not m:
                continue
            nombre = m["nombre"].strip()
            mf = RE_FRACCION.match(nombre)
            parametro, fraccion = (mf["param"], mf["fraccion"].lower()) if mf else (nombre, "")
            filas.append({
                **meta,
                "parametro": parametro,
                "fraccion": fraccion,
                "valor": num(m["valor"]),
                "unidad": m["unidad"],
                "bajo_limite": "si" if m["menor"] else "no",
                "ld": num(m["ld"]),
                "lq": num(m["lq"]),
                "fecha_analisis": m["f1"],
                "fecha_fin_analisis": m["f2"],
                "pagina": pag,
            })
    n = len(filas) - n_antes
    if n == 0:
        revision.append((carpeta, pdf_path.name, informe, "Se leyo el encabezado pero ninguna fila de resultados"))
    elif n != PARAMETROS_ESPERADOS:
        revision.append((carpeta, pdf_path.name, informe, f"Se leyeron {n} parametros (se esperaban {PARAMETROS_ESPERADOS})"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("carpetas", nargs="+", type=Path)
    ap.add_argument("--salida", type=Path, default=Path("mediciones_consolidado.csv"))
    a = ap.parse_args()

    # Falla con un error claro si una carpeta no existe o no tiene informes: rglob() en una ruta
    # inexistente no da error, devuelve vacio, y el CSV saldria incompleto sin avisar.
    for raiz in a.carpetas:
        if not raiz.is_dir():
            raise SystemExit(f"ERROR: la carpeta no existe o no es accesible: {raiz}")
        if not any(p.name.startswith(PREFIJO_INFORME) for p in raiz.rglob("*.pdf")):
            raise SystemExit(f"ERROR: la carpeta no contiene informes de laboratorio ('{PREFIJO_INFORME}*.pdf'): {raiz}")

    filas, revision, n_pdfs = [], [], 0
    for raiz in a.carpetas:
        for pdf in sorted(raiz.rglob("*.pdf")):
            if not pdf.name.startswith(PREFIJO_INFORME):
                continue
            n_pdfs += 1
            sub = str(pdf.parent.relative_to(raiz)).replace("\\", "/")
            try:
                procesar_pdf(pdf, raiz.name, sub, filas, revision)
            except Exception as e:  # un PDF danado no debe detener el resto
                revision.append((raiz.name, pdf.name, "", f"Error al leer: {e}"))

    # Duplicados: el mismo informe puede venir en varias carpetas. Se deja la primera aparicion.
    vistos, unicas = {}, []
    for f in filas:
        clave = (f["informe"], f["parametro"], f["fraccion"])
        if clave in vistos:
            previa = vistos[clave]
            if (previa["valor"], previa["unidad"]) != (f["valor"], f["unidad"]):
                revision.append((f["carpeta"], f["archivo"], f["informe"],
                                 f"DUPLICADO CON VALOR DISTINTO: {f['parametro']} {f['fraccion']} "
                                 f"{previa['valor']} ({previa['carpeta']}) vs {f['valor']}"))
            continue
        vistos[clave] = f
        unicas.append(f)
    n_dup = len(filas) - len(unicas)

    # Controles de calidad por fila
    for f in unicas:
        if f["unidad"] not in ("mg/L", "UpH"):
            revision.append((f["carpeta"], f["archivo"], f["informe"], f"Unidad inusual en {f['parametro']}: {f['unidad']}"))
        if f["bajo_limite"] == "no" and f["lq"] is not None and f["valor"] < f["lq"]:
            revision.append((f["carpeta"], f["archivo"], f["informe"], f"Valor bajo el LQ sin '<': {f['parametro']}"))

    a.salida.parent.mkdir(parents=True, exist_ok=True)
    with open(a.salida, "w", newline="", encoding="utf-8-sig") as fh:  # utf-8-sig: Excel abre bien los acentos
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(unicas)
    with open(a.salida.with_name(a.salida.stem + "_revision.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["carpeta", "archivo", "informe", "observacion"])
        w.writerows(revision)

    # Lista de puntos (para completar a mano la ubicacion real de cada codigo)
    puntos = {}
    for f in unicas:
        e = puntos.setdefault(f["codigo_punto"], {"nombres": set(), "fechas": set()})
        e["nombres"].add(f["punto_muestreo"])
        e["fechas"].add(f["fecha_muestreo"][:10])
    with open(a.salida.with_name(a.salida.stem + "_puntos.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["codigo_punto", "nombres_en_informes", "fechas_muestreo", "ubicacion_real", "tipo_punto"])
        for cod, e in sorted(puntos.items()):
            w.writerow([cod, " | ".join(sorted(e["nombres"])),
                        " | ".join(sorted(e["fechas"], key=lambda d: (d[6:], d[3:5], d[:2]))), "", ""])

    informes = {f["informe"] for f in unicas}
    print(f"{n_pdfs} PDFs de laboratorio leidos, {len(informes)} informes distintos, "
          f"{len(unicas)} mediciones ({n_dup} filas duplicadas descartadas), {len(revision)} puntos a revisar")


if __name__ == "__main__":
    main()
