import io
import os
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from exportar_resultados import (
    excel_disponible,
    exportar_csv,
    exportar_excel,
    exportar_json_resultados,
)
from graph import generar_grafico_2d
from modelo_pl import (
    MAX_RESTRICCIONES,
    MAX_VARIABLES,
    cargar_json_modelo,
    formatear_numero,
    parsear_numero,
    validar_funcion_objetivo,
    validar_restricciones,
)
from solver_gran_m import GranM

CARPETA_EJEMPLOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos")


def listar_ejemplos():
    """Nombres (sin extensión) de los .json en la carpeta ejemplos/, ordenados."""
    if not os.path.isdir(CARPETA_EJEMPLOS):
        return []
    return sorted(f[:-5] for f in os.listdir(CARPETA_EJEMPLOS) if f.endswith(".json"))


class VistaFormulacion(tk.Frame):
    """Vista para formular manualmente o cargar desde JSON un modelo de PL."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.entradas_z = []
        self.entradas_restricciones = []
        self._id_after_val = None
        self.pack(fill="both", expand=True)
        self._construir_ui()

    def _construir_ui(self):
        self._canvas_form = tk.Canvas(self, highlightthickness=0)
        scrollbar_y = ttk.Scrollbar(
            self, orient="vertical", command=self._canvas_form.yview
        )
        contenido = tk.Frame(self._canvas_form)

        contenido.bind(
            "<Configure>",
            lambda _e: self._canvas_form.configure(
                scrollregion=self._canvas_form.bbox("all")
            ),
        )
        win_id = self._canvas_form.create_window((0, 0), window=contenido, anchor="nw")
        self._canvas_form.bind(
            "<Configure>",
            lambda e: self._canvas_form.itemconfig(win_id, width=e.width),
        )
        self._canvas_form.configure(yscrollcommand=scrollbar_y.set)

        scrollbar_y.pack(side="right", fill="y")
        self._canvas_form.pack(side="left", fill="both", expand=True)

        def _buscar_canvas_interno(widget):
            actual = widget
            while isinstance(actual, tk.Misc) and actual is not self._canvas_form:
                if isinstance(actual, tk.Canvas):
                    y0, y1 = actual.yview()
                    if (y1 - y0) < 0.999:
                        return actual
                actual = actual.master
            return None

        def _on_mousewheel(event):
            if not self._canvas_form.winfo_exists():
                return
            destino = _buscar_canvas_interno(event.widget) or self._canvas_form
            if event.num == 4:
                destino.yview_scroll(-1, "units")
            elif event.num == 5:
                destino.yview_scroll(1, "units")
            elif event.delta:
                destino.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.app.root.bind_all("<Button-4>", _on_mousewheel)
        self.app.root.bind_all("<Button-5>", _on_mousewheel)
        self.app.root.bind_all("<MouseWheel>", _on_mousewheel)

        tk.Label(
            contenido,
            text="Definición del Modelo de Programación Lineal",
            font=("Arial", 16, "bold"),
        ).pack(anchor="w", pady=(0, 2))

        tk.Label(
            contenido,
            text="Formatos numéricos: enteros (5), decimales (0.2 o 0,2) y fracciones (2/5).",
            font=("Arial", 9, "italic"),
            fg="#444444",
        ).pack(anchor="w", pady=(0, 8))

        frame_origen = tk.LabelFrame(contenido, text="Modo de Ingreso", padx=10, pady=8)
        frame_origen.pack(fill="x", pady=(0, 6))

        tk.Button(
            frame_origen,
            text="Abrir problema (.json)",
            bg="#6f42c1",
            fg="white",
            font=("Arial", 9, "bold"),
            command=self._abrir_json,
        ).pack(side="left", padx=5)

        tk.Label(frame_origen, text="Ejemplos de la guía:").pack(side="left", padx=(15, 3))
        self.combo_ejemplos = ttk.Combobox(
            frame_origen, values=listar_ejemplos(), state="readonly", width=32
        )
        self.combo_ejemplos.pack(side="left", padx=3)
        self.combo_ejemplos.bind("<<ComboboxSelected>>", lambda _e: self._cargar_ejemplo())

        tk.Button(
            frame_origen,
            text="Limpiar y reiniciar",
            command=self._reiniciar_manual,
        ).pack(side="left", padx=10)

        frame_etapa1 = tk.LabelFrame(
            contenido, text="1. Objetivo, Dimensiones y Función Objetivo", padx=10, pady=10
        )
        frame_etapa1.pack(fill="x", pady=5)

        fila_dim = tk.Frame(frame_etapa1)
        fila_dim.pack(fill="x", pady=5)

        tk.Label(fila_dim, text="Objetivo:").pack(side="left", padx=5)
        ttk.Combobox(
            fila_dim,
            textvariable=self.app.tipo_obj_var,
            values=["MAXIMIZAR", "MINIMIZAR"],
            state="readonly",
            width=12,
        ).pack(side="left", padx=5)

        tk.Label(fila_dim, text="Variables (n):").pack(side="left", padx=5)
        spin_n = tk.Spinbox(
            fila_dim,
            from_=1,
            to=MAX_VARIABLES,
            textvariable=self.app.n_vars_var,
            width=5,
            command=self._al_cambiar_dimensiones,
        )
        spin_n.pack(side="left", padx=5)
        spin_n.bind("<Return>", lambda _e: self._al_cambiar_dimensiones())
        spin_n.bind("<FocusOut>", lambda _e: self._al_cambiar_dimensiones())

        tk.Label(fila_dim, text="Restricciones (m):").pack(side="left", padx=5)
        spin_m = tk.Spinbox(
            fila_dim,
            from_=1,
            to=MAX_RESTRICCIONES,
            textvariable=self.app.m_cons_var,
            width=5,
            command=self._al_cambiar_dimensiones,
        )
        spin_m.pack(side="left", padx=5)
        spin_m.bind("<Return>", lambda _e: self._al_cambiar_dimensiones())
        spin_m.bind("<FocusOut>", lambda _e: self._al_cambiar_dimensiones())

        self.frame_z = tk.Frame(frame_etapa1)
        self.frame_z.pack(fill="x", pady=8)

        valores_z_previos = (
            self.app.modelo_actual["coef_z"] if self.app.modelo_actual else None
        )
        self._construir_campos_z(valores_z_previos)

        tk.Button(
            frame_etapa1,
            text="Continuar a Restricciones",
            bg="#1f77b4",
            fg="white",
            command=self._validar_y_abrir_etapa2,
        ).pack(anchor="e", pady=5)

        self.frame_etapa2 = tk.LabelFrame(
            contenido, text="2. Restricciones y Signo de Variables", padx=10, pady=10
        )
        self.frame_etapa3 = tk.LabelFrame(
            contenido, text="3. Modo y Formato de Solución", padx=10, pady=10
        )

        if self.app.modelo_actual:
            self._validar_y_abrir_etapa2(
                restricciones_previas=self.app.modelo_actual["restricciones"]
            )
            self._abrir_panel_etapa3()

    def _obtener_dimensiones(self):
        try:
            n = self.app.n_vars_var.get()
            m = self.app.m_cons_var.get()
        except tk.TclError:
            messagebox.showerror(
                "Dimensiones inválidas",
                "Ingrese números enteros válidos para variables (n) y restricciones (m).",
            )
            return None

        if not (1 <= n <= MAX_VARIABLES) or not (1 <= m <= MAX_RESTRICCIONES):
            messagebox.showerror(
                "Dimensiones fuera de rango",
                f"Las variables (n) deben estar entre 1 y {MAX_VARIABLES}, y las restricciones (m) "
                f"entre 1 y {MAX_RESTRICCIONES}.",
            )
            return None

        return n, m

    def _abrir_json(self):
        ruta = filedialog.askopenfilename(
            title="Seleccionar archivo de modelo (.json)",
            filetypes=[("Archivos JSON", "*.json"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return

        exito, resultado = cargar_json_modelo(ruta)
        if not exito:
            messagebox.showerror("Error al cargar JSON", resultado)
            return
        self._aplicar_modelo_cargado(resultado)
        messagebox.showinfo("Modelo cargado", "El archivo JSON se cargó correctamente.")

    def _cargar_ejemplo(self):
        nombre = self.combo_ejemplos.get()
        if not nombre:
            return
        exito, resultado = cargar_json_modelo(os.path.join(CARPETA_EJEMPLOS, nombre + ".json"))
        if not exito:
            messagebox.showerror("Error al cargar ejemplo", resultado)
            return
        self._aplicar_modelo_cargado(resultado)

    def _aplicar_modelo_cargado(self, resultado):
        self.app.tipo_obj_var.set(resultado["tipo_objetivo"])
        self.app.n_vars_var.set(resultado["n_vars"])
        self.app.m_cons_var.set(resultado["m_cons"])
        self.app.permitir_neg_var.set(resultado["permitir_negativos"])
        self.app.modelo_actual = resultado
        self.app.mostrar_vista_formulacion()

    def _reiniciar_manual(self):
        self.app.modelo_actual = None
        self.app.tipo_obj_var.set("MAXIMIZAR")
        self.app.n_vars_var.set(2)
        self.app.m_cons_var.set(3)
        self.app.permitir_neg_var.set(False)
        self.app.mostrar_vista_formulacion()

    def _al_cambiar_dimensiones(self):
        if self._id_after_val is not None:
            self.after_cancel(self._id_after_val)
            self._id_after_val = None

        dims = self._obtener_dimensiones()
        if dims is None:
            return
        # Conserva lo ya digitado: al agregar/quitar variables o restricciones
        # solo se agregan campos nuevos o se descartan los sobrantes.
        z_previos = [e.get() for e in self.entradas_z]
        rest_previas = [
            {"coefs": [e.get() for e in fila], "signo": combo.get(), "b": e_b.get()}
            for fila, combo, e_b in self.entradas_restricciones
        ]
        etapa2_visible = bool(self.frame_etapa2.winfo_manager())
        self.app.modelo_actual = None
        self._construir_campos_z(valores_previos=z_previos, n_vars=dims[0])
        self.frame_etapa3.pack_forget()
        if etapa2_visible:
            self._validar_y_abrir_etapa2(restricciones_previas=rest_previas)
        else:
            self.frame_etapa2.pack_forget()

    def _marco_desplazable(self, padre, alto, horizontal=True):
        """Marco con barras de desplazamiento para modelos grandes (muchas n o m)."""
        contenedor = tk.Frame(padre)
        contenedor.pack(fill="x", pady=5)
        canvas = tk.Canvas(contenedor, height=alto, highlightthickness=0)
        interior = tk.Frame(canvas)
        interior.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=interior, anchor="nw")
        barra_y = ttk.Scrollbar(contenedor, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=barra_y.set)
        if horizontal:
            barra_x = ttk.Scrollbar(contenedor, orient="horizontal", command=canvas.xview)
            canvas.configure(xscrollcommand=barra_x.set)
            barra_x.pack(side="bottom", fill="x")
        barra_y.pack(side="right", fill="y")
        canvas.pack(side="left", fill="x", expand=True)
        return interior

    def _construir_campos_z(self, valores_previos=None, n_vars=None):
        for w in self.frame_z.winfo_children():
            w.destroy()
        self.entradas_z.clear()
        destino = self.frame_z
        n_previsto = n_vars if n_vars is not None else self.app.n_vars_var.get()
        if n_previsto > 10:
            destino = self._marco_desplazable(self.frame_z, alto=32, horizontal=True)

        tk.Label(destino, text="Z = ", font=("Arial", 10, "bold")).pack(side="left")
        if n_vars is None:
            dims = self._obtener_dimensiones()
            if dims is None:
                return
            n = dims[0]
        else:
            n = n_vars

        for j in range(n):
            entry = tk.Entry(destino, width=8, justify="center")
            val_inicial = (
                str(valores_previos[j])
                if (valores_previos and j < len(valores_previos))
                else "0"
            )
            entry.insert(0, val_inicial)
            entry.pack(side="left", padx=3)
            self.entradas_z.append(entry)

            etiqueta = f"X{j+1} + " if j < n - 1 else f"X{j+1}"
            tk.Label(destino, text=etiqueta).pack(side="left")

    def _validar_y_abrir_etapa2(self, restricciones_previas=None):
        dims = self._obtener_dimensiones()
        if dims is None:
            return
        n, m = dims

        try:
            coef_z = [parsear_numero(e.get()) for e in self.entradas_z]
        except ValueError as exc:
            messagebox.showerror("Error de entrada", str(exc))
            return

        valido, msg = validar_funcion_objetivo(coef_z)
        if not valido:
            messagebox.showerror("Función Objetivo inválida", msg)
            return

        for w in self.frame_etapa2.winfo_children():
            w.destroy()
        self.frame_etapa2.pack(fill="x", pady=5)
        self.entradas_restricciones.clear()

        grid_rest = self._marco_desplazable(
            self.frame_etapa2, alto=min(m, 6) * 26 + 8, horizontal=n > 6
        )

        for i in range(m):
            fila_entries = []
            tk.Label(grid_rest, text=f"R{i+1}:", font=("Arial", 9, "bold")).grid(
                row=i, column=0, padx=5, pady=3
            )
            col_actual = 1
            tiene_prev = restricciones_previas and i < len(restricciones_previas)

            for j in range(n):
                e_a = tk.Entry(grid_rest, width=8, justify="center")
                if tiene_prev and j < len(restricciones_previas[i]["coefs"]):
                    val_a = str(restricciones_previas[i]["coefs"][j])
                else:
                    val_a = "1" if i == j else "0"
                e_a.insert(0, val_a)
                e_a.grid(row=i, column=col_actual, padx=2)
                fila_entries.append(e_a)
                col_actual += 1

                txt_var = f"X{j+1} +" if j < n - 1 else f"X{j+1}"
                tk.Label(grid_rest, text=txt_var).grid(row=i, column=col_actual, padx=2)
                col_actual += 1

            combo_signo = ttk.Combobox(
                grid_rest, values=["<=", ">=", "="], state="readonly", width=4
            )
            combo_signo.set(restricciones_previas[i]["signo"] if tiene_prev else "<=")
            combo_signo.grid(row=i, column=col_actual, padx=5)
            col_actual += 1

            e_b = tk.Entry(grid_rest, width=9, justify="center")
            val_b = str(restricciones_previas[i]["b"]) if tiene_prev else "10"
            e_b.insert(0, val_b)
            e_b.grid(row=i, column=col_actual, padx=5)

            self.entradas_restricciones.append((fila_entries, combo_signo, e_b))

        tk.Checkbutton(
            self.frame_etapa2,
            text="Permitir variables sin restricción de signo (X_j libre)",
            variable=self.app.permitir_neg_var,
        ).pack(anchor="w", pady=5)

        self.btn_continuar_etapa3 = tk.Button(
            self.frame_etapa2,
            text="Continuar a Opciones de Solución",
            bg="#1f77b4",
            fg="white",
            command=self._validar_y_abrir_etapa3,
        )
        self.btn_continuar_etapa3.pack(anchor="e", pady=5)

        self.frame_progreso_val = tk.Frame(self.frame_etapa2)
        self.lbl_progreso_val = tk.Label(
            self.frame_progreso_val,
            text="Estamos revisando la validez del modelo: validación actual al 0%",
            font=("Arial", 9, "bold"),
            fg="#1f77b4",
        )
        self.lbl_progreso_val.pack(anchor="w")

        self.barra_progreso_val = ttk.Progressbar(
            self.frame_progreso_val,
            orient="horizontal",
            mode="determinate",
            maximum=100,
        )
        self.barra_progreso_val.pack(fill="x", pady=(2, 0))

    def _recopilar_y_validar_modelo(self):
        dims = self._obtener_dimensiones()
        if dims is None:
            return False
        n_vars, m_cons = dims

        try:
            coef_z = [parsear_numero(e.get()) for e in self.entradas_z]
            restricciones = []
            for fila_entries, combo_signo, e_b in self.entradas_restricciones:
                coefs = [parsear_numero(e.get()) for e in fila_entries]
                b_val = parsear_numero(e_b.get())
                restricciones.append(
                    {"coefs": coefs, "signo": combo_signo.get(), "b": b_val}
                )
        except ValueError as exc:
            messagebox.showerror("Error de entrada", str(exc))
            return False

        valido_z, msg_z = validar_funcion_objetivo(coef_z)
        if not valido_z:
            messagebox.showerror("Error en Z", msg_z)
            return False

        valido_r, errores_r = validar_restricciones(restricciones, n_vars)
        if not valido_r:
            messagebox.showerror("Error en Restricciones", "\n".join(errores_r))
            return False

        self.app.modelo_actual = {
            "tipo_objetivo": self.app.tipo_obj_var.get(),
            "n_vars": n_vars,
            "m_cons": m_cons,
            "coef_z": coef_z,
            "restricciones": restricciones,
            "permitir_negativos": self.app.permitir_neg_var.get(),
        }
        return True

    def _actualizar_progreso_validacion(self, porcentaje):
        porcentaje = max(0, min(100, int(porcentaje)))
        self.barra_progreso_val["value"] = porcentaje
        self.lbl_progreso_val.config(
            text=f"Estamos revisando la validez del modelo: validación actual al {porcentaje}%"
        )

    def _validar_y_abrir_etapa3(self):
        if self._id_after_val is not None:
            self.after_cancel(self._id_after_val)
            self._id_after_val = None

        dims = self._obtener_dimensiones()
        if dims is None:
            return
        n_vars, m_cons = dims

        self.frame_etapa3.pack_forget()
        self.btn_continuar_etapa3.config(state="disabled")
        self.frame_progreso_val.pack(fill="x", pady=(4, 2))
        self._actualizar_progreso_validacion(0)
        self.update_idletasks()
        self._canvas_form.yview_moveto(1.0)

        total_pasos = m_cons + 1

        def abortar_con_error(titulo, mensaje):
            self._id_after_val = None
            self.frame_progreso_val.pack_forget()
            self.btn_continuar_etapa3.config(state="normal")
            messagebox.showerror(titulo, mensaje)

        def validar_paso_z():
            try:
                coef_z = [parsear_numero(e.get()) for e in self.entradas_z]
            except ValueError as exc:
                abortar_con_error("Error de entrada", str(exc))
                return

            valido_z, msg_z = validar_funcion_objetivo(coef_z)
            if not valido_z:
                abortar_con_error("Error en Z", msg_z)
                return

            self._actualizar_progreso_validacion((1 / total_pasos) * 100)
            self._id_after_val = self.after(
                5, lambda: validar_paso_restriccion(0, coef_z, [])
            )

        def validar_paso_restriccion(idx, coef_z, restricciones_ok):
            if idx >= m_cons:
                valido_r, errores_r = validar_restricciones(restricciones_ok, n_vars)
                if not valido_r:
                    abortar_con_error("Error en Restricciones", "\n".join(errores_r))
                    return

                self._actualizar_progreso_validacion(100)
                self.app.modelo_actual = {
                    "tipo_objetivo": self.app.tipo_obj_var.get(),
                    "n_vars": n_vars,
                    "m_cons": m_cons,
                    "coef_z": coef_z,
                    "restricciones": restricciones_ok,
                    "permitir_negativos": self.app.permitir_neg_var.get(),
                }
                self._id_after_val = self.after(150, finalizar_exito)
                return

            fila_entries, combo_signo, e_b = self.entradas_restricciones[idx]
            try:
                coefs = [parsear_numero(e.get()) for e in fila_entries]
                b_val = parsear_numero(e_b.get())
            except ValueError as exc:
                abortar_con_error(
                    "Error de entrada", f"Restricción {idx + 1}: {exc}"
                )
                return

            signo = combo_signo.get()
            if signo not in ("<=", ">=", "="):
                abortar_con_error(
                    "Error en Restricciones",
                    f"Restricción {idx + 1}: signo '{signo}' no válido (use <=, >= o =).",
                )
                return
            if all(c == 0 for c in coefs):
                abortar_con_error(
                    "Error en Restricciones",
                    f"Restricción {idx + 1} inválida: todos los coeficientes son cero.",
                )
                return

            restricciones_ok.append({"coefs": coefs, "signo": signo, "b": b_val})
            porcentaje = ((idx + 2) / total_pasos) * 100
            self._actualizar_progreso_validacion(porcentaje)

            self._id_after_val = self.after(
                5, lambda: validar_paso_restriccion(idx + 1, coef_z, restricciones_ok)
            )

        def finalizar_exito():
            self._id_after_val = None
            self.frame_progreso_val.pack_forget()
            self.btn_continuar_etapa3.config(state="normal")
            self._abrir_panel_etapa3()

        self._id_after_val = self.after(5, validar_paso_z)

    def _abrir_panel_etapa3(self):
        for w in self.frame_etapa3.winfo_children():
            w.destroy()
        self.frame_etapa3.pack(fill="x", pady=(5, 10))

        fila_opciones = tk.Frame(self.frame_etapa3)
        fila_opciones.pack(fill="x")

        tk.Label(fila_opciones, text="Método: Gran M", font=("Arial", 9, "bold")).pack(
            side="left", padx=(5, 10)
        )
        tk.Radiobutton(
            fila_opciones,
            text="Paso a paso",
            variable=self.app.modo_sol_var,
            value="Paso a paso",
        ).pack(side="left", padx=8)
        tk.Radiobutton(
            fila_opciones,
            text="Solución directa",
            variable=self.app.modo_sol_var,
            value="Solución directa",
        ).pack(side="left", padx=8)
        tk.Checkbutton(
            fila_opciones,
            text="Fracciones exactas",
            variable=self.app.fracciones_var,
        ).pack(side="left", padx=12)

        tk.Button(
            fila_opciones,
            text="Resolver Problema",
            bg="#2ca02c",
            fg="white",
            font=("Arial", 10, "bold"),
            command=self._ejecutar,
        ).pack(side="right", padx=10)

        self.update_idletasks()
        self._canvas_form.yview_moveto(1.0)

    def _ejecutar(self):
        if self._recopilar_y_validar_modelo():
            self.app.mostrar_vista_resultados()


class VistaResultados(tk.Frame):
    """Vista para presentar paso a paso, solución directa, gráfico 2D y sensibilidad."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.pack(fill="both", expand=True)
        self._construir_ui()

    def _formatear_op_pivote(self, op, usar_frac):
        tipo = op["tipo"]
        if tipo == "normalizar":
            piv_txt = formatear_numero(op["pivote"], usar_frac)
            return (
                f"Ec. ({op['fila_destino']}) ← Ec. ({op['fila_destino']}) / ({piv_txt})   "
                f"[{op['nota']}]"
            )
        if tipo == "eliminar_fila":
            fac_txt = formatear_numero(op["factor"], usar_frac)
            return (
                f"Ec. ({op['fila_destino']}) ← Ec. ({op['fila_destino']}) - "
                f"({fac_txt}) · Ec. ({op['fila_pivote']})"
            )
        if tipo == "eliminar_fila_0":
            fac_txt = op["factor_m"].formatear(usar_frac)
            return f"Ec. (0) ← Ec. (0) - ({fac_txt}) · Ec. ({op['fila_pivote']})"
        return str(op)

    def _escapar_pdf(self, texto):
        return (
            str(texto)
            .replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )

    def _sanear_latin1(self, texto):
        reemplazos = {
            "←": "<-",
            "·": "*",
            "∞": "inf",
            "−": "-",
            "–": "-",
            "—": "-",
            "“": '"',
            "”": '"',
            "’": "'",
        }
        s = str(texto)
        for k, v in reemplazos.items():
            s = s.replace(k, v)
        return s.encode("latin-1", errors="replace").decode("latin-1")

    def _construir_lineas_pdf(self, mod, res, usar_frac):
        info_estandar = res["info_estandar"]
        lineas = [
            "SOLUCION PASO A PASO - METODO DE LA GRAN M",
            f"Objetivo: {mod['tipo_objetivo']} | Variables: {mod['n_vars']} | Restricciones: {mod['m_cons']}",
            "",
            "=== 1. FORMA AUMENTADA ===",
            f"Variables: {', '.join(info_estandar['nombres_vars'])} | Base inicial: {', '.join(info_estandar['vars_basicas_iniciales'])}",
        ]
        for idx, eq in enumerate(info_estandar["forma_estandar"], start=1):
            lineas.append(f"  ({idx}) {eq}")

        if res.get("operaciones_eliminacion"):
            lineas.append("")
            lineas.append("=== 2. ELIMINACION DE ARTIFICIALES EN ECUACION (0) ===")
            for op in res["operaciones_eliminacion"]:
                mult_txt = formatear_numero(op["mult_m"], usar_frac)
                lineas.append(
                    f"  Ec. (0) <- Ec. (0) + ({mult_txt}M) * Ec. ({op['fila_origen']}) [Eliminar {op['var_artificial']}]"
                )

        for tab in res["iteraciones"]:
            num_it = tab["iteracion"]
            lineas.append("")
            lineas.append(f"=== ITERACION = {num_it} ===")
            cols = ["Ec#", "VB", "Z"] + tab["nombres_vars"] + ["LD", "Razon"]
            lineas.append(" | ".join(cols))

            f0_vals = (
                ["(0)", "Z", "-1"]
                + [t.formatear(usar_frac) for t in tab["fila_0_coefs"]]
                + [tab["fila_0_rhs"].formatear(usar_frac), "-"]
            )
            lineas.append(" | ".join(f0_vals))

            for i, r in enumerate(tab["filas_restricciones"]):
                vb = tab["vars_basicas"][i]
                coefs_txt = [formatear_numero(c, usar_frac) for c in r["coefs"]]
                rhs_txt = formatear_numero(r["b"], usar_frac)
                razon_txt = formatear_numero(tab["razones"][i], usar_frac)
                fila_vals = [f"({i+1})", vb, "0"] + coefs_txt + [rhs_txt, razon_txt]
                lineas.append(" | ".join(fila_vals))

            lineas.append(f"Entrante: {tab['justificacion_entrante']}")
            lineas.append(f"Saliente: {tab['justificacion_saliente']}")

            if tab["var_entrante"] is not None and tab["var_saliente"] is not None:
                piv_txt = formatear_numero(tab["elemento_pivote"], usar_frac)
                lineas.append(
                    f"Pivote: {piv_txt} en fila ({tab['fila_pivote'] + 1}), columna {tab['var_entrante']}"
                )
                lineas.append(f"Operaciones hacia Iteracion {num_it + 1}:")
                for op in tab["operaciones_pivote"]:
                    lineas.append(f"  {self._formatear_op_pivote(op, usar_frac)}")

        lineas.append("")
        lineas.append("=== RESULTADO FINAL DE LA OPTIMIZACION ===")
        estado = res["estado"]
        if estado in ("INFACTIBLE", "NO_ACOTADO", "LIMITE_ITERACIONES"):
            lineas.append(res["mensaje_estado"])
        else:
            z_txt = formatear_numero(res["valor_z"], usar_frac)
            lineas.append(f"{res['mensaje_estado']} | Valor optimo Z* = {z_txt}")
            vars_txt = " | ".join(
                [
                    f"{var} = {formatear_numero(val, usar_frac)}"
                    for var, val in res["solucion_x"].items()
                ]
            )
            lineas.append(f"Variables de decision: {vars_txt}")
            if res.get("holguras_excesos"):
                holg_txt = " | ".join(
                    [
                        f"{h['restriccion']} ({h['tipo']}): {formatear_numero(h['valor'], usar_frac)}"
                        for h in res["holguras_excesos"]
                    ]
                )
                lineas.append(f"Holguras / Excesos: {holg_txt}")
            if res.get("es_multiple"):
                lineas.append(
                    f"Soluciones optimas multiples detectadas (variables no basicas con costo reducido 0: {', '.join(res['vars_alternativas'])})."
                )
                if res.get("solucion_alternativa"):
                    alt_txt = ", ".join(
                        [
                            f"{k} = {formatear_numero(v, usar_frac)}"
                            for k, v in res["solucion_alternativa"].items()
                        ]
                    )
                    lineas.append(f"Vertice optimo alternativo: ({alt_txt}) con Z* = {z_txt}.")
            if res.get("es_degenerado"):
                lineas.append(
                    "Solucion degenerada: al menos una variable basica vale 0 o hubo empate en razon minima."
                )

        sens = res.get("sensibilidad")
        lineas.append("")
        lineas.append("=== ANALISIS DE SENSIBILIDAD ===")
        if not sens:
            lineas.append(
                "No disponible: el analisis de sensibilidad requiere una solucion optima factible."
            )
        else:
            lineas.append("--- 1. Precios Sombra por Restriccion ---")
            for ps in sens["precios_sombra"]:
                val_txt = formatear_numero(ps["precio_sombra"], usar_frac)
                b_txt = formatear_numero(ps["b_orig"], usar_frac)
                lineas.append(
                    f"  * {ps['restriccion']} ({ps['signo_orig']} {b_txt}): Precio sombra = {val_txt} | {ps['interpretacion']}"
                )

            lineas.append("")
            lineas.append("--- 2. Costos Reducidos ---")
            for cr in sens["costos_reducidos"]:
                cr_txt = cr["costo_reducido"].formatear(usar_frac)
                val_txt = formatear_numero(cr["valor_actual"], usar_frac)
                estado_v = "Basica" if cr["es_basica"] else "No basica"
                lineas.append(
                    f"  * {cr['variable']} [{estado_v}, valor={val_txt}]: Costo reducido = {cr_txt} | {cr['interpretacion']}"
                )

            lineas.append("")
            lineas.append("--- 3. Rango de Coeficientes de la Funcion Objetivo (c_j) ---")
            for rc in sens["rangos_coef_z"]:
                act_txt = formatear_numero(rc["valor_actual"], usar_frac)
                min_txt = (
                    formatear_numero(rc["minimo"], usar_frac)
                    if rc["minimo"] is not None
                    else "-inf"
                )
                max_txt = (
                    formatear_numero(rc["maximo"], usar_frac)
                    if rc["maximo"] is not None
                    else "+inf"
                )
                lineas.append(
                    f"  * {rc['variable']}: actual={act_txt} | rango=[{min_txt}, {max_txt}] | {rc['nota']}"
                )

            lineas.append("")
            lineas.append("--- 4. Rango de Lados Derechos (b_i) ---")
            for rb in sens["rangos_rhs"]:
                act_txt = formatear_numero(rb["valor_actual"], usar_frac)
                min_txt = (
                    formatear_numero(rb["minimo"], usar_frac)
                    if rb["minimo"] is not None
                    else "-inf"
                )
                max_txt = (
                    formatear_numero(rb["maximo"], usar_frac)
                    if rb["maximo"] is not None
                    else "+inf"
                )
                lineas.append(
                    f"  * {rb['restriccion']}: actual={act_txt} | rango factible=[{min_txt}, {max_txt}]"
                )

        if mod["n_vars"] != 2:
            lineas.append("")
            lineas.append("=== SOLUCION GRAFICA ===")
            lineas.append(
                f"No aplica: el metodo grafico 2D solo es apto para modelos con n = 2 variables (actual: n = {mod['n_vars']})."
            )

        return [self._sanear_latin1(ln) for ln in lineas]

    def _generar_imagen_grafico_jpeg(self, mod, res):
        if mod["n_vars"] != 2:
            return None

        fig_pdf = generar_grafico_2d(
            mod["tipo_objetivo"],
            [float(c) for c in mod["coef_z"]],
            [
                {
                    "coefs": [float(a) for a in r["coefs"]],
                    "signo": r["signo"],
                    "b": float(r["b"]),
                }
                for r in mod["restricciones"]
            ],
            permitir_negativos=mod["permitir_negativos"],
            estado_solver=res["estado"],
            es_multiple=res["es_multiple"],
        )
        dpi = 150
        fig_pdf.set_dpi(dpi)
        w_px = int(round(fig_pdf.get_figwidth() * dpi))
        h_px = int(round(fig_pdf.get_figheight() * dpi))

        buf = io.BytesIO()
        fig_pdf.savefig(buf, format="jpg", dpi=dpi, pil_kwargs={"quality": 92})
        plt.close(fig_pdf)
        return buf.getvalue(), w_px, h_px

    def _escribir_pdf_simple(self, ruta_pdf, lineas, imagen_grafico=None):
        ancho, alto = 612, 792
        margen_x = 40
        margen_sup = 750
        margen_inf = 45
        tam_fuente = 9
        interlinea = 13
        max_chars = 92

        lineas_envueltas = []
        for ln in lineas:
            if not ln:
                lineas_envueltas.append("")
                continue
            actual = ln
            while len(actual) > max_chars:
                corte = actual.rfind(" ", 0, max_chars)
                if corte <= 0:
                    corte = max_chars
                lineas_envueltas.append(actual[:corte])
                actual = "  " + actual[corte:].lstrip()
            lineas_envueltas.append(actual)

        lineas_por_pagina = max(1, int((margen_sup - margen_inf) // interlinea))
        paginas = [
            lineas_envueltas[i : i + lineas_por_pagina]
            for i in range(0, len(lineas_envueltas), lineas_por_pagina)
        ] or [[""]]

        objetos = {}
        next_id = 1

        def alloc_id():
            nonlocal next_id
            oid = next_id
            next_id += 1
            return oid

        catalog_id = alloc_id()
        pages_id = alloc_id()
        font_id = alloc_id()

        font_def = (
            "<< /Type /Font /Subtype /Type1 /BaseFont /Courier "
            "/Encoding /WinAnsiEncoding >>"
        )
        objetos[font_id] = f"{font_id} 0 obj\n{font_def}\nendobj\n"

        page_ids = []
        for pag_lineas in paginas:
            content_id = alloc_id()
            page_id = alloc_id()
            page_ids.append(page_id)

            cmds = [
                "BT",
                f"/F1 {tam_fuente} Tf",
                f"{margen_x} {margen_sup} Td",
                f"{interlinea} TL",
            ]
            for idx_l, texto in enumerate(pag_lineas):
                esc = self._escapar_pdf(texto)
                if idx_l == 0:
                    cmds.append(f"({esc}) Tj")
                else:
                    cmds.append(f"T* ({esc}) Tj")
            cmds.append("ET")
            stream_data = "\n".join(cmds).encode("latin-1", errors="replace")
            objetos[content_id] = (
                f"{content_id} 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
                + stream_data
                + b"\nendstream\nendobj\n"
            )
            objetos[page_id] = (
                f"{page_id} 0 obj\n<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {ancho} {alto}] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>\nendobj\n"
            )

        if imagen_grafico is not None:
            jpeg_bytes, img_w, img_h = imagen_grafico
            img_id = alloc_id()
            img_content_id = alloc_id()
            img_page_id = alloc_id()
            page_ids.append(img_page_id)

            objetos[img_id] = (
                f"{img_id} 0 obj\n"
                f"<< /Type /XObject /Subtype /Image /Width {img_w} /Height {img_h} "
                f"/ColorSpace /DeviceRGB /BitsPerComponent 8 "
                f"/Filter /DCTDecode /Length {len(jpeg_bytes)} >>\nstream\n".encode("ascii")
                + jpeg_bytes
                + b"\nendstream\nendobj\n"
            )

            max_w_pt = ancho - 2 * margen_x
            max_h_pt = 460.0
            escala = min(max_w_pt / img_w, max_h_pt / img_h)
            draw_w = img_w * escala
            draw_h = img_h * escala
            pos_x = (ancho - draw_w) / 2.0
            pos_y = margen_sup - 40.0 - draw_h

            titulo_graf = self._escapar_pdf("=== SOLUCION GRAFICA (METODO GRAFICO 2D) ===")
            subtitulo_graf = self._escapar_pdf(
                "Representacion de restricciones, region factible, vertices y funcion objetivo:"
            )
            cmds_img = [
                "BT",
                "/F1 11 Tf",
                f"{margen_x} {margen_sup} Td",
                f"({titulo_graf}) Tj",
                "/F1 9 Tf",
                "0 -18 Td",
                f"({subtitulo_graf}) Tj",
                "ET",
                "q",
                f"{draw_w:.2f} 0 0 {draw_h:.2f} {pos_x:.2f} {pos_y:.2f} cm",
                "/Im1 Do",
                "Q",
            ]
            img_stream = "\n".join(cmds_img).encode("latin-1", errors="replace")
            objetos[img_content_id] = (
                f"{img_content_id} 0 obj\n<< /Length {len(img_stream)} >>\nstream\n".encode("latin-1")
                + img_stream
                + b"\nendstream\nendobj\n"
            )
            objetos[img_page_id] = (
                f"{img_page_id} 0 obj\n<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {ancho} {alto}] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> /XObject << /Im1 {img_id} 0 R >> >> "
                f"/Contents {img_content_id} 0 R >>\nendobj\n"
            )

        kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
        objetos[pages_id] = (
            f"{pages_id} 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>\nendobj\n"
        )
        objetos[catalog_id] = (
            f"{catalog_id} 0 obj\n<< /Type /Catalog /Pages {pages_id} 0 R >>\nendobj\n"
        )

        ordered_ids = sorted(objetos.keys())
        pdf_bytes = bytearray(b"%PDF-1.4\n")
        offsets = {}

        for oid in ordered_ids:
            offsets[oid] = len(pdf_bytes)
            bloque = objetos[oid]
            if isinstance(bloque, str):
                pdf_bytes.extend(bloque.encode("latin-1", errors="replace"))
            else:
                pdf_bytes.extend(bloque)

        xref_pos = len(pdf_bytes)
        max_obj = max(ordered_ids)
        pdf_bytes.extend(f"xref\n0 {max_obj + 1}\n".encode("ascii"))
        pdf_bytes.extend(b"0000000000 65535 f \n")
        for i in range(1, max_obj + 1):
            if i in offsets:
                pdf_bytes.extend(f"{offsets[i]:010d} 00000 n \n".encode("ascii"))
            else:
                pdf_bytes.extend(b"0000000000 65535 f \n")

        trailer = (
            f"trailer\n<< /Size {max_obj + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        )
        pdf_bytes.extend(trailer.encode("ascii"))

        with open(ruta_pdf, "wb") as f:
            f.write(pdf_bytes)

    def exportar_resultados(self, ext, mod, res, usar_frac):
        nombres = {"csv": "Archivos CSV", "xlsx": "Libro de Excel", "json": "Archivos JSON", "png": "Imagen PNG"}
        ruta = filedialog.asksaveasfilename(
            title="Exportar resultados",
            defaultextension=f".{ext}",
            filetypes=[(nombres[ext], f"*.{ext}")],
            initialfile=f"resultados_gran_m.{ext}",
        )
        if not ruta:
            return
        try:
            if ext == "csv":
                exportar_csv(ruta, mod, res, usar_frac)
            elif ext == "xlsx":
                exportar_excel(ruta, mod, res, usar_frac)
            elif ext == "json":
                exportar_json_resultados(ruta, mod, res, usar_frac)
            elif ext == "png":
                fig = generar_grafico_2d(
                    mod["tipo_objetivo"],
                    [float(c) for c in mod["coef_z"]],
                    [
                        {"coefs": [float(a) for a in r["coefs"]], "signo": r["signo"], "b": float(r["b"])}
                        for r in mod["restricciones"]
                    ],
                    permitir_negativos=mod["permitir_negativos"],
                    estado_solver=res["estado"],
                    es_multiple=res["es_multiple"],
                )
                fig.savefig(ruta, dpi=150, bbox_inches="tight")
                plt.close(fig)
            messagebox.showinfo("Exportado", f"Resultados guardados en:\n{ruta}")
        except Exception as exc:
            messagebox.showerror("Error al exportar", f"No se pudo guardar el archivo:\n{exc}")

    def exportar_paso_a_paso_pdf(self, mod, res, usar_frac):
        ruta = filedialog.asksaveasfilename(
            title="Exportar solución paso a paso a PDF",
            defaultextension=".pdf",
            filetypes=[("Archivos PDF", "*.pdf")],
            initialfile="solucion_paso_a_paso_gran_m.pdf",
        )
        if not ruta:
            return
        try:
            lineas = self._construir_lineas_pdf(mod, res, usar_frac)
            imagen_grafico = self._generar_imagen_grafico_jpeg(mod, res)
            self._escribir_pdf_simple(ruta, lineas, imagen_grafico=imagen_grafico)
            messagebox.showinfo(
                "PDF exportado",
                f"La solución paso a paso se exportó correctamente en:\n{ruta}",
            )
        except Exception as exc:
            messagebox.showerror("Error al exportar PDF", f"No se pudo guardar el PDF:\n{exc}")

    def _crear_contenedor_desplazable(self, contenedor):
        canvas_scroll = tk.Canvas(contenedor, highlightthickness=0)
        scrollbar_y = ttk.Scrollbar(
            contenedor, orient="vertical", command=canvas_scroll.yview
        )
        frame_scrollable = tk.Frame(canvas_scroll)

        frame_scrollable.bind(
            "<Configure>",
            lambda _e: canvas_scroll.configure(scrollregion=canvas_scroll.bbox("all")),
        )
        win_id = canvas_scroll.create_window((0, 0), window=frame_scrollable, anchor="nw")
        canvas_scroll.bind(
            "<Configure>", lambda e: canvas_scroll.itemconfig(win_id, width=e.width)
        )
        canvas_scroll.configure(yscrollcommand=scrollbar_y.set)

        def _on_mousewheel(event):
            w = event.widget
            canvas_objetivo = None
            while isinstance(w, tk.Misc):
                if isinstance(w, (ttk.Treeview, tk.Text)):
                    y0, y1 = w.yview()
                    if (y1 - y0) < 0.999:
                        return
                if isinstance(w, tk.Canvas) and canvas_objetivo is None:
                    y0, y1 = w.yview()
                    if (y1 - y0) < 0.999:
                        canvas_objetivo = w
                w = w.master
            if canvas_objetivo is not None and canvas_objetivo.winfo_exists():
                if event.num == 4:
                    canvas_objetivo.yview_scroll(-1, "units")
                elif event.num == 5:
                    canvas_objetivo.yview_scroll(1, "units")
                elif event.delta:
                    canvas_objetivo.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.app.root.bind_all("<Button-4>", _on_mousewheel)
        self.app.root.bind_all("<Button-5>", _on_mousewheel)
        self.app.root.bind_all("<MouseWheel>", _on_mousewheel)

        canvas_scroll.pack(side="left", fill="both", expand=True)
        scrollbar_y.pack(side="right", fill="y")
        return frame_scrollable

    def _construir_ui(self):
        mod = self.app.modelo_actual
        usar_frac = self.app.fracciones_var.get()

        barra_top = tk.Frame(self)
        barra_top.pack(fill="x", pady=(0, 10))

        tk.Button(
            barra_top,
            text="Editar modelo",
            command=self.app.mostrar_vista_formulacion,
        ).pack(side="left", padx=5)
        tk.Button(
            barra_top,
            text="Guardar (.json)",
            command=self.app.guardar_json,
        ).pack(side="left", padx=5)

        solver = GranM(
            mod["tipo_objetivo"],
            mod["coef_z"],
            mod["restricciones"],
            permitir_negativos=mod["permitir_negativos"],
        )
        res = solver.resolver()
        self.resultado = res

        tk.Button(
            barra_top,
            text="Exportar Paso a Paso (.pdf)",
            bg="#d9534f",
            fg="white",
            font=("Arial", 9, "bold"),
            command=lambda m=mod, r=res, f=usar_frac: self.exportar_paso_a_paso_pdf(
                m, r, f
            ),
        ).pack(side="left", padx=5)

        boton_exportar = tk.Menubutton(
            barra_top,
            text="Exportar resultados ▾",
            relief="raised",
            bg="#17a2b8",
            fg="white",
            font=("Arial", 9, "bold"),
        )
        menu_exp = tk.Menu(boton_exportar, tearoff=0)
        formatos = [("Hoja de cálculo CSV (.csv)", "csv"), ("Resultados JSON (.json)", "json")]
        if excel_disponible():
            formatos.insert(1, ("Libro de Excel (.xlsx)", "xlsx"))
        if mod["n_vars"] == 2:
            formatos.append(("Imagen del gráfico (.png)", "png"))
        for etiqueta, ext in formatos:
            menu_exp.add_command(
                label=etiqueta,
                command=lambda e=ext, m=mod, r=res, f=usar_frac: self.exportar_resultados(e, m, r, f),
            )
        boton_exportar.configure(menu=menu_exp)
        boton_exportar.pack(side="left", padx=5)
        self.menu_exportar = menu_exp

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)

        tab_pasos = tk.Frame(notebook, padx=10, pady=10)
        tab_grafico = tk.Frame(notebook, padx=10, pady=10)
        tab_sensibilidad = tk.Frame(notebook, padx=10, pady=10)

        notebook.add(tab_pasos, text="Solución / Paso a Paso")
        notebook.add(tab_grafico, text="Método Gráfico")
        notebook.add(tab_sensibilidad, text="Análisis de Sensibilidad")

        frame_contenido_pasos = self._crear_contenedor_desplazable(tab_pasos)
        if self.app.modo_sol_var.get() == "Paso a paso":
            self._construir_paso_a_paso(frame_contenido_pasos, mod, res, usar_frac)
        else:
            self._dibujar_resumen_solucion(frame_contenido_pasos, res, usar_frac)

        if mod["n_vars"] == 2:
            plt.close("all")
            fig_2d = generar_grafico_2d(
                mod["tipo_objetivo"],
                [float(c) for c in mod["coef_z"]],
                [
                    {
                        "coefs": [float(a) for a in r["coefs"]],
                        "signo": r["signo"],
                        "b": float(r["b"]),
                    }
                    for r in mod["restricciones"]
                ],
                permitir_negativos=mod["permitir_negativos"],
                estado_solver=res["estado"],
                es_multiple=res["es_multiple"],
            )
            canvas = FigureCanvasTkAgg(fig_2d, master=tab_grafico)
            canvas.draw()
            canvas.get_tk_widget().pack(fill="both", expand=True)
        else:
            tk.Label(
                tab_grafico,
                text="El método gráfico 2D solo está disponible para modelos de 2 variables de decisión.",
                font=("Arial", 12, "bold"),
                fg="#d9534f",
            ).pack(pady=40)

        self._construir_sensibilidad(tab_sensibilidad, res, usar_frac)

    def _construir_paso_a_paso(self, frame_scrollable, mod, res, usar_frac):
        info_estandar = res["info_estandar"]

        texto_info = tk.Text(
            frame_scrollable, height=9, wrap="word", font=("Consolas", 10)
        )
        texto_info.pack(fill="x", pady=(0, 10))

        texto_info.insert(
            "end", f"=== 1. FORMA AUMENTADA ({mod['tipo_objetivo']}) ===\n"
        )
        texto_info.insert(
            "end",
            f"Variables: {', '.join(info_estandar['nombres_vars'])}  |  "
            f"Base inicial: {', '.join(info_estandar['vars_basicas_iniciales'])}\n",
        )
        for idx, eq in enumerate(info_estandar["forma_estandar"], start=1):
            texto_info.insert("end", f"  ({idx}) {eq}\n")

        if res.get("operaciones_eliminacion"):
            texto_info.insert(
                "end", "\n=== 2. ELIMINACIÓN DE ARTIFICIALES EN ECUACIÓN (0) ===\n"
            )
            for op in res["operaciones_eliminacion"]:
                mult_txt = formatear_numero(op["mult_m"], usar_frac)
                texto_info.insert(
                    "end",
                    f"  Ec. (0) ← Ec. (0) + ({mult_txt}M) · Ec. ({op['fila_origen']})   "
                    f"[Eliminar {op['var_artificial']}]\n",
                )

        texto_info.config(state="disabled")

        for tab in res["iteraciones"]:
            num_it = tab["iteracion"]
            frame_it = tk.LabelFrame(
                frame_scrollable,
                text=f"Iteración = {num_it}",
                font=("Arial", 11, "bold"),
                fg="#1f77b4",
                padx=8,
                pady=6,
            )
            frame_it.pack(fill="x", pady=6)

            columnas = ["Ec #", "VB", "Z"] + tab["nombres_vars"] + ["Lado derecho", "Razón"]
            tabla_tree = ttk.Treeview(
                frame_it,
                columns=columnas,
                show="headings",
                height=len(tab["vars_basicas"]) + 1,
            )

            scroll_x = ttk.Scrollbar(
                frame_it, orient="horizontal", command=tabla_tree.xview
            )
            tabla_tree.configure(xscrollcommand=scroll_x.set)

            for col in columnas:
                tabla_tree.heading(col, text=col)
                ancho = (
                    55
                    if col in ["Ec #", "VB", "Z"]
                    else (120 if col == "Lado derecho" else 90)
                )
                tabla_tree.column(
                    col, width=ancho, minwidth=ancho, anchor="center", stretch=False
                )

            vals_f0 = (
                ["(0)", "Z", "-1"]
                + [t.formatear(usar_frac) for t in tab["fila_0_coefs"]]
                + [tab["fila_0_rhs"].formatear(usar_frac), "-"]
            )
            tabla_tree.insert("", "end", values=vals_f0)

            for i, r in enumerate(tab["filas_restricciones"]):
                vb = tab["vars_basicas"][i]
                coefs_txt = [formatear_numero(c, usar_frac) for c in r["coefs"]]
                rhs_txt = formatear_numero(r["b"], usar_frac)
                razon_txt = formatear_numero(tab["razones"][i], usar_frac)

                vals_fila = [f"({i+1})", vb, "0"] + coefs_txt + [rhs_txt, razon_txt]
                tabla_tree.insert("", "end", values=vals_fila)

            tabla_tree.pack(fill="x")
            scroll_x.pack(fill="x")

            tk.Label(
                frame_it,
                text=f"• Entrante: {tab['justificacion_entrante']}",
                justify="left",
                font=("Arial", 9),
                wraplength=980,
            ).pack(anchor="w", pady=(4, 1))

            tk.Label(
                frame_it,
                text=f"• Saliente: {tab['justificacion_saliente']}",
                justify="left",
                font=("Arial", 9),
                wraplength=980,
            ).pack(anchor="w", pady=(1, 2))

            if tab["var_entrante"] is not None and tab["var_saliente"] is not None:
                piv_txt = formatear_numero(tab["elemento_pivote"], usar_frac)
                ops_lineas = [
                    self._formatear_op_pivote(op, usar_frac)
                    for op in tab["operaciones_pivote"]
                ]
                detalle = (
                    f"• Pivote: {piv_txt} en fila ({tab['fila_pivote'] + 1}), columna {tab['var_entrante']}\n"
                    f"• Operaciones hacia Iteración {num_it + 1}:\n   "
                    + "\n   ".join(ops_lineas)
                )
                tk.Label(
                    frame_it, text=detalle, justify="left", font=("Consolas", 9)
                ).pack(anchor="w", pady=(2, 0))

        self._dibujar_resumen_solucion(frame_scrollable, res, usar_frac)

    def _crear_tabla_resumen(self, padre, titulo, columnas, filas, anchos):
        marco = tk.LabelFrame(
            padre, text=titulo, padx=8, pady=6, font=("Arial", 10, "bold")
        )
        fuente = tkfont.nametofont("TkDefaultFont")
        anchos_finales = []
        for idx, (col, ancho_base) in enumerate(zip(columnas, anchos)):
            ancho_contenido = max(
                [fuente.measure(str(fila[idx])) for fila in filas] + [fuente.measure(col)],
                default=0,
            ) + 26
            anchos_finales.append(max(ancho_base, ancho_contenido))

        alto_filas = min(max(len(filas), 3), 10)
        tree = ttk.Treeview(
            marco, columns=columnas, show="headings", height=alto_filas
        )
        for idx, (col, ancho) in enumerate(zip(columnas, anchos_finales)):
            es_ultima = idx == len(columnas) - 1
            tree.heading(col, text=col)
            tree.column(
                col,
                width=ancho,
                minwidth=ancho,
                anchor="center",
                stretch=es_ultima,
            )

        for fila in filas:
            tree.insert("", "end", values=fila)

        scroll_y = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
        scroll_x = ttk.Scrollbar(marco, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        scroll_x.pack(side="bottom", fill="x")
        scroll_y.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        return marco

    def _dibujar_resumen_solucion(self, padre, res, usar_frac):
        frame_res = tk.LabelFrame(
            padre,
            text="Resultado Final de la Optimización",
            padx=12,
            pady=10,
            font=("Arial", 11, "bold"),
        )
        frame_res.pack(fill="x", pady=10)

        estado = res["estado"]
        if estado in ("INFACTIBLE", "NO_ACOTADO", "LIMITE_ITERACIONES"):
            tk.Label(
                frame_res,
                text=res["mensaje_estado"],
                fg="#b21f2d" if estado == "INFACTIBLE" else "#856404",
                font=("Arial", 10, "bold"),
                wraplength=950,
                justify="left",
            ).pack(anchor="w")
            return

        z_txt = formatear_numero(res["valor_z"], usar_frac)
        tk.Label(
            frame_res,
            text=f"{res['mensaje_estado']}   |   Valor óptimo Z* = {z_txt}",
            fg="#1e7e34",
            font=("Arial", 11, "bold"),
            wraplength=950,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

        panel_tablas = tk.Frame(frame_res)
        panel_tablas.pack(fill="x", pady=4)
        panel_tablas.columnconfigure(0, weight=1)
        panel_tablas.columnconfigure(1, weight=1)

        sol_alt = res.get("solucion_alternativa")
        if sol_alt:
            cols_vars = ("Variable", "Valor óptimo", "Óptimo alternativo")
            filas_vars = [
                (
                    var,
                    formatear_numero(val, usar_frac),
                    formatear_numero(sol_alt.get(var, 0), usar_frac),
                )
                for var, val in res["solucion_x"].items()
            ]
            anchos_vars = (100, 120, 140)
        else:
            cols_vars = ("Variable", "Valor")
            filas_vars = [
                (var, formatear_numero(val, usar_frac))
                for var, val in res["solucion_x"].items()
            ]
            anchos_vars = (120, 150)

        tabla_vars = self._crear_tabla_resumen(
            panel_tablas,
            f"Variables de decisión ({len(filas_vars)})",
            cols_vars,
            filas_vars,
            anchos_vars,
        )

        if res["holguras_excesos"]:
            tabla_vars.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
            filas_holg = [
                (
                    h["restriccion"],
                    h["tipo"],
                    formatear_numero(h["valor"], usar_frac),
                )
                for h in res["holguras_excesos"]
            ]
            tabla_holg = self._crear_tabla_resumen(
                panel_tablas,
                f"Holguras / Excesos ({len(filas_holg)})",
                ("Restricción", "Tipo", "Valor"),
                filas_holg,
                (100, 120, 120),
            )
            tabla_holg.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        else:
            tabla_vars.grid(row=0, column=0, columnspan=2, sticky="nsew")

        if res["es_multiple"]:
            msg_mult = (
                f"Soluciones óptimas múltiples detectadas (variables no básicas con costo reducido 0: "
                f"{', '.join(res['vars_alternativas'])})."
            )
            if sol_alt:
                msg_mult += f" Vértice óptimo alternativo mostrado en la tabla de variables (con Z* = {z_txt})."
            tk.Label(
                frame_res,
                text=msg_mult,
                fg="#0056b3",
                font=("Arial", 9, "bold"),
                wraplength=950,
                justify="left",
            ).pack(anchor="w", pady=(8, 2))

        if res["es_degenerado"]:
            tk.Label(
                frame_res,
                text="Solución degenerada: al menos una variable básica vale 0 o hubo empate en razón mínima.",
                fg="#856404",
                font=("Arial", 9, "bold"),
                wraplength=950,
                justify="left",
            ).pack(anchor="w", pady=(4, 0))

    def _construir_sensibilidad(self, contenedor, res, usar_frac):
        sens = res.get("sensibilidad")
        if not sens:
            tk.Label(
                contenedor,
                text=res.get(
                    "mensaje_estado",
                    "El análisis de sensibilidad requiere una solución óptima factible.",
                ),
                font=("Arial", 10, "bold"),
                fg="#b21f2d",
            ).pack(pady=25)
            return

        def fmt(v):
            return formatear_numero(v, usar_frac) if v is not None else None

        def tabla(padre, titulo, columnas, filas, anchos):
            marco = tk.LabelFrame(padre, text=titulo, padx=6, pady=6, font=("Arial", 10, "bold"))
            marco.pack(fill="x", pady=6)

            fuente = tkfont.nametofont("TkDefaultFont")
            anchos_finales = []
            for idx, (col, ancho_base) in enumerate(zip(columnas, anchos)):
                ancho_contenido = max(
                    [fuente.measure(str(fila[idx])) for fila in filas] + [fuente.measure(col)],
                    default=0,
                ) + 28
                anchos_finales.append(max(ancho_base, ancho_contenido))

            tree = ttk.Treeview(
                marco, columns=columnas, show="headings", height=min(max(len(filas), 1), 10)
            )
            for idx, (col, ancho) in enumerate(zip(columnas, anchos_finales)):
                es_ultima = idx == len(columnas) - 1
                tree.heading(col, text=col)
                tree.column(
                    col,
                    width=ancho,
                    minwidth=ancho,
                    anchor="w" if ancho > 200 else "center",
                    stretch=es_ultima,
                )

            for fila in filas:
                tree.insert("", "end", values=fila)

            scroll_y = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
            scroll_x = ttk.Scrollbar(marco, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

            scroll_x.pack(side="bottom", fill="x")
            scroll_y.pack(side="right", fill="y")
            tree.pack(side="left", fill="both", expand=True)
            return tree

        canvas_s = tk.Canvas(contenedor, highlightthickness=0)
        barra_s = ttk.Scrollbar(contenedor, orient="vertical", command=canvas_s.yview)
        interior = tk.Frame(canvas_s)
        interior.bind(
            "<Configure>", lambda _e: canvas_s.configure(scrollregion=canvas_s.bbox("all"))
        )
        ventana_id = canvas_s.create_window((0, 0), window=interior, anchor="nw")
        canvas_s.bind(
            "<Configure>", lambda e: canvas_s.itemconfigure(ventana_id, width=e.width)
        )
        canvas_s.configure(yscrollcommand=barra_s.set)
        canvas_s.pack(side="left", fill="both", expand=True)
        barra_s.pack(side="right", fill="y")

        # 1. Restricciones: precio sombra + rango del lado derecho en la misma fila
        filas_r = []
        for ps, rb in zip(sens["precios_sombra"], sens["rangos_rhs"]):
            filas_r.append(
                (
                    ps["restriccion"],
                    f"{ps['signo_orig']} {fmt(ps['b_orig'])}",
                    fmt(ps["precio_sombra"]),
                    fmt(rb["minimo"]) or "-∞",
                    fmt(rb["maximo"]) or "+∞",
                    "Restricción no activa (holgura > 0)"
                    if ps["precio_sombra"] == 0
                    else f"Z cambia {fmt(ps['precio_sombra'])} por unidad extra de LD",
                )
            )
        tabla(
            interior,
            "1. Restricciones: precio sombra y rango de lado derecho (b_i)",
            ("Restricción", "LD actual", "Precio sombra", "b_i mínimo", "b_i máximo", "Interpretación"),
            filas_r,
            (80, 80, 95, 80, 80, 420),
        )

        # 2. Variables: valor, costo reducido y rango del coeficiente c_j
        rangos_c = {rc["variable"]: rc for rc in sens["rangos_coef_z"]}
        filas_v = []
        for cr in sens["costos_reducidos"]:
            rc = rangos_c.get(cr["variable"])
            filas_v.append(
                (
                    cr["variable"],
                    "Básica" if cr["es_basica"] else "No básica",
                    fmt(cr["valor_actual"]),
                    cr["costo_reducido"].formatear(usar_frac),
                    fmt(rc["valor_actual"]) if rc else "",
                    (fmt(rc["minimo"]) or "-∞") if rc else "",
                    (fmt(rc["maximo"]) or "+∞") if rc else "",
                    rc["nota"] if rc else cr["interpretacion"],
                )
            )
        tabla(
            interior,
            "2. Variables: costo reducido y rango de optimalidad de c_j",
            ("Variable", "Estado", "Valor", "Costo reducido", "c_j actual", "c_j mínimo", "c_j máximo", "Nota"),
            filas_v,
            (65, 75, 60, 95, 75, 75, 75, 480),
        )

        tk.Label(
            interior,
            text=(
                "Los rangos indican cuánto puede variar cada dato (uno a la vez) sin cambiar la base óptima. "
                "Dentro del rango de b_i el precio sombra se mantiene; dentro del rango de c_j la solución "
                "óptima (valores de X) no cambia, aunque Z sí."
            ),
            wraplength=900,
            justify="left",
            fg="#444",
        ).pack(anchor="w", pady=6)