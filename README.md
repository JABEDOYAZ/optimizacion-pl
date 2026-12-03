### Aplicación de Programación Lineal (Optimización I)
Aplicación de escritorio desarrollada en Python con interfaz gráfica nativa (**Tkinter**) para formular, validar y resolver problemas de Programación Lineal mediante el **Método Simplex de la Gran M** y el **Método Gráfico (2D)**, con aritmética exacta basada en fracciones, **Análisis de Sensibilidad** post-óptimo y exportación de reportes paso a paso a **PDF**.

Proyecto desarrollado para la asignatura **Optimización I** — Facultad de Ingeniería, Departamento de Ingeniería de Sistemas, **Universidad de Antioquia**.

---

#### Características Principales
* **Arquitectura Modular Consolidada:** Separación clara entre la aplicación principal (`app.pyw`), las vistas gráficas (`vistas.py`), el modelo y estandarización (`modelo_pl.py`), el motor matemático (`solver_gran_m.py`), el motor gráfico (`graph.py`) y la exportación de datos (`exportar_resultados.py`).
* **Interfaz Gráfica Guiada y Adaptable (Tkinter):** Flujo de formulación por etapas con desplazamiento vertical y horizontal para modelos de gran escala (hasta $30 \times 30$), barra de progreso con porcentaje en tiempo real durante la validación del modelo, edición dinámica sin reiniciar la aplicación y visualización de resultados en tres pestañas (*Solución / Paso a Paso*, *Método Gráfico* y *Análisis de Sensibilidad*).
* **Formulación Manual y Persistencia en JSON:** Permite ingresar modelos manualmente o importarlos desde archivos `.json` con validación de esquema, así como exportar el problema actual a `.json` para reutilizarlo.
* **Formatos Numéricos Flexibles:** Admite enteros (`5`), decimales con punto o coma (`0.1` / `0,1`) y fracciones (`1/10`), permitiendo alternar la visualización de tableros y resultados entre fracciones exactas y decimales.
* **Validación Estricta y Estandarización Automática:** Verificación de coeficientes no nulos en la función objetivo ($c_j \neq 0$), restricciones consistentes, normalización automática de lados derechos negativos ($b_i < 0$), desdoblamiento de variables libres ($X_j = X_j^+ - X_j^-$) y construcción de forma aumentada (holgura, exceso y artificiales).
* **Diagnóstico Completo y Tablas de Resultados:** Ejecución paso a paso (con operaciones elementales de Gauss-Jordan) o solución directa, aplicando regla de Bland ante degeneración, presentando las variables de decisión, vértices alternativos y holguras/excesos en tablas desplazables, e identificando **soluciones óptimas múltiples**, **soluciones degeneradas**, problemas **no acotados** y problemas **infactibles**.
* **Análisis de Sensibilidad Post-Óptimo:** Cálculo automático de **precios sombra**, **costos reducidos**, rangos de optimalidad para los coeficientes de la función objetivo ($c_j$) y rangos de factibilidad para los lados derechos ($b_i$), desplegados en tablas con ajuste automático de ancho y desplazamiento bidireccional.
* **Método Gráfico 2D ($n = 2$):** Renderizado con Matplotlib que muestra la región factible sombreada, rectas de restricción rotuladas, evaluación de vértices, segmento de óptimos múltiples y recta de isoutilidad/isocosto en el punto óptimo.
* **Exportación a PDF y Hojas de Cálculo:** Generación nativa (sin dependencias externas pesadas) de un informe `.pdf` con la forma aumentada, cada tablero e iteración del Simplex, el resultado final, el análisis de sensibilidad y el gráfico 2D incrustado (cuando $n = 2$), además de exportación de resultados a `.csv`, `.xlsx`, `.json` e imagen `.png` del gráfico.

---

#### Estructura del Proyecto
```text
optimizacion-pl/
├── app.pyw                 # Orquestador principal, ventana raíz y navegación entre vistas
├── vistas.py               # Interfaces de formulación, resultados, sensibilidad y exportación PDF
├── modelo_pl.py            # Aritética exacta (TerminoM), validaciones, JSON y estandarización
├── solver_gran_m.py        # Motor del Método Simplex de la Gran M y análisis de sensibilidad
├── exportar_resultados.py  # Exportación a CSV, Excel y JSON
├── ejemplos/               # Los 7 problemas de prueba del enunciado en JSON
├── graph.py                # Motor gráfico 2D (Matplotlib + NumPy)
├── requirements.txt        # Dependencias externas de Python
└── README.md               # Documentación de instalación y uso
```

---

#### Requisitos Previos
1. **Python 3.10 o superior.**
2. **Tkinter (paquete del sistema para interfaz gráfica):**
   * **Linux Mint / Ubuntu / Debian:**
     ```sh
     sudo apt update
     sudo apt install python3-tk -y
     ```
   * **Windows / macOS:** Viene incluido por defecto con el instalador oficial de Python.
3. **Dependencias externas de Python:** `numpy`, `matplotlib` y `pillow` (utilizada por Matplotlib para incrustar el gráfico JPEG al exportar a PDF).

---

#### Instalación
1. **Clonar el repositorio:**
   ```sh
   git clone [https://github.com/JABEDOYAZ/optimizacion-pl.git](https://github.com/JABEDOYAZ/optimizacion-pl.git)
   cd optimizacion-pl
   ```
2. **Crear y activar un entorno virtual:**
   * **En Linux Mint / macOS:**
     ```sh
     python3 -m venv venv
     source venv/bin/activate
     ```
   * **En Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
3. **Instalar las librerías requeridas:**
   ```sh
   pip install -r requirements.txt
   ```

---

#### Ejecución
Con el entorno virtual activo, ejecuta desde la raíz del proyecto:
* **En Linux / macOS:**
  ```sh
  python3 app.pyw
  ```
* **En Windows (PowerShell / CMD o doble clic sin consola):**
  ```powershell
  python app.pyw
  ```

---

#### Equipo de Desarrollo
* **Jonatan A. Bedoya Zapata**
* **Sergio Idárraga**
* **Jose Fernando Albornoz**