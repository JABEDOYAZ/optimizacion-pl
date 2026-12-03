import sys
from importlib import import_module
import tkinter as tk
from tkinter import filedialog, messagebox

try:
    plt = import_module("matplotlib.pyplot")
except ImportError:
    plt = None

from modelo_pl import generar_json_modelo
from vistas import VistaFormulacion, VistaResultados


class AplicacionPL:
    def __init__(self, root):
        self.root = root
        self.root.title("Aplicación de Programación Lineal - Gran M")
        self.root.geometry("1120x760")
        self.root.protocol("WM_DELETE_WINDOW", self.al_cerrar)

        self.tipo_obj_var = tk.StringVar(value="MAXIMIZAR")
        self.n_vars_var = tk.IntVar(value=2)
        self.m_cons_var = tk.IntVar(value=3)
        self.permitir_neg_var = tk.BooleanVar(value=False)
        self.modo_sol_var = tk.StringVar(value="Paso a paso")
        self.fracciones_var = tk.BooleanVar(value=True)
        self.modelo_actual = None

        self.contenedor_principal = tk.Frame(self.root, padx=15, pady=15)
        self.contenedor_principal.pack(fill="both", expand=True)

        self.mostrar_vista_formulacion()

    def limpiar_contenedor(self):
        self.root.unbind_all("<Button-4>")
        self.root.unbind_all("<Button-5>")
        self.root.unbind_all("<MouseWheel>")
        for widget in self.contenedor_principal.winfo_children():
            widget.destroy()

    def al_cerrar(self):
        if plt is not None:
            plt.close("all")
        self.root.quit()
        self.root.destroy()
        sys.exit(0)

    def mostrar_vista_formulacion(self):
        self.limpiar_contenedor()
        VistaFormulacion(self.contenedor_principal, self)

    def mostrar_vista_resultados(self):
        self.limpiar_contenedor()
        VistaResultados(self.contenedor_principal, self)

    def guardar_json(self):
        if not self.modelo_actual:
            messagebox.showwarning("Sin modelo", "No hay un modelo válido para guardar.")
            return
        ruta = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("Archivos JSON", "*.json")],
            initialfile="modelo_programacion_lineal.json",
        )
        if ruta:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(generar_json_modelo(self.modelo_actual))
            messagebox.showinfo("Guardado", "El problema se guardó en formato JSON.")


if __name__ == "__main__":
    root = tk.Tk()
    app = AplicacionPL(root)
    root.mainloop()
