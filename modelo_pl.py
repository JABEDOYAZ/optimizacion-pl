import json
from fractions import Fraction

# Tamaño máximo del modelo (interfaz y archivos). El solver no tiene límite propio:
# resuelve 80x60 en ~2-3 s; el tope lo pone la usabilidad de la pantalla.
MAX_VARIABLES = 30
MAX_RESTRICCIONES = 30


def parsear_numero(texto):
    """
    Convierte una cadena o número a una Fraction exacta.
    Soporta enteros ('5'), decimales con punto o coma ('0.1', '0,1') y fracciones ('2/5').
    """
    if isinstance(texto, Fraction):
        return texto
    if isinstance(texto, int):
        return Fraction(texto)
    if isinstance(texto, float):
        return Fraction(str(texto))

    limpio = str(texto).strip().replace(",", ".")
    if not limpio:
        raise ValueError("El campo no puede estar vacío.")

    try:
        return Fraction(limpio)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"Valor numérico inválido: '{texto}'") from exc


def formatear_numero(frac, usar_fracciones=True):
    """Formatea un número o Fraction como fracción exacta ('2/5') o decimal legible ('0.4')."""
    if frac is None:
        return "-"
    if not isinstance(frac, Fraction):
        frac = parsear_numero(frac)
    if usar_fracciones or frac.denominator == 1:
        return str(frac)
    val = round(float(frac), 4)
    return f"{val:g}"


class TerminoM:
    """
    Representa un término simbólico de la forma: constante + coef_m * M.
    Permite aritmética exacta en la Fila (0) del método de la Gran M.
    """

    def __init__(self, constante=0, coef_m=0):
        self.const = parsear_numero(constante)
        self.m = parsear_numero(coef_m)

    def __add__(self, otro):
        otro = otro if isinstance(otro, TerminoM) else TerminoM(otro)
        return TerminoM(self.const + otro.const, self.m + otro.m)

    def __sub__(self, otro):
        otro = otro if isinstance(otro, TerminoM) else TerminoM(otro)
        return TerminoM(self.const - otro.const, self.m - otro.m)

    def __mul__(self, escalar):
        esc = parsear_numero(escalar)
        return TerminoM(self.const * esc, self.m * esc)

    def es_cero(self):
        return self.const == 0 and self.m == 0

    def es_positivo(self):
        """Evalúa si el término es > 0 para M suficientemente grande (M -> +inf)."""
        return self.m > 0 if self.m != 0 else self.const > 0

    def es_negativo(self):
        """Evalúa si el término es < 0 para M suficientemente grande (M -> +inf)."""
        return self.m < 0 if self.m != 0 else self.const < 0

    def clave_magnitud(self):
        """Tupla para comparar magnitudes cuando M es muy grande."""
        return (abs(self.m), abs(self.const))

    def formatear(self, usar_fracciones=True):
        """Formatea constante + coef_m * M de forma legible."""
        if self.m == 0:
            return formatear_numero(self.const, usar_fracciones)

        if self.m == 1:
            parte_m = "M"
        elif self.m == -1:
            parte_m = "-M"
        else:
            parte_m = f"{formatear_numero(self.m, usar_fracciones)}M"

        if self.const == 0:
            return parte_m

        signo_c = "+" if self.const > 0 else "-"
        parte_c = formatear_numero(abs(self.const), usar_fracciones)
        return f"{parte_m}{signo_c}{parte_c}"


def validar_funcion_objetivo(coef_z):
    """Verifica que al menos un coeficiente de Z sea distinto de cero y que la lista no esté vacía."""
    if not coef_z:
        return False, "La función objetivo debe tener al menos una variable."
    if all(c == 0 for c in coef_z):
        return (
            False,
            "Modelo mal formulado en la Función Objetivo: todos los coeficientes de Z son 0.",
        )
    return True, ""


def validar_restricciones(restricciones, n_vars):
    """Verifica que las restricciones tengan dimensiones consistentes y no estén vacías."""
    errores = []
    if not restricciones:
        errores.append("Debe ingresar al menos una restricción.")
        return False, errores

    for i, r in enumerate(restricciones):
        coefs = r.get("coefs", [])
        signo = r.get("signo", "")
        if len(coefs) != n_vars:
            errores.append(
                f"Restricción {i+1}: se esperaban {n_vars} coeficientes y se recibieron {len(coefs)}."
            )
            continue
        if signo not in ("<=", ">=", "="):
            errores.append(f"Restricción {i+1}: signo '{signo}' no válido (use <=, >= o =).")
        if all(c == 0 for c in coefs):
            errores.append(f"Restricción {i+1} inválida: todos los coeficientes son cero.")

    return len(errores) == 0, errores


def generar_json_modelo(modelo):
    """Serializa el diccionario del modelo actual a JSON."""
    modelo_serializable = {
        "tipo_objetivo": modelo["tipo_objetivo"],
        "n_vars": modelo["n_vars"],
        "m_cons": modelo["m_cons"],
        "coef_z": [str(c) for c in modelo["coef_z"]],
        "restricciones": [
            {
                "coefs": [str(c) for c in r["coefs"]],
                "signo": r["signo"],
                "b": str(r["b"]),
            }
            for r in modelo["restricciones"]
        ],
        "permitir_negativos": bool(modelo.get("permitir_negativos", False)),
    }
    return json.dumps(modelo_serializable, indent=4, ensure_ascii=False)


def _leer_entero_dimension(valor, nombre_campo):
    if isinstance(valor, bool) or not isinstance(valor, (int, str)):
        raise ValueError(f"'{nombre_campo}' debe ser un número entero válido.")
    if isinstance(valor, str):
        limpio = valor.strip()
        if not limpio:
            raise ValueError(f"'{nombre_campo}' no puede estar vacío.")
        try:
            return int(limpio)
        except ValueError as exc:
            raise ValueError(f"'{nombre_campo}' debe ser un número entero válido.") from exc
    return int(valor)


def cargar_json_modelo(ruta_archivo):
    """Lee, valida y construye un modelo de PL desde un archivo JSON."""
    try:
        with open(ruta_archivo, "r", encoding="utf-8") as f:
            datos = json.load(f)
    except json.JSONDecodeError as exc:
        return False, f"El archivo no tiene un formato JSON válido:\n{exc}"
    except OSError as exc:
        return False, f"No se pudo leer el archivo:\n{exc}"

    if not isinstance(datos, dict):
        return False, "La raíz del archivo JSON debe ser un objeto."

    for clave in ("tipo_objetivo", "coef_z", "restricciones"):
        if clave not in datos:
            return False, f"Falta la clave obligatoria '{clave}' en el archivo JSON."

    tipo_obj = str(datos["tipo_objetivo"]).strip().upper()
    if tipo_obj not in ("MAXIMIZAR", "MINIMIZAR"):
        return False, "La clave 'tipo_objetivo' debe ser 'MAXIMIZAR' o 'MINIMIZAR'."

    if not isinstance(datos["coef_z"], list) or not isinstance(datos["restricciones"], list):
        return False, "'coef_z' y 'restricciones' deben ser listas."

    try:
        n_vars = (
            _leer_entero_dimension(datos["n_vars"], "n_vars")
            if "n_vars" in datos
            else len(datos["coef_z"])
        )
        m_cons = (
            _leer_entero_dimension(datos["m_cons"], "m_cons")
            if "m_cons" in datos
            else len(datos["restricciones"])
        )
    except ValueError as exc:
        return False, str(exc)

    if not (1 <= n_vars <= MAX_VARIABLES):
        return False, f"El número de variables (n={n_vars}) debe estar entre 1 y {MAX_VARIABLES}."
    if not (1 <= m_cons <= MAX_RESTRICCIONES):
        return (
            False,
            f"El número de restricciones (m={m_cons}) debe estar entre 1 y {MAX_RESTRICCIONES}.",
        )
    if len(datos["coef_z"]) != n_vars:
        return (
            False,
            f"La cantidad de coeficientes en 'coef_z' ({len(datos['coef_z'])}) no coincide con n_vars ({n_vars}).",
        )
    if len(datos["restricciones"]) != m_cons:
        return (
            False,
            f"La cantidad de restricciones ({len(datos['restricciones'])}) no coincide con m_cons ({m_cons}).",
        )

    try:
        coef_z = [parsear_numero(c) for c in datos["coef_z"]]
    except ValueError as exc:
        return False, f"Error en 'coef_z': {exc}"

    restricciones_proc = []
    for i, r in enumerate(datos["restricciones"]):
        if not isinstance(r, dict) or not all(k in r for k in ("coefs", "signo", "b")):
            return False, f"La restricción {i+1} debe incluir 'coefs', 'signo' y 'b'."
        if not isinstance(r["coefs"], list):
            return False, f"En la restricción {i+1}, 'coefs' debe ser una lista."
        if len(r["coefs"]) != n_vars:
            return (
                False,
                f"La restricción {i+1} tiene {len(r['coefs'])} coeficientes; se esperaban {n_vars}.",
            )
        if r["signo"] not in ("<=", ">=", "="):
            return False, f"Signo inválido '{r['signo']}' en la restricción {i+1}."
        try:
            coefs_r = [parsear_numero(c) for c in r["coefs"]]
            b_r = parsear_numero(r["b"])
        except ValueError as exc:
            return False, f"Error numérico en la restricción {i+1}: {exc}"
        restricciones_proc.append({"coefs": coefs_r, "signo": r["signo"], "b": b_r})

    valido_z, msg_z = validar_funcion_objetivo(coef_z)
    if not valido_z:
        return False, msg_z

    valido_r, errores_r = validar_restricciones(restricciones_proc, n_vars)
    if not valido_r:
        return False, "\n".join(errores_r)

    return True, {
        "tipo_objetivo": tipo_obj,
        "n_vars": n_vars,
        "m_cons": m_cons,
        "coef_z": coef_z,
        "restricciones": restricciones_proc,
        "permitir_negativos": bool(datos.get("permitir_negativos", False)),
    }


