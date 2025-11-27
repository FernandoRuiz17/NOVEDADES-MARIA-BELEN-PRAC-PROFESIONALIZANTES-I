import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
from datetime import datetime

#CONFIGURACIÓN DE COLORES
COLOR_FONDO = "#f0f0f0"        # fondo
COLOR_BOTON = "#8B0000"        # Botones en rojo oscuro
COLOR_TEXTO_BTN = "white"      # Texto blanco en botones
COLOR_ENCABEZADO = "#555555"   # Gris oscuro para títulos

# 1. BASE DE DATOS Y LÓGICA (BACKEND)
# Función para establecer la conexión con el archivo de base de datos.
# SQLite es una base de datos local que no requiere servidor (ideal para este proyecto).
def conectar_db():
    return sqlite3.connect("novedades_maria_belen.db")

# Esta función se ejecuta al iniciar el programa.
# Su objetivo es verificar que las tablas existan; si no, las crea (CREATE TABLE IF NOT EXISTS).
def inicializar_db():
    conn = conectar_db()
    cursor = conn.cursor() # El cursor es la herramienta que nos permite ejecutar comandos SQL.
    
    # Tabla USUARIOS: Almacena las credenciales para el Login.
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT UNIQUE NOT NULL,
        contrasena TEXT NOT NULL
    )
    """)
    
    # Creamos un usuario 'admin' por defecto si no existe ninguno.
    # Esto asegura que siempre se pueda ingresar al sistema la primera vez.
    cursor.execute("SELECT * FROM usuarios WHERE usuario = 'admin'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO usuarios (usuario, contrasena) VALUES (?, ?)", ("admin", "1234"))

    # Tabla PRODUCTOS: Es la entidad "Maestra".
    # Guardamos los datos fijos del inventario y el 'stock_minimo' para las alertas.
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS productos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        codigo TEXT UNIQUE NOT NULL,
        nombre TEXT NOT NULL,
        precio REAL NOT NULL,
        stock INTEGER NOT NULL,
        stock_minimo INTEGER NOT NULL
    )
    """)

    # Tabla VENTAS: Es la entidad "Transaccional".
    # IMPORTANTE: Usamos FOREIGN KEY (Clave Foránea) para relacionar cada venta con un producto.
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ventas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha TEXT NOT NULL,
        id_producto INTEGER,
        cantidad INTEGER NOT NULL,
        total REAL NOT NULL,
        FOREIGN KEY (id_producto) REFERENCES productos(id)
    )
    """)
    
    conn.commit() # 'commit' confirma y guarda los cambios en el archivo.
    conn.close()  # Siempre cerramos la conexión para liberar memoria.

#Funciones CRUD de Productos (Create, Read, Update, Delete) ---

def db_agregar_producto(codigo, nombre, precio, stock, stock_minimo):
    conn = conectar_db()
    cursor = conn.cursor()
    try:
        # Usamos parámetros (?) en la consulta SQL para evitar errores y hackeos (Inyección SQL).
        cursor.execute("""
            INSERT INTO productos (codigo, nombre, precio, stock, stock_minimo)
            VALUES (?, ?, ?, ?, ?)
        """, (codigo, nombre, precio, stock, stock_minimo))
        conn.commit()
        return True, "Producto agregado correctamente."
    except sqlite3.IntegrityError:
        # Si intentan guardar un código que ya existe, SQLite da error y lo capturamos aquí.
        return False, "El código del producto ya existe."
    finally:
        conn.close()

def db_modificar_producto(id_prod, codigo, nombre, precio, stock, stock_minimo):
    conn = conectar_db()
    cursor = conn.cursor()
    try:
        # Actualizamos los datos del producto que coincida con el ID recibido.
        cursor.execute("""
            UPDATE productos 
            SET codigo=?, nombre=?, precio=?, stock=?, stock_minimo=?
            WHERE id=?
        """, (codigo, nombre, precio, stock, stock_minimo, id_prod))
        conn.commit()
        return True, "Producto modificado."
    except sqlite3.IntegrityError:
        return False, "Error: El nuevo código ya está en uso."
    finally:
        conn.close()

def db_eliminar_producto(id_prod):
    conn = conectar_db()
    cursor = conn.cursor()
    # Eliminamos físicamente el registro de la base de datos.
    cursor.execute("DELETE FROM productos WHERE id=?", (id_prod,))
    conn.commit()
    conn.close()

def db_listar_productos():
    conn = conectar_db()
    cursor = conn.cursor()
    # Seleccionamos TODOS los campos de la tabla productos para mostrarlos en la lista.
    cursor.execute("SELECT * FROM productos")
    datos = cursor.fetchall()
    conn.close()
    return datos

#Funciones de Ventas (Lógica Principal del Negocio)

def db_registrar_venta(id_prod, cantidad):
    conn = conectar_db()
    cursor = conn.cursor()
    
    # PASO 1: Consultar el stock actual del producto antes de vender.
    cursor.execute("SELECT precio, stock, nombre FROM productos WHERE id=?", (id_prod,))
    prod = cursor.fetchone()
    
    if not prod:
        conn.close()
        return False, "Producto no encontrado."
    
    precio_unitario, stock_actual, nombre_prod = prod
    
    # VALIDACIÓN: No permitir la venta si no hay suficiente mercadería.
    if stock_actual < cantidad:
        conn.close()
        return False, f"Stock insuficiente. Disponible: {stock_actual}"
    
    # PASO 2: Calcular el total monetario de la transacción.
    total = precio_unitario * cantidad
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S") # Obtenemos fecha y hora exacta.
    
    # PASO 3: Ejecutar la Transacción (Registrar Venta + Descontar Stock).
    try:
        # A) Insertar el registro en el historial de ventas.
        cursor.execute("INSERT INTO ventas (fecha, id_producto, cantidad, total) VALUES (?, ?, ?, ?)",
                       (fecha, id_prod, cantidad, total))
        
        # B) Actualizar (UPDATE) el stock en la tabla de productos (restar cantidad).
        nuevo_stock = stock_actual - cantidad
        cursor.execute("UPDATE productos SET stock=? WHERE id=?", (nuevo_stock, id_prod))
        
        conn.commit() # Guardamos ambos cambios a la vez.
        return True, "Venta registrada con éxito."
    except Exception as e:
        return False, f"Error al registrar: {e}"
    finally:
        conn.close()

def db_listar_ventas():
    conn = conectar_db()
    cursor = conn.cursor()
    # Usamos INNER JOIN para combinar las tablas 'Ventas' y 'Productos'.
    # Esto nos permite mostrar el NOMBRE del producto en lugar de solo su ID numérico.
    cursor.execute("""
        SELECT v.id, v.fecha, p.nombre, v.cantidad, v.total 
        FROM ventas v
        JOIN productos p ON v.id_producto = p.id
        ORDER BY v.id DESC
    """)
    datos = cursor.fetchall()
    conn.close()
    return datos

# 2. INTERFAZ GRÁFICA (FRONTEND - TKINTER)

class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema de Gestión - Novedades María Belén")
        self.geometry("900x650") # Tamaño de la ventana principal
        self.config(bg=COLOR_FONDO)
        self.withdraw() # Ocultamos la ventana principal hasta que el usuario se loguee correctamente.
        
        # Configuración de estilos globales (Theme) para que se vea más moderno.
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TFrame", background=COLOR_FONDO)
        style.configure("TLabel", background=COLOR_FONDO, foreground="black")
        style.configure("TButton", background=COLOR_BOTON, foreground=COLOR_TEXTO_BTN, font=('Arial', 10, 'bold'))
        style.map("TButton", background=[('active', '#5a0000')]) # Cambio de color al pasar el mouse.
        
        self.mostrar_login()

    #PANTALLA DE LOGIN
    def mostrar_login(self):
        # Toplevel crea una ventana secundaria flotante (Pop-up).
        self.ventana_login = tk.Toplevel(self)
        self.ventana_login.title("Acceso al Sistema")
        self.ventana_login.geometry("350x250")
        self.ventana_login.config(bg=COLOR_FONDO)
        self.ventana_login.resizable(False, False)
        
        tk.Label(self.ventana_login, text="INICIAR SESIÓN", font=("Arial", 14, "bold"), 
                 bg=COLOR_FONDO, fg=COLOR_ENCABEZADO).pack(pady=20)
        
        frame = tk.Frame(self.ventana_login, bg=COLOR_FONDO)
        frame.pack(pady=10)
        
        # Campos de entrada de texto (Entry)
        tk.Label(frame, text="Usuario:", bg=COLOR_FONDO).grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.entry_user = tk.Entry(frame)
        self.entry_user.grid(row=0, column=1, padx=5, pady=5)
        
        tk.Label(frame, text="Contraseña:", bg=COLOR_FONDO).grid(row=1, column=0, padx=5, pady=5, sticky="e")
        self.entry_pass = tk.Entry(frame, show="*") # 'show="*"' oculta la contraseña mientras se escribe.
        self.entry_pass.grid(row=1, column=1, padx=5, pady=5)
        
        btn_ingresar = tk.Button(self.ventana_login, text="INGRESAR", bg=COLOR_BOTON, fg=COLOR_TEXTO_BTN,
                                 command=self.verificar_credenciales, font=("Arial", 10, "bold"), relief="flat")
        btn_ingresar.pack(pady=20, ipadx=20)
        
        # Si cierran la ventana de login sin entrar, cerramos toda la aplicación.
        self.ventana_login.protocol("WM_DELETE_WINDOW", self.destroy)

    def verificar_credenciales(self):
        usu = self.entry_user.get()
        contra = self.entry_pass.get()
        
        conn = conectar_db()
        cursor = conn.cursor()
        # Buscamos en la tabla usuarios si coinciden los datos ingresados.
        cursor.execute("SELECT * FROM usuarios WHERE usuario=? AND contrasena=?", (usu, contra))
        if cursor.fetchone():
            conn.close()
            self.ventana_login.destroy() # Destruimos el login.
            self.deiconify() # Mostramos la ventana principal.
            self.construir_interfaz() # Construimos el contenido del sistema.
        else:
            conn.close()
            messagebox.showerror("Error", "Usuario o contraseña incorrectos")

    #PANTALLA PRINCIPAL
    def construir_interfaz(self):
        # 1. ENCABEZADO: Aquí cargamos los logos y el título.
        frame_header = tk.Frame(self, bg=COLOR_FONDO)
        frame_header.pack(fill="x", padx=10, pady=10)

        #Carga del Logo Facultad (Izquierda)
        try:
            # Tkinter lee archivos PNG directamente.
            self.img_facu = tk.PhotoImage(file="logo_facu.png")
            lbl_facu = tk.Label(frame_header, image=self.img_facu, bg=COLOR_FONDO)
            lbl_facu.pack(side="left", padx=10)
        except Exception:
            # Bloque Try-Except: Si la imagen no está en la carpeta, mostramos texto para que el programa no falle.
            lbl_facu = tk.Label(frame_header, text="[Logo Facu]", bg=COLOR_FONDO, fg="#888")
            lbl_facu.pack(side="left", padx=10)

        # Título Central
        lbl_titulo = tk.Label(frame_header, text="NOVEDADES MARÍA BELÉN\nSistema de Gestión de Stock", 
                              font=("Arial", 16, "bold"), bg=COLOR_FONDO, fg=COLOR_ENCABEZADO)
        lbl_titulo.pack(side="left", expand=True) # expand=True centra el título.

        # Carga del Logo Negocio (Derecha)
        try:
            self.img_negocio = tk.PhotoImage(file="logo_negocio.png")
            lbl_negocio = tk.Label(frame_header, image=self.img_negocio, bg=COLOR_FONDO)
            lbl_negocio.pack(side="right", padx=10)
        except Exception:
            lbl_negocio = tk.Label(frame_header, text="[Logo Negocio]", bg=COLOR_FONDO, fg="#888")
            lbl_negocio.pack(side="right", padx=10)

        # Separador visual
        ttk.Separator(self, orient='horizontal').pack(fill='x', padx=10, pady=5)

        # 2. PESTAÑAS (Notebook): Contenedor principal de las secciones.
        notebook = ttk.Notebook(self)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Pestaña 1: Productos
        tab_productos = ttk.Frame(notebook)
        notebook.add(tab_productos, text="  Gestión de Productos  ")
        self.construir_tab_productos(tab_productos)
        
        # Pestaña 2: Ventas
        tab_ventas = ttk.Frame(notebook)
        notebook.add(tab_ventas, text="  Registro de Ventas  ")
        self.construir_tab_ventas(tab_ventas)
        
        # Bind: Al cambiar de pestaña, ejecutamos 'actualizar_todo' para refrescar las tablas.
        notebook.bind("<<NotebookTabChanged>>", self.actualizar_todo)

    def actualizar_todo(self, event=None):
        self.cargar_lista_productos()
        self.cargar_lista_ventas()
        self.cargar_combo_productos() # Actualiza el desplegable de ventas con el nuevo stock.

    
    # LÓGICA DE LA PESTAÑA PRODUCTOS
    
    def construir_tab_productos(self, parent):
        # Panel Izquierdo: Formulario de carga.
        frame_form = tk.LabelFrame(parent, text="Datos del Producto", bg=COLOR_FONDO, fg=COLOR_ENCABEZADO)
        frame_form.pack(side="left", fill="y", padx=10, pady=10)
        
        # Variables de control de Tkinter vinculadas a los Entry.
        self.vars_prod = {
            "id": tk.StringVar(),
            "codigo": tk.StringVar(),
            "nombre": tk.StringVar(),
            "precio": tk.DoubleVar(),
            "stock": tk.IntVar(),
            "minimo": tk.IntVar()
        }
        
        campos = [
            ("Código:", self.vars_prod["codigo"]),
            ("Nombre:", self.vars_prod["nombre"]),
            ("Precio ($):", self.vars_prod["precio"]),
            ("Stock Actual:", self.vars_prod["stock"]),
            ("Stock Mínimo:", self.vars_prod["minimo"])
        ]
        
        # Generación automática de etiquetas y campos de entrada.
        for idx, (label, var) in enumerate(campos):
            tk.Label(frame_form, text=label, bg=COLOR_FONDO).pack(anchor="w", padx=10, pady=(10 if idx==0 else 5, 0))
            tk.Entry(frame_form, textvariable=var).pack(fill="x", padx=10, pady=2)
        
        # Botones de Acciones (Guardar, Modificar, Eliminar).
        frame_btns = tk.Frame(frame_form, bg=COLOR_FONDO)
        frame_btns.pack(pady=20, fill="x", padx=10)
        
        tk.Button(frame_btns, text="Guardar", bg=COLOR_BOTON, fg=COLOR_TEXTO_BTN, command=self.accion_guardar_prod).pack(fill="x", pady=2)
        tk.Button(frame_btns, text="Modificar Seleccionado", bg="#555555", fg="white", command=self.accion_modificar_prod).pack(fill="x", pady=2)
        tk.Button(frame_btns, text="Eliminar Seleccionado", bg="#555555", fg="white", command=self.accion_eliminar_prod).pack(fill="x", pady=2)
        tk.Button(frame_btns, text="Limpiar Campos", bg="white", fg="black", command=self.limpiar_form_prod).pack(fill="x", pady=10)

        # Panel Derecho: Tabla de visualización (Treeview).
        frame_tabla = tk.Frame(parent, bg=COLOR_FONDO)
        frame_tabla.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        cols = ("ID", "Código", "Nombre", "Precio", "Stock", "Mínimo")
        self.tree_prod = ttk.Treeview(frame_tabla, columns=cols, show="headings")
        
        # Configuración de columnas (Ancho y Alineación).
        for col in cols:
            self.tree_prod.heading(col, text=col)
            # Damos más ancho al Nombre para que se lea completo (ej: "Remera XXL").
            if col == "ID": ancho = 50
            elif col == "Nombre": ancho = 250 
            elif col == "Código": ancho = 100
            else: ancho = 80
            
            # 'anchor="center"' alinea el texto al centro de la celda.
            self.tree_prod.column(col, width=ancho, anchor="center")
            
        scrollbar = ttk.Scrollbar(frame_tabla, orient="vertical", command=self.tree_prod.yview)
        self.tree_prod.configure(yscroll=scrollbar.set)
        
        self.tree_prod.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Evento: Doble clic en una fila llama a 'seleccionar_producto_tabla'.
        self.tree_prod.bind("<Double-1>", self.seleccionar_producto_tabla)

    def cargar_lista_productos(self):
        # Limpiamos la tabla visualmente antes de volver a llenarla.
        for item in self.tree_prod.get_children():
            self.tree_prod.delete(item)
        
        datos = db_listar_productos()
        for fila in datos:
            # fila: id, codigo, nombre, precio, stock, minimo
            stock_actual = fila[4]
            stock_min = fila[5]
            
            item_id = self.tree_prod.insert("", "end", values=fila)
            
            # SISTEMA DE ALERTAS: Si el stock actual es menor o igual al mínimo, cambiamos el color.
            if stock_actual <= stock_min:
                self.tree_prod.item(item_id, tags=("alerta",))
        
        # Definimos el color rojo claro para la etiqueta 'alerta'.
        self.tree_prod.tag_configure("alerta", background="#ffcccc")

    def accion_guardar_prod(self):
        # Validamos que los datos sean correctos antes de enviar a la DB.
        cod = self.vars_prod["codigo"].get()
        nom = self.vars_prod["nombre"].get()
        try:
            pre = float(self.vars_prod["precio"].get())
            sto = int(self.vars_prod["stock"].get())
            min_ = int(self.vars_prod["minimo"].get())
        except ValueError:
            messagebox.showwarning("Error", "Precio y Stocks deben ser números.")
            return

        if not cod or not nom:
            messagebox.showwarning("Error", "Código y Nombre son obligatorios.")
            return

        ok, msg = db_agregar_producto(cod, nom, pre, sto, min_)
        if ok:
            messagebox.showinfo("Éxito", msg)
            self.limpiar_form_prod()
            self.cargar_lista_productos()
        else:
            messagebox.showerror("Error", msg)

    def seleccionar_producto_tabla(self, event):
        sel = self.tree_prod.selection()
        if not sel: return
        item = self.tree_prod.item(sel[0])
        valores = item['values']
        # Al hacer doble clic, rellenamos el formulario con los datos de esa fila.
        self.vars_prod["id"].set(valores[0])
        self.vars_prod["codigo"].set(valores[1])
        self.vars_prod["nombre"].set(valores[2])
        self.vars_prod["precio"].set(valores[3])
        self.vars_prod["stock"].set(valores[4])
        self.vars_prod["minimo"].set(valores[5])

    def accion_modificar_prod(self):
        id_p = self.vars_prod["id"].get()
        if not id_p:
            messagebox.showwarning("Atención", "Doble clic en la tabla para seleccionar un producto.")
            return
        
        try:
            ok, msg = db_modificar_producto(
                id_p,
                self.vars_prod["codigo"].get(),
                self.vars_prod["nombre"].get(),
                float(self.vars_prod["precio"].get()),
                int(self.vars_prod["stock"].get()),
                int(self.vars_prod["minimo"].get())
            )
            if ok:
                messagebox.showinfo("Éxito", msg)
                self.limpiar_form_prod()
                self.cargar_lista_productos()
            else:
                messagebox.showerror("Error", msg)
        except ValueError:
            messagebox.showwarning("Error", "Verifique los campos numéricos.")

    def accion_eliminar_prod(self):
        id_p = self.vars_prod["id"].get()
        if not id_p:
            messagebox.showwarning("Atención", "Seleccione un producto primero.")
            return
        
        if messagebox.askyesno("Confirmar", "¿Seguro que desea eliminar este producto?"):
            db_eliminar_producto(id_p)
            self.limpiar_form_prod()
            self.cargar_lista_productos()

    def limpiar_form_prod(self):
        self.vars_prod["id"].set("")
        self.vars_prod["codigo"].set("")
        self.vars_prod["nombre"].set("")
        self.vars_prod["precio"].set(0.0)
        self.vars_prod["stock"].set(0)
        self.vars_prod["minimo"].set(0)

    
    # LÓGICA DE LA PESTAÑA VENTAS
    
    def construir_tab_ventas(self, parent):
        frame_venta = tk.LabelFrame(parent, text="Registrar Salida de Mercadería", bg=COLOR_FONDO, fg=COLOR_ENCABEZADO)
        frame_venta.pack(side="top", fill="x", padx=10, pady=10)
        
        tk.Label(frame_venta, text="Seleccionar Producto:", bg=COLOR_FONDO).grid(row=0, column=0, padx=10, pady=10)
        
        # Combobox: Lista desplegable para facilitar la búsqueda de productos.
        self.combo_prods = ttk.Combobox(frame_venta, width=40, state="readonly")
        self.combo_prods.grid(row=0, column=1, padx=10, pady=10)
        
        tk.Label(frame_venta, text="Cantidad:", bg=COLOR_FONDO).grid(row=0, column=2, padx=10, pady=10)
        self.var_cantidad_venta = tk.IntVar(value=1)
        tk.Entry(frame_venta, textvariable=self.var_cantidad_venta, width=10).grid(row=0, column=3, padx=10, pady=10)
        
        btn_vender = tk.Button(frame_venta, text="REGISTRAR VENTA", bg=COLOR_BOTON, fg=COLOR_TEXTO_BTN,
                               command=self.accion_registrar_venta)
        btn_vender.grid(row=0, column=4, padx=20, pady=10)
        
        # Panel Historial de Ventas
        frame_historial = tk.LabelFrame(parent, text="Historial de Ventas", bg=COLOR_FONDO, fg=COLOR_ENCABEZADO)
        frame_historial.pack(side="bottom", fill="both", expand=True, padx=10, pady=10)
        
        cols_v = ("ID", "Fecha", "Producto", "Cantidad", "Total ($)")
        self.tree_ventas = ttk.Treeview(frame_historial, columns=cols_v, show="headings")
        
        for col in cols_v:
            self.tree_ventas.heading(col, text=col)
            if col == "Producto": w = 300
            elif col == "Fecha": w = 150
            else: w = 80
            # Centrado de columnas
            self.tree_ventas.column(col, width=w, anchor="center")
            
        scrollbar_v = ttk.Scrollbar(frame_historial, orient="vertical", command=self.tree_ventas.yview)
        self.tree_ventas.configure(yscroll=scrollbar_v.set)
        
        self.tree_ventas.pack(side="left", fill="both", expand=True)
        scrollbar_v.pack(side="right", fill="y")

    def cargar_combo_productos(self):
        # Llenamos el ComboBox con el formato: "ID - Nombre (Stock) - Precio".
        # Esto ayuda a visualizar cuánto stock queda antes de elegir.
        datos = db_listar_productos()
        lista_combo = []
        self.mapa_productos = {} # Diccionario auxiliar para obtener el ID real basado en el texto seleccionado.
        
        for d in datos:
            texto = f"{d[0]} - {d[2]} (Stock: {d[4]}) - ${d[3]}"
            lista_combo.append(texto)
            self.mapa_productos[texto] = d[0] # Guardamos la relación Texto -> ID.
            
        self.combo_prods['values'] = lista_combo

    def accion_registrar_venta(self):
        seleccion = self.combo_prods.get()
        if not seleccion:
            messagebox.showwarning("Error", "Seleccione un producto.")
            return
        
        try:
            cantidad = self.var_cantidad_venta.get()
            if cantidad <= 0:
                messagebox.showwarning("Error", "La cantidad debe ser mayor a 0.")
                return
        except ValueError:
            messagebox.showwarning("Error", "Cantidad inválida.")
            return

        # Recuperamos el ID del producto usando el mapa auxiliar.
        id_prod = self.mapa_productos[seleccion]
        
        # Llamamos a la lógica del Backend.
        ok, msg = db_registrar_venta(id_prod, cantidad)
        if ok:
            messagebox.showinfo("Venta", msg)
            self.var_cantidad_venta.set(1)
            self.combo_prods.set("")
            self.actualizar_todo() # Importante: Refrescar para ver el stock actualizado.
        else:
            messagebox.showerror("Error", msg)

    def cargar_lista_ventas(self):
        for item in self.tree_ventas.get_children():
            self.tree_ventas.delete(item)
        datos = db_listar_ventas()
        for fila in datos:
            self.tree_ventas.insert("", "end", values=fila)


# 3. EJECUCIÓN DEL PROGRAMA

if __name__ == "__main__":
    # 1. Aseguramos que la base de datos exista.
    inicializar_db() 
    
    # 2. Arrancamos la interfaz gráfica.
    app = Aplicacion()
    app.mainloop()