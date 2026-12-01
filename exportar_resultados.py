"""
Exportación de resultados a otros formatos (además del PDF paso a paso):

- CSV  : un archivo con secciones (resumen, variables, restricciones, sensibilidad, iteraciones).
- Excel: un libro .xlsx con una hoja por sección (requiere openpyxl).
- JSON : modelo + resultados, útil para procesarlos con otro programa.
- PNG  : imagen del método gráfico (solo n = 2), en vistas.py.

Todas las salidas parten de tablas_resultado(), así el contenido es el mismo en cada formato.
"""

import csv
import json
from fractions import Fraction

from modelo_pl import TerminoM, formatear_numero


def _celda(v, usar_frac):
    if v is None:
        return ""
    if isinstance(v, TerminoM):
        return v.formatear(usar_frac)
    if isinstance(v, Fraction):
        return formatear_numero(v, usar_frac)
    return v


def tablas_resultado(mod, res):
    """Devuelve una lista de (nombre, encabezados, filas) con valores sin formatear."""
    tablas = []
    resumen = [
        ("Método", res["metodo"]),
        ("Objetivo", mod["tipo_objetivo"]),
        ("Variables (n)", mod["n_vars"]),
        ("Restricciones (m)", mod["m_cons"]),
        ("Estado", res["estado"]),
        ("Mensaje", res["mensaje_estado"]),
        ("Z óptimo", res["valor_z"]),
        ("Iteraciones", len(res["iteraciones"])),
        ("Degenerado", "Sí" if res.get("es_degenerado") else "No"),
        ("Óptimos múltiples", "Sí" if res.get("es_multiple") else "No"),
    ]
    tablas.append(("Resumen", ["Campo", "Valor"], resumen))

    if res["solucion_x"]:
        filas = [[k, v] for k, v in res["solucion_x"].items()]
        if res.get("solucion_alternativa"):
            encabezados = ["Variable", "Valor", "Valor (óptimo alternativo)"]
            filas = [[k, v, res["solucion_alternativa"].get(k)] for k, v in res["solucion_x"].items()]
        else:
            encabezados = ["Variable", "Valor"]
        tablas.append(("Variables", encabezados, filas))

    if res.get("holguras_excesos"):
        filas = [
            [h["restriccion"], h["lhs"], h["signo"], h["rhs"], h["tipo"], h["valor"]]
            for h in res["holguras_excesos"]
        ]
        tablas.append(
            ("Restricciones", ["Restricción", "Lado izquierdo", "Signo", "Lado derecho", "Tipo", "Holgura/Exceso"], filas)
        )

    sens = res.get("sensibilidad")
    if sens:
        filas = [
            [ps["restriccion"], ps["signo_orig"], ps["b_orig"], ps["precio_sombra"], rb["minimo"], rb["maximo"]]
            for ps, rb in zip(sens["precios_sombra"], sens["rangos_rhs"])
        ]
        tablas.append(
            ("Sensibilidad b_i", ["Restricción", "Signo", "b actual", "Precio sombra", "b mínimo (vacío = -inf)", "b máximo (vacío = +inf)"], filas)
        )
        rangos_c = {rc["variable"]: rc for rc in sens["rangos_coef_z"]}
        filas = []
        for cr in sens["costos_reducidos"]:
            rc = rangos_c.get(cr["variable"], {})
            filas.append(
                [
                    cr["variable"],
                    "Básica" if cr["es_basica"] else "No básica",
                    cr["valor_actual"],
                    cr["costo_reducido"],
                    rc.get("valor_actual"),
                    rc.get("minimo"),
                    rc.get("maximo"),
                ]
            )
        tablas.append(
            ("Sensibilidad c_j", ["Variable", "Estado", "Valor", "Costo reducido", "c actual", "c mínimo (vacío = -inf)", "c máximo (vacío = +inf)"], filas)
        )

    filas = []
    for it in res["iteraciones"]:
        z = it["z"] if "z" in it else TerminoM(0, 0) - it["fila_0_rhs"]
        base = it["base"] if "base" in it else it["vars_basicas"]
        filas.append(
            [it["iteracion"], ", ".join(base), it["var_entrante"] or "(óptimo)", it["var_saliente"] or "-", it.get("elemento_pivote"), z]
        )
    tablas.append(("Iteraciones", ["Iteración", "Base", "Entra", "Sale", "Pivote", "Z"], filas))
    return tablas


def exportar_csv(ruta, mod, res, usar_frac=True):
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: Excel abre bien las tildes
        escritor = csv.writer(f, delimiter=";")
        for nombre, encabezados, filas in tablas_resultado(mod, res):
            escritor.writerow([f"## {nombre}"])
            escritor.writerow(encabezados)
            for fila in filas:
                escritor.writerow([_celda(v, usar_frac) for v in fila])
            escritor.writerow([])


def excel_disponible():
    try:
        import openpyxl  # noqa: F401
        return True
    except ImportError:
        return False


def exportar_excel(ruta, mod, res, usar_frac=True):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    libro = Workbook()
    libro.remove(libro.active)
    formato_frac = "# ?/?" if usar_frac else "0.####"
    for nombre, encabezados, filas in tablas_resultado(mod, res):
        hoja = libro.create_sheet(nombre[:31])
        hoja.append(encabezados)
        for celda in hoja[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="1F77B4")
        for fila in filas:
            valores = []
            for v in fila:
                if isinstance(v, Fraction):
                    valores.append(int(v) if v.denominator == 1 else float(v))
                else:
                    valores.append(_celda(v, usar_frac))
            hoja.append(valores)
            for celda, v in zip(hoja[hoja.max_row], fila):
                if isinstance(v, Fraction) and v.denominator != 1:
                    celda.number_format = formato_frac
        for columna in hoja.columns:
            largo = max(len(str(c.value)) if c.value is not None else 0 for c in columna)
            hoja.column_dimensions[columna[0].column_letter].width = min(largo + 2, 60)
    libro.save(ruta)


def exportar_json_resultados(ruta, mod, res, usar_frac=True):
    from modelo_pl import generar_json_modelo

    salida = {
        "modelo": json.loads(generar_json_modelo(mod)),
        "resultados": {
            nombre: [dict(zip(encabezados, [_celda(v, usar_frac) for v in fila])) for fila in filas]
            for nombre, encabezados, filas in tablas_resultado(mod, res)
        },
    }
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(salida, f, indent=2, ensure_ascii=False)
