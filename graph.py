import matplotlib.pyplot as plt
import numpy as np


def _limpiar_cero(val, tol=1e-9):
    return 0.0 if abs(val) < tol else float(val)


def _evaluar_punto(px1, px2, restricciones, permitir_negativos):
    if not permitir_negativos and (px1 < -1e-6 or px2 < -1e-6):
        return False
    for r in restricciones:
        a1, a2, b = float(r["coefs"][0]), float(r["coefs"][1]), float(r["b"])
        val_lh = a1 * px1 + a2 * px2
        signo = r["signo"]
        if signo == "<=" and val_lh > b + 1e-6:
            return False
        if signo == ">=" and val_lh < b - 1e-6:
            return False
        if signo == "=" and abs(val_lh - b) > 1e-6:
            return False
    return True


def generar_grafico_2d(
    tipo_obj,
    coef_z,
    restricciones,
    permitir_negativos=False,
    estado_solver="OPTIMO",
    es_multiple=False,
):
    """
    Genera una figura Matplotlib con el gráfico 2D del problema de PL:
    - Región factible sombreada
    - Rectas de restricción rotuladas
    - Vértices factibles con su valor de Z
    - Recta de isoutilidad / isocosto en el óptimo
    - Indicadores claros para regiones vacías (infactibles), no acotadas o múltiples
    """
    fig, ax = plt.subplots(figsize=(7.6, 5.4))
    c1, c2 = float(coef_z[0]), float(coef_z[1])

    rect_proc = [
        (float(r["coefs"][0]), float(r["coefs"][1]), float(r["b"]), r["signo"])
        for r in restricciones
    ]

    rectas = [(a1, a2, b, s) for a1, a2, b, s in rect_proc]
    if not permitir_negativos:
        rectas.append((1.0, 0.0, 0.0, ">="))
        rectas.append((0.0, 1.0, 0.0, ">="))

    puntos_interseccion = []
    for i in range(len(rectas)):
        for j in range(i + 1, len(rectas)):
            a11, a12, b1, _ = rectas[i]
            a21, a22, b2, _ = rectas[j]
            det = a11 * a22 - a12 * a21
            if abs(det) > 1e-9:
                x1_int = (b1 * a22 - a12 * b2) / det
                x2_int = (a11 * b2 - b1 * a21) / det
                puntos_interseccion.append((x1_int, x2_int))

    vertices_factibles = []
    for px1, px2 in puntos_interseccion:
        if _evaluar_punto(px1, px2, restricciones, permitir_negativos):
            if not any(
                abs(px1 - v[0]) < 1e-4 and abs(px2 - v[1]) < 1e-4
                for v in vertices_factibles
            ):
                vx = _limpiar_cero(px1)
                vy = _limpiar_cero(px2)
                z_val = _limpiar_cero(c1 * vx + c2 * vy)
                vertices_factibles.append((vx, vy, z_val))

    if vertices_factibles:
        base_x1 = [v[0] for v in vertices_factibles]
        base_x2 = [v[1] for v in vertices_factibles]
        ref_x1 = max(max(abs(x) for x in base_x1), 5.0)
        ref_x2 = max(max(abs(y) for y in base_x2), 5.0)

        for a1, a2, b, _ in rect_proc:
            if abs(a1) > 1e-7:
                corte_x1 = b / a1
                if permitir_negativos or corte_x1 >= 0:
                    if abs(corte_x1) <= ref_x1 * 1.6:
                        base_x1.append(corte_x1)
            if abs(a2) > 1e-7:
                corte_x2 = b / a2
                if permitir_negativos or corte_x2 >= 0:
                    if abs(corte_x2) <= ref_x2 * 1.6:
                        base_x2.append(corte_x2)

        max_x1 = max(max(base_x1, default=5.0), 5.0) * 1.15
        max_x2 = max(max(base_x2, default=5.0), 5.0) * 1.15
        min_x1 = min(min(base_x1, default=0.0), 0.0) - (
            abs(max_x1) * 0.12 if permitir_negativos else 0.5
        )
        min_x2 = min(min(base_x2, default=0.0), 0.0) - (
            abs(max_x2) * 0.12 if permitir_negativos else 0.5
        )
    elif puntos_interseccion:
        x1_vals = [p[0] for p in puntos_interseccion if abs(p[0]) < 1e4]
        x2_vals = [p[1] for p in puntos_interseccion if abs(p[1]) < 1e4]
        max_x1 = max(max(x1_vals, default=10.0), 5.0) * 1.2
        max_x2 = max(max(x2_vals, default=10.0), 5.0) * 1.2
        min_x1 = min(min(x1_vals, default=0.0), 0.0) - 1.0
        min_x2 = min(min(x2_vals, default=0.0), 0.0) - 1.0
    else:
        min_x1, max_x1 = -1.0, 10.0
        min_x2, max_x2 = -1.0, 10.0

    grid_x1 = np.linspace(min_x1, max_x1, 400)
    grid_x2 = np.linspace(min_x2, max_x2, 400)
    X1_mesh, X2_mesh = np.meshgrid(grid_x1, grid_x2)

    region_mask = np.ones(X1_mesh.shape, dtype=bool)
    if not permitir_negativos:
        region_mask &= (X1_mesh >= -1e-6) & (X2_mesh >= -1e-6)

    for a1, a2, b, signo in rect_proc:
        lh = a1 * X1_mesh + a2 * X2_mesh
        if signo == "<=":
            region_mask &= lh <= b + 1e-5
        elif signo == ">=":
            region_mask &= lh >= b - 1e-5
        elif signo == "=":
            tol = max((max_x1 - min_x1) * 0.004, 1e-3)
            region_mask &= np.abs(lh - b) <= tol

    ax.imshow(
        region_mask,
        extent=(min_x1, max_x1, min_x2, max_x2),
        origin="lower",
        cmap="Blues",
        alpha=0.28,
    )

    colores = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#17becf"]
    for i, (a1, a2, b, signo) in enumerate(rect_proc):
        color = colores[i % len(colores)]
        etiqueta = f"R{i+1}: {a1:g}X1 + {a2:g}X2 {signo} {b:g}"
        if abs(a2) > 1e-7:
            x1_line = np.array([min_x1, max_x1])
            x2_line = (b - a1 * x1_line) / a2
            ax.plot(x1_line, x2_line, label=etiqueta, color=color, linewidth=2)
        elif abs(a1) > 1e-7:
            ax.axvline(x=b / a1, label=etiqueta, color=color, linewidth=2)

    es_no_acotado = estado_solver == "NO_ACOTADO"

    if estado_solver == "INFACTIBLE" or not vertices_factibles:
        ax.text(
            0.5,
            0.5,
            "Región factible vacía: el problema es INFACTIBLE",
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=11,
            color="#b21f2d",
            weight="bold",
            bbox=dict(boxstyle="round,pad=0.4", fc="#fff5f5", ec="#b21f2d"),
            zorder=8,
        )
    else:
        if tipo_obj == "MAXIMIZAR":
            vertices_factibles.sort(key=lambda item: item[2], reverse=True)
        else:
            vertices_factibles.sort(key=lambda item: item[2])

        cx = sum(v[0] for v in vertices_factibles) / len(vertices_factibles)
        cy = sum(v[1] for v in vertices_factibles) / len(vertices_factibles)

        for vx1, vx2, vz in vertices_factibles:
            dx = 10 if vx1 >= cx else -68
            dy = 10 if vx2 >= cy else -24
            ax.scatter(vx1, vx2, color="black", s=42, zorder=5)
            ax.annotate(
                f"({vx1:.2f}, {vx2:.2f})\nZ={vz:.2f}",
                (vx1, vx2),
                textcoords="offset points",
                xytext=(dx, dy),
                ha="left",
                fontsize=8,
                bbox=dict(
                    boxstyle="round,pad=0.2", fc="#fff3cd", ec="#856404", alpha=0.88
                ),
            )

        if not es_no_acotado:
            opt_x1, opt_x2, opt_z = vertices_factibles[0]
            ax.scatter(
                opt_x1,
                opt_x2,
                color="gold",
                edgecolor="black",
                s=140,
                zorder=6,
                label=f"Óptimo ({opt_x1:.2f}, {opt_x2:.2f})",
            )

            if es_multiple:
                max_z = vertices_factibles[0][2]
                optimos_iguales = [
                    (v[0], v[1]) for v in vertices_factibles if abs(v[2] - max_z) < 1e-5
                ]
                optimos_iguales.sort(key=lambda pt: (pt[0], pt[1]))
                if len(optimos_iguales) >= 2:
                    p1, p2 = optimos_iguales[0], optimos_iguales[-1]
                    ax.plot(
                        [p1[0], p2[0]],
                        [p1[1], p2[1]],
                        color="#1e7e34",
                        linewidth=3.5,
                        zorder=7,
                        label="Segmento de óptimos múltiples",
                    )

            if abs(c2) > 1e-7:
                x1_iso = np.array([min_x1, max_x1])
                x2_iso = (opt_z - c1 * x1_iso) / c2
                ax.plot(
                    x1_iso,
                    x2_iso,
                    "r--",
                    linewidth=2.2,
                    label=f"F.O. óptima (Z*={opt_z:.2f})",
                )
            elif abs(c1) > 1e-7:
                ax.axvline(
                    x=opt_z / c1,
                    color="r",
                    linestyle="--",
                    linewidth=2.2,
                    label=f"F.O. óptima (Z*={opt_z:.2f})",
                )
        else:
            ax.text(
                0.5,
                0.92,
                "Región NO ACOTADA: la función objetivo puede crecer/decrecer sin límite",
                transform=ax.transAxes,
                ha="center",
                va="top",
                fontsize=9.5,
                color="#856404",
                weight="bold",
                bbox=dict(boxstyle="round,pad=0.35", fc="#fff3cd", ec="#856404"),
                zorder=8,
            )

    ax.set_xlim(min_x1, max_x1)
    ax.set_ylim(min_x2, max_x2)
    ax.set_xlabel("X1", fontsize=10, fontweight="bold")
    ax.set_ylabel("X2", fontsize=10, fontweight="bold")
    ax.set_title("Método Gráfico - Región Factible", fontsize=12, fontweight="bold")
    ax.axhline(0, color="black", linewidth=1)
    ax.axvline(0, color="black", linewidth=1)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(loc="best", fontsize=8)
    fig.subplots_adjust(left=0.10, right=0.97, top=0.90, bottom=0.12)
    return fig