class EstandarizadorModelo:
    """
    Convierte un modelo general de PL a forma aumentada:
    - Normaliza lados derechos negativos (b_i < 0).
    - Desdobla variables irrestrictas en signo (X_j = X_j+ - X_j-).
    - Agrega variables de holgura (s), exceso (e) y artificiales (a).
    """

    def __init__(self, tipo_obj, coef_z, restricciones, permitir_negativos=False):
        self.tipo_obj = tipo_obj
        self.n_vars_orig = len(coef_z)
        self.coef_z_orig = [parsear_numero(c) for c in coef_z]
        self.restricciones_orig = restricciones
        self.permitir_negativos = permitir_negativos

        self.n_holguras = 0
        self.n_excesos = 0
        self.n_artificiales = 0

        self.nombres_vars = []
        self.forma_estandar_str = []
        self.vars_basicas = []
        self.filas_restricciones = []
        self.coef_z_expandido = []
        self.mapeo_restricciones = []
        self.restricciones_normalizadas = []

    def construir(self):
        self.nombres_vars = []
        self.forma_estandar_str = []
        self.vars_basicas = []
        self.filas_restricciones = []
        self.mapeo_restricciones = []
        self.restricciones_normalizadas = []
        self.n_holguras = 0
        self.n_excesos = 0
        self.n_artificiales = 0

        coef_z_decision = []
        for j in range(self.n_vars_orig):
            if not self.permitir_negativos:
                self.nombres_vars.append(f"X{j+1}")
                coef_z_decision.append(self.coef_z_orig[j])
            else:
                self.nombres_vars.extend([f"X{j+1}+", f"X{j+1}-"])
                coef_z_decision.extend([self.coef_z_orig[j], -self.coef_z_orig[j]])

        restricciones_proc = []
        for idx_orig, r in enumerate(self.restricciones_orig):
            coefs_raw = [parsear_numero(c) for c in r["coefs"]]
            signo = r["signo"]
            b = parsear_numero(r["b"])
            flip_signo = False

            if b < 0:
                coefs_raw = [-c for c in coefs_raw]
                b = -b
                flip_signo = True
                if signo == "<=":
                    signo = ">="
                elif signo == ">=":
                    signo = "<="

            self.restricciones_normalizadas.append(
                {
                    "indice_orig": idx_orig,
                    "nombre": f"R{idx_orig+1}",
                    "coefs_orig": [parsear_numero(c) for c in r["coefs"]],
                    "signo_orig": r["signo"],
                    "b_orig": parsear_numero(r["b"]),
                    "signo_norm": signo,
                    "b_norm": b,
                    "flip_signo": flip_signo,
                }
            )

            coefs_exp = []
            for c in coefs_raw:
                if not self.permitir_negativos:
                    coefs_exp.append(c)
                else:
                    coefs_exp.extend([c, -c])

            restricciones_proc.append({"coefs": coefs_exp, "signo": signo, "b": b})

        for r in restricciones_proc:
            if r["signo"] == "<=":
                self.n_holguras += 1
            elif r["signo"] == ">=":
                self.n_excesos += 1
                self.n_artificiales += 1
            elif r["signo"] == "=":
                self.n_artificiales += 1

        for h in range(1, self.n_holguras + 1):
            self.nombres_vars.append(f"s{h}")
        for e in range(1, self.n_excesos + 1):
            self.nombres_vars.append(f"e{e}")
        for a in range(1, self.n_artificiales + 1):
            self.nombres_vars.append(f"a{a}")

        self.coef_z_expandido = coef_z_decision + [Fraction(0)] * (
            self.n_holguras + self.n_excesos + self.n_artificiales
        )

        total_vars = len(self.nombres_vars)
        idx_s, idx_e, idx_a = 1, 1, 1

        for i, r in enumerate(restricciones_proc):
            fila = [Fraction(0)] * total_vars
            for idx, val in enumerate(r["coefs"]):
                fila[idx] = val

            terminos_txt = [
                f"{val}*{self.nombres_vars[idx]}"
                for idx, val in enumerate(r["coefs"])
                if val != 0
            ]
            eq_str = " + ".join(terminos_txt) if terminos_txt else "0"

            if r["signo"] == "<=":
                var_s = f"s{idx_s}"
                fila[self.nombres_vars.index(var_s)] = Fraction(1)
                eq_str += f" + {var_s} = {r['b']}"
                self.vars_basicas.append(var_s)
                self.mapeo_restricciones.append(
                    {"restriccion": f"R{i+1}", "tipo": "Holgura", "var": var_s, "fila": i}
                )
                idx_s += 1
            elif r["signo"] == ">=":
                var_e = f"e{idx_e}"
                var_a = f"a{idx_a}"
                fila[self.nombres_vars.index(var_e)] = Fraction(-1)
                fila[self.nombres_vars.index(var_a)] = Fraction(1)
                eq_str += f" - {var_e} + {var_a} = {r['b']}"
                self.vars_basicas.append(var_a)
                self.mapeo_restricciones.append(
                    {"restriccion": f"R{i+1}", "tipo": "Exceso", "var": var_e, "fila": i}
                )
                idx_e += 1
                idx_a += 1
            elif r["signo"] == "=":
                var_a = f"a{idx_a}"
                fila[self.nombres_vars.index(var_a)] = Fraction(1)
                eq_str += f" + {var_a} = {r['b']}"
                self.vars_basicas.append(var_a)
                self.mapeo_restricciones.append(
                    {"restriccion": f"R{i+1}", "tipo": "Igualdad", "var": None, "fila": i}
                )
                idx_a += 1

            self.forma_estandar_str.append(eq_str)
            self.filas_restricciones.append({"coefs": fila, "b": r["b"]})

        return {
            "nombres_vars": list(self.nombres_vars),
            "forma_estandar": list(self.forma_estandar_str),
            "vars_basicas_iniciales": list(self.vars_basicas),
        }

    def reconstruir_variables_decision(self, valores_columnas):
        solucion_x = {}
        for j in range(self.n_vars_orig):
            if not self.permitir_negativos:
                solucion_x[f"X{j+1}"] = valores_columnas[f"X{j+1}"]
            else:
                solucion_x[f"X{j+1}"] = (
                    valores_columnas[f"X{j+1}+"] - valores_columnas[f"X{j+1}-"]
                )
        return solucion_x
