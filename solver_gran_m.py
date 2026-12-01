import copy
from fractions import Fraction
from modelo_pl import EstandarizadorModelo, TerminoM, formatear_numero, parsear_numero


class GranM:
    """
    Resuelve modelos de PL por el método de la Gran M devolviendo datos estructurados,
    justificaciones por iteración, holguras/excesos finales y análisis de sensibilidad.
    """

    def __init__(self, tipo_obj, coef_z, restricciones, permitir_negativos=False):
        self.tipo_obj = tipo_obj
        self.permitir_negativos = permitir_negativos
        self.estandarizador = EstandarizadorModelo(
            tipo_obj, coef_z, restricciones, permitir_negativos
        )

    def _evaluar_tablero(
        self, num_iter, fila_0_coefs, fila_0_rhs, filas_rest, vars_basicas, usar_bland=False
    ):
        nombres_vars = self.estandarizador.nombres_vars
        total_vars = len(nombres_vars)

        col_pivote = None
        mejor_clave = (-Fraction(1), -Fraction(1))

        for j in range(total_vars):
            termino = fila_0_coefs[j]
            es_candidata = (
                termino.es_positivo()
                if self.tipo_obj == "MAXIMIZAR"
                else termino.es_negativo()
            )
            if es_candidata:
                if usar_bland:
                    col_pivote = j
                    break
                clave = termino.clave_magnitud()
                if clave > mejor_clave:
                    mejor_clave = clave
                    col_pivote = j

        var_entrante = nombres_vars[col_pivote] if col_pivote is not None else None

        if var_entrante is not None:
            regla_txt = (
                " (regla de Bland por desempate/degeneración)" if usar_bland else ""
            )
            if self.tipo_obj == "MAXIMIZAR":
                just_entrante = (
                    f"Entra {var_entrante} porque en MAXIMIZAR tiene el coeficiente positivo más favorable "
                    f"en la fila (0) ({fila_0_coefs[col_pivote].formatear(True)}){regla_txt}."
                )
            else:
                just_entrante = (
                    f"Entra {var_entrante} porque en MINIMIZAR tiene el coeficiente negativo más favorable "
                    f"en la fila (0) ({fila_0_coefs[col_pivote].formatear(True)}){regla_txt}."
                )
        else:
            just_entrante = (
                "No entra ninguna variable: se cumple el criterio de optimalidad en la fila (0)."
            )

        razones = []
        fila_pivote = None
        menor_razon = None
        empate_razon = False
        filas_empatadas = []

        for i, r in enumerate(filas_rest):
            if col_pivote is None:
                razones.append(None)
            else:
                piv_val = r["coefs"][col_pivote]
                if piv_val > 0:
                    razon = r["b"] / piv_val
                    razones.append(razon)
                    if menor_razon is None or razon < menor_razon:
                        menor_razon = razon
                        fila_pivote = i
                        empate_razon = False
                        filas_empatadas = [i]
                    elif razon == menor_razon:
                        empate_razon = True
                        filas_empatadas.append(i)
                else:
                    razones.append(None)

        var_saliente = vars_basicas[fila_pivote] if fila_pivote is not None else None
        elemento_pivote = (
            filas_rest[fila_pivote]["coefs"][col_pivote]
            if (fila_pivote is not None and col_pivote is not None)
            else None
        )

        if col_pivote is None:
            just_saliente = "No sale ninguna variable: solución óptima alcanzada."
        elif fila_pivote is None:
            just_saliente = (
                f"No hay variable saliente: todos los coeficientes de {var_entrante} en las "
                f"restricciones son <= 0 (problema no acotado)."
            )
        else:
            just_saliente = (
                f"Sale {var_saliente} (Ec. ({fila_pivote+1})) por prueba de razón mínima positiva "
                f"({formatear_numero(menor_razon, True)}), preservando la factibilidad."
            )
            if empate_razon:
                empatadas_txt = ", ".join(
                    [f"Ec. ({idx+1}) [{vars_basicas[idx]}]" for idx in filas_empatadas]
                )
                just_saliente += f" Empate en razón mínima en {empatadas_txt} (posible degeneración)."

        return {
            "iteracion": num_iter,
            "nombres_vars": list(nombres_vars),
            "fila_0_coefs": copy.deepcopy(fila_0_coefs),
            "fila_0_rhs": copy.deepcopy(fila_0_rhs),
            "filas_restricciones": copy.deepcopy(filas_rest),
            "vars_basicas": list(vars_basicas),
            "col_pivote": col_pivote,
            "var_entrante": var_entrante,
            "justificacion_entrante": just_entrante,
            "razones": razones,
            "fila_pivote": fila_pivote,
            "var_saliente": var_saliente,
            "justificacion_saliente": just_saliente,
            "elemento_pivote": elemento_pivote,
            "menor_razon": menor_razon,
            "empate_razon": empate_razon,
            "operaciones_pivote": [],
        }

    def _aplicar_pivoteo(
        self, fila_0_coefs, fila_0_rhs, filas_rest, vars_basicas, fila_piv, col_piv
    ):
        nombres_vars = self.estandarizador.nombres_vars
        total_vars = len(nombres_vars)

        f0_c = copy.deepcopy(fila_0_coefs)
        f0_rhs = copy.deepcopy(fila_0_rhs)
        f_rest = copy.deepcopy(filas_rest)
        v_bas = list(vars_basicas)
        operaciones = []

        pivote = f_rest[fila_piv]["coefs"][col_piv]

        for j in range(total_vars):
            f_rest[fila_piv]["coefs"][j] /= pivote
        f_rest[fila_piv]["b"] /= pivote
        v_bas[fila_piv] = nombres_vars[col_piv]

        operaciones.append(
            {
                "tipo": "normalizar",
                "fila_destino": fila_piv + 1,
                "pivote": pivote,
                "texto_base": f"Ec. ({fila_piv+1}) ← Ec. ({fila_piv+1}) / (",
                "texto_fin": ")",
                "nota": "Normalizar fila pivote",
            }
        )

        for i in range(len(f_rest)):
            if i != fila_piv:
                factor = f_rest[i]["coefs"][col_piv]
                if factor != 0:
                    for j in range(total_vars):
                        f_rest[i]["coefs"][j] -= factor * f_rest[fila_piv]["coefs"][j]
                    f_rest[i]["b"] -= factor * f_rest[fila_piv]["b"]
                    operaciones.append(
                        {
                            "tipo": "eliminar_fila",
                            "fila_destino": i + 1,
                            "fila_pivote": fila_piv + 1,
                            "factor": factor,
                        }
                    )

        factor_0 = f0_c[col_piv]
        if not factor_0.es_cero():
            for j in range(total_vars):
                f0_c[j] = f0_c[j] - (factor_0 * f_rest[fila_piv]["coefs"][j])
            f0_rhs = f0_rhs - (factor_0 * f_rest[fila_piv]["b"])
            operaciones.append(
                {
                    "tipo": "eliminar_fila_0",
                    "fila_pivote": fila_piv + 1,
                    "factor_m": factor_0,
                }
            )

        return f0_c, f0_rhs, f_rest, v_bas, operaciones

    def _extraer_solucion(self, fila_0_rhs, filas_rest, vars_basicas):
        valores_columnas = {nombre: Fraction(0) for nombre in self.estandarizador.nombres_vars}
        for i, vb in enumerate(vars_basicas):
            valores_columnas[vb] = filas_rest[i]["b"]

        solucion_x = self.estandarizador.reconstruir_variables_decision(valores_columnas)
        valor_z = -fila_0_rhs.const

        holguras_excesos = []
        for r_norm in self.estandarizador.restricciones_normalizadas:
            idx_orig = r_norm["indice_orig"]
            lhs_orig = sum(
                parsear_numero(r_norm["coefs_orig"][j]) * solucion_x[f"X{j+1}"]
                for j in range(self.estandarizador.n_vars_orig)
            )
            b_orig = r_norm["b_orig"]
            signo_orig = r_norm["signo_orig"]

            if signo_orig == "<=":
                holgura = b_orig - lhs_orig
                holguras_excesos.append(
                    {
                        "restriccion": f"R{idx_orig+1}",
                        "tipo": "Holgura",
                        "valor": holgura,
                        "lhs": lhs_orig,
                        "rhs": b_orig,
                        "signo": signo_orig,
                    }
                )
            elif signo_orig == ">=":
                exceso = lhs_orig - b_orig
                holguras_excesos.append(
                    {
                        "restriccion": f"R{idx_orig+1}",
                        "tipo": "Exceso",
                        "valor": exceso,
                        "lhs": lhs_orig,
                        "rhs": b_orig,
                        "signo": signo_orig,
                    }
                )
            else:
                holguras_excesos.append(
                    {
                        "restriccion": f"R{idx_orig+1}",
                        "tipo": "Igualdad (=)",
                        "valor": lhs_orig - b_orig,
                        "lhs": lhs_orig,
                        "rhs": b_orig,
                        "signo": signo_orig,
                    }
                )

        return valor_z, solucion_x, holguras_excesos

    def _columna_sensibilidad_rhs(self, i):
        """
        Retorna (col_idx, signo_col) en el tablero final cuya evolución representa
        un incremento unitario en el lado derecho normalizado de la restricción i.
        """
        nombres_vars = self.estandarizador.nombres_vars
        mapeo = self.estandarizador.mapeo_restricciones[i]
        tipo_mapeo = mapeo.get("tipo")
        var_mapeo = mapeo.get("var")

        if tipo_mapeo == "Holgura" and var_mapeo in nombres_vars:
            return nombres_vars.index(var_mapeo), Fraction(1)

        if tipo_mapeo == "Exceso" and var_mapeo in nombres_vars:
            # En la forma estándar, la restricción tiene -e_k + a_k = b_norm,
            # por lo que aumentar b_norm equivale a disminuir e_k en 1 (-col_exceso).
            return nombres_vars.index(var_mapeo), Fraction(-1)

        # Para restricciones de igualdad (=) se usa su variable artificial inicial
        vb_ini = self.estandarizador.vars_basicas[i]
        if vb_ini in nombres_vars:
            return nombres_vars.index(vb_ini), Fraction(1)

        return None, Fraction(1)

    def _calcular_sensibilidad(self, tablero_final, valores_columnas):
        """
        Calcula precios sombra, costos reducidos y rangos de c_j y b_i a partir
        del tablero óptimo final.
        """
        nombres_vars = self.estandarizador.nombres_vars
        filas_rest = tablero_final["filas_restricciones"]
        vars_basicas = tablero_final["vars_basicas"]
        fila_0_coefs = tablero_final["fila_0_coefs"]
        m = len(filas_rest)

        costos_reducidos = []
        set_basicas = set(vars_basicas)
        for j, nombre in enumerate(nombres_vars):
            if nombre.startswith("a"):
                continue
            es_basica = nombre in set_basicas
            f0_term = fila_0_coefs[j]
            if f0_term.m != 0:
                cr = f0_term
            else:
                cr = TerminoM(
                    -f0_term.const if self.tipo_obj == "MAXIMIZAR" else f0_term.const, 0
                )

            costos_reducidos.append(
                {
                    "variable": nombre,
                    "es_basica": es_basica,
                    "valor_actual": valores_columnas[nombre],
                    "costo_reducido": cr,
                    "interpretacion": (
                        "Variable básica (costo reducido 0 en la base actual)."
                        if es_basica
                        else "No básica: indica el cambio marginal en Z al forzar su entrada."
                    ),
                }
            )

        precios_sombra = []
        rangos_rhs = []

        for i, r_norm in enumerate(self.estandarizador.restricciones_normalizadas):
            col_aux_i, signo_col = self._columna_sensibilidad_rhs(i)

            precio_sombra_norm = Fraction(0)
            if col_aux_i is not None:
                c0 = fila_0_coefs[col_aux_i]
                # En ambos sentidos la fila (0) guarda c_j - z_j, y para la columna auxiliar
                # c_j - z_j = -y_i: el precio sombra es el negativo de esa entrada.
                base_val = -c0.const
                precio_sombra_norm = base_val * signo_col

            precio_sombra_orig = (
                -precio_sombra_norm if r_norm["flip_signo"] else precio_sombra_norm
            )

            precios_sombra.append(
                {
                    "restriccion": r_norm["nombre"],
                    "signo_orig": r_norm["signo_orig"],
                    "b_orig": r_norm["b_orig"],
                    "precio_sombra": precio_sombra_orig,
                    "interpretacion": (
                        f"Cambio estimado en Z por cada unidad adicional en el LD de {r_norm['nombre']} "
                        f"(dentro del rango factible)."
                    ),
                }
            )

            min_delta = None
            max_delta = None
            if col_aux_i is not None:
                for k in range(m):
                    alpha_k = filas_rest[k]["coefs"][col_aux_i] * signo_col
                    b_k = filas_rest[k]["b"]
                    if alpha_k > 0:
                        cota_inf = -b_k / alpha_k
                        min_delta = cota_inf if min_delta is None else max(min_delta, cota_inf)
                    elif alpha_k < 0:
                        cota_sup = -b_k / alpha_k
                        max_delta = cota_sup if max_delta is None else min(max_delta, cota_sup)

            b_norm_actual = r_norm["b_norm"]
            if r_norm["flip_signo"]:
                lim_inf_norm = (b_norm_actual + min_delta) if min_delta is not None else None
                lim_sup_norm = (b_norm_actual + max_delta) if max_delta is not None else None
                lim_inf = -lim_sup_norm if lim_sup_norm is not None else None
                lim_sup = -lim_inf_norm if lim_inf_norm is not None else None
            else:
                lim_inf = (b_norm_actual + min_delta) if min_delta is not None else None
                lim_sup = (b_norm_actual + max_delta) if max_delta is not None else None

            rangos_rhs.append(
                {
                    "restriccion": r_norm["nombre"],
                    "valor_actual": r_norm["b_orig"],
                    "minimo": lim_inf,
                    "maximo": lim_sup,
                }
            )

        rangos_coef_z = []
        for j in range(self.estandarizador.n_vars_orig):
            var_name = f"X{j+1}"
            c_actual = self.estandarizador.coef_z_orig[j]

            if self.permitir_negativos:
                rangos_coef_z.append(
                    {
                        "variable": var_name,
                        "valor_actual": c_actual,
                        "minimo": None,
                        "maximo": None,
                        "nota": "Variable irrestricta en signo: rango no acotado/no calculado en forma simple.",
                    }
                )
                continue

            col_j = nombres_vars.index(var_name)
            if var_name in set_basicas:
                fila_idx = vars_basicas.index(var_name)
                min_delta_c = None
                max_delta_c = None
                for k, nom_k in enumerate(nombres_vars):
                    if nom_k not in set_basicas and not nom_k.startswith("a"):
                        coef_rk = filas_rest[fila_idx]["coefs"][k]
                        f0_k = fila_0_coefs[k]
                        if f0_k.m != 0 or coef_rk == 0:
                            continue
                        if self.tipo_obj == "MAXIMIZAR":
                            # f0_k.const <= 0; f0_k - delta_c * coef_rk <= 0  <=>  delta_c * coef_rk >= f0_k
                            cota = f0_k.const / coef_rk
                            if coef_rk > 0:
                                min_delta_c = cota if min_delta_c is None else max(min_delta_c, cota)
                            else:
                                max_delta_c = cota if max_delta_c is None else min(max_delta_c, cota)
                        else:
                            # f0_k.const >= 0; f0_k - delta_c * coef_rk >= 0  <=>  delta_c * coef_rk <= f0_k
                            cota = f0_k.const / coef_rk
                            if coef_rk > 0:
                                max_delta_c = cota if max_delta_c is None else min(max_delta_c, cota)
                            else:
                                min_delta_c = cota if min_delta_c is None else max(min_delta_c, cota)

                lim_inf_c = (c_actual + min_delta_c) if min_delta_c is not None else None
                lim_sup_c = (c_actual + max_delta_c) if max_delta_c is not None else None
                rangos_coef_z.append(
                    {
                        "variable": var_name,
                        "valor_actual": c_actual,
                        "minimo": lim_inf_c,
                        "maximo": lim_sup_c,
                        "nota": "Variable básica: conserva optimalidad de la base actual en este rango.",
                    }
                )
            else:
                f0_j = fila_0_coefs[col_j]
                if f0_j.m != 0:
                    rangos_coef_z.append(
                        {
                            "variable": var_name,
                            "valor_actual": c_actual,
                            "minimo": None,
                            "maximo": None,
                            "nota": "Afectada por penalización M.",
                        }
                    )
                elif self.tipo_obj == "MAXIMIZAR":
                    # f0_j.const <= 0; nuevo f0_j = f0_j.const + delta_c <= 0  <=>  delta_c <= -f0_j.const
                    lim_sup_c = c_actual - f0_j.const
                    rangos_coef_z.append(
                        {
                            "variable": var_name,
                            "valor_actual": c_actual,
                            "minimo": None,
                            "maximo": lim_sup_c,
                            "nota": "No básica: conserva base óptima mientras no supere el límite superior.",
                        }
                    )
                else:
                    # f0_j.const >= 0; nuevo f0_j = f0_j.const + delta_c >= 0  <=>  delta_c >= -f0_j.const
                    lim_inf_c = c_actual - f0_j.const
                    rangos_coef_z.append(
                        {
                            "variable": var_name,
                            "valor_actual": c_actual,
                            "minimo": lim_inf_c,
                            "maximo": None,
                            "nota": "No básica: conserva base óptima mientras no baje del límite inferior.",
                        }
                    )

        return {
            "precios_sombra": precios_sombra,
            "costos_reducidos": costos_reducidos,
            "rangos_coef_z": rangos_coef_z,
            "rangos_rhs": rangos_rhs,
        }

    def _analizar_tablero_final(self, tablero_final, estado, mensaje_estado, es_degenerado):
        """
        A partir del tablero final (fila (0) = c_j - z_j y filas B^-1·A | B^-1·b) determina
        factibilidad, solución, óptimos múltiples, degeneración y sensibilidad.
        Separado de resolver() para que cada parte del método se pueda explicar por aparte.
        """
        nombres_vars = self.estandarizador.nombres_vars
        es_multiple = False
        vars_alternativas = []
        solucion_alternativa = None
        valor_z = None
        solucion_x = {}
        holguras_excesos = []
        sensibilidad = None

        if estado == "OPTIMO":
            artificiales_positivas = [
                vb
                for i, vb in enumerate(tablero_final["vars_basicas"])
                if vb.startswith("a") and tablero_final["filas_restricciones"][i]["b"] > 0
            ]

            if artificiales_positivas:
                estado = "INFACTIBLE"
                mensaje_estado = (
                    f"Problema INFACTIBLE: no existe solución factible que cumpla todas las "
                    f"restricciones (artificiales positivas en la base: {', '.join(artificiales_positivas)})."
                )
            else:
                valor_z, solucion_x, holguras_excesos = self._extraer_solucion(
                    tablero_final["fila_0_rhs"],
                    tablero_final["filas_restricciones"],
                    tablero_final["vars_basicas"],
                )

                if any(r["b"] == 0 for r in tablero_final["filas_restricciones"]):
                    es_degenerado = True

                set_basicas = set(tablero_final["vars_basicas"])
                for j, nombre in enumerate(nombres_vars):
                    if nombre not in set_basicas and not nombre.startswith("a"):
                        if tablero_final["fila_0_coefs"][j].es_cero():
                            vars_alternativas.append(nombre)

                if vars_alternativas:
                    es_multiple = True
                    col_alt = nombres_vars.index(vars_alternativas[0])
                    fila_alt, menor_r_alt = None, None
                    for i, r in enumerate(tablero_final["filas_restricciones"]):
                        piv_alt = r["coefs"][col_alt]
                        if piv_alt > 0:
                            raz_alt = r["b"] / piv_alt
                            if menor_r_alt is None or raz_alt < menor_r_alt:
                                menor_r_alt = raz_alt
                                fila_alt = i
                    if fila_alt is not None:
                        _, f0_rhs_alt, f_rest_alt, v_bas_alt, _ = self._aplicar_pivoteo(
                            tablero_final["fila_0_coefs"],
                            tablero_final["fila_0_rhs"],
                            tablero_final["filas_restricciones"],
                            tablero_final["vars_basicas"],
                            fila_alt,
                            col_alt,
                        )
                        _, sol_x_alt, _ = self._extraer_solucion(
                            f0_rhs_alt, f_rest_alt, v_bas_alt
                        )
                        solucion_alternativa = sol_x_alt

                valores_cols = {nombre: Fraction(0) for nombre in nombres_vars}
                for i, vb in enumerate(tablero_final["vars_basicas"]):
                    valores_cols[vb] = tablero_final["filas_restricciones"][i]["b"]

                sensibilidad = self._calcular_sensibilidad(tablero_final, valores_cols)
                mensaje_estado = "Solución óptima alcanzada correctamente."

        return {
            "estado": estado,
            "mensaje_estado": mensaje_estado,
            "es_degenerado": es_degenerado,
            "es_multiple": es_multiple,
            "vars_alternativas": vars_alternativas,
            "solucion_alternativa": solucion_alternativa,
            "valor_z": valor_z,
            "solucion_x": solucion_x,
            "holguras_excesos": holguras_excesos,
            "sensibilidad": sensibilidad,
        }

    def _es_factible(self):
        """Fase I: minimiza solo la penalización de artificiales (c = 0)."""
        n = self.estandarizador.n_vars_orig
        aux = GranM(
            "MINIMIZAR",
            [Fraction(0)] * n,
            self.estandarizador.restricciones_orig,
            self.permitir_negativos,
        )
        return aux.resolver()["estado"] == "OPTIMO"

    def resolver(self, max_iteraciones=None):
        info_estandar = self.estandarizador.construir()
        nombres_vars = self.estandarizador.nombres_vars
        total_vars = len(nombres_vars)
        signo_penalizacion = Fraction(1) if self.tipo_obj == "MINIMIZAR" else Fraction(-1)

        fila_0_coefs = [TerminoM(c, 0) for c in self.estandarizador.coef_z_expandido]
        for a in range(1, self.estandarizador.n_artificiales + 1):
            col_a = nombres_vars.index(f"a{a}")
            fila_0_coefs[col_a] = TerminoM(0, signo_penalizacion)
        fila_0_rhs = TerminoM(0, 0)

        operaciones_eliminacion = []
        for idx_fila, vb in enumerate(self.estandarizador.vars_basicas):
            if vb.startswith("a"):
                mult_m = -signo_penalizacion
                fila_r = self.estandarizador.filas_restricciones[idx_fila]
                for j in range(total_vars):
                    fila_0_coefs[j] = fila_0_coefs[j] + TerminoM(0, mult_m * fila_r["coefs"][j])
                fila_0_rhs = fila_0_rhs + TerminoM(0, mult_m * fila_r["b"])

                operaciones_eliminacion.append(
                    {
                        "fila_origen": idx_fila + 1,
                        "var_artificial": vb,
                        "mult_m": mult_m,
                    }
                )

        filas_actuales = copy.deepcopy(self.estandarizador.filas_restricciones)
        vars_basicas_actuales = list(self.estandarizador.vars_basicas)

        iteraciones = []
        estado = "OPTIMO"
        mensaje_estado = ""
        es_degenerado = False
        es_multiple = False
        vars_alternativas = []
        solucion_alternativa = None

        if max_iteraciones is None:
            # Límite holgado proporcional al tamaño (el simplex suele usar ~2-3·m iteraciones).
            max_iteraciones = max(200, 10 * (total_vars + len(self.estandarizador.filas_restricciones)))
        terminado = False

        for k in range(max_iteraciones):
            usar_bland = es_degenerado or any(r["b"] == 0 for r in filas_actuales)
            tablero = self._evaluar_tablero(
                k,
                fila_0_coefs,
                fila_0_rhs,
                filas_actuales,
                vars_basicas_actuales,
                usar_bland=usar_bland,
            )
            if tablero["empate_razon"]:
                es_degenerado = True

            if tablero["col_pivote"] is None:
                iteraciones.append(tablero)
                terminado = True
                break

            if tablero["fila_pivote"] is None:
                artificiales_pos = [
                    vb
                    for i, vb in enumerate(vars_basicas_actuales)
                    if vb.startswith("a") and filas_actuales[i]["b"] > 0
                ]
                if artificiales_pos and not self._es_factible():
                    # Hay un rayo, pero la región factible es vacía: el problema es infactible.
                    estado = "INFACTIBLE"
                    mensaje_estado = (
                        f"Problema INFACTIBLE: al detectar un rayo aún quedaban artificiales positivas "
                        f"({', '.join(artificiales_pos)}) y la fase de factibilidad confirma que no existe "
                        f"solución que cumpla todas las restricciones."
                    )
                    iteraciones.append(tablero)
                    terminado = True
                    break
                estado = "NO_ACOTADO"
                mensaje_estado = (
                    f"Problema NO ACOTADO: la variable {tablero['var_entrante']} puede crecer "
                    f"indefinidamente sin violar restricciones ni acotar Z."
                )
                iteraciones.append(tablero)
                terminado = True
                break

            fila_0_coefs, fila_0_rhs, filas_actuales, vars_basicas_actuales, ops = (
                self._aplicar_pivoteo(
                    fila_0_coefs,
                    fila_0_rhs,
                    filas_actuales,
                    vars_basicas_actuales,
                    tablero["fila_pivote"],
                    tablero["col_pivote"],
                )
            )
            tablero["operaciones_pivote"] = ops
            iteraciones.append(tablero)

        if not terminado:
            estado = "LIMITE_ITERACIONES"
            mensaje_estado = (
                f"Se alcanzó el límite de {max_iteraciones} iteraciones sin llegar al óptimo. "
                f"Revise el modelo (posible ciclado) o aumente el límite."
            )

        analisis = self._analizar_tablero_final(
            iteraciones[-1], estado, mensaje_estado, es_degenerado
        )
        return {
            "metodo": "Gran M",
            "info_estandar": info_estandar,
            "operaciones_eliminacion": operaciones_eliminacion,
            "iteraciones": iteraciones,
            **analisis,
        }
