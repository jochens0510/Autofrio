import streamlit as st
import sqlite3
import pandas as pd
# CORRECCIÓN: Se agrega timedelta para la lógica del dashboard
from datetime import datetime, timedelta 
from pathlib import Path
import bcrypt 
import os 
import base64 

# === CORRECCIÓN: IMPORTACIÓN DEL MÓDULO DE RECEPCIÓN (USANDO MODULO_RECEPCION) ===
# Se asume que el archivo modulo_recepcion.py está en la carpeta pages/
try:
    # Esto asume que tienes un archivo pages/modulo_recepcion.py
    from pages.modulo_recepcion import module_recepcion
except ImportError:
    # Definir un placeholder si no existe para evitar errores fatales.
    def module_recepcion():
        st.error("❌ ERROR: No se pudo encontrar 'modulo_recepcion.py'.")
        st.warning("Verifica que el archivo esté en la carpeta `pages/` y que se llame `modulo_recepcion.py`.")
# =================================================================================

# --- Estilos CSS (Requerimiento: Eliminar navegación multipágina) ---
hide_st_page_style = """
<style>
/* Oculta la navegación multipágina en la barra lateral */
div[data-testid="stSidebarNav"] {
    display: none;
}
</style>
"""

# --- Configuración Global ---
DB_FILE = 'checklist_data.db'
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True) 
LOGO_FILE = "logo.png" 

# --- Utilidades de Seguridad ---
def hash_password(password):
    """Genera un hash bcrypt de la contraseña."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def check_password(password, hashed_password):
    """Verifica si la contraseña coincide con el hash almacenado."""
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))
    except ValueError:
        return False

# --- Constante para mapear claves de BD a nombres de fallas/diagnóstico ---
CHECKLIST_MAP = {
    'gen_rayones': 'Rayones/Abolladuras', 'gen_micas': 'Micas/Faros', 'gen_vidrios': 'Vidrios/Parabrisas', 
    'gen_tapiceria': 'Tapicería/Interiores', 'motor_aceite': 'Nivel de Aceite Motor', 'motor_refrigerante': 'Nivel de Refrigerante', 
    'motor_fugas': 'Fugas en Motor', 'frenos_pastillas': 'Pastillas de Freno', 'frenos_calibracion': 'Calibración de Frenos',
    'susp_amortiguadores': 'Amortiguadores', 'dir_nivel_aceite': 'Nivel de Aceite Dirección', 'dir_fugas': 'Fugas en Dirección', 
    'tren_rotulas': 'Rótulas', 'tren_terminales': 'Terminales de Dirección', 'ac_funcionamiento': 'Funcionamiento del A/C', 
    'ac_filtro': 'Filtro del A/C', 'elec_luces_ext': 'Luces Exteriores', 'elec_luces_int': 'Luces Interiores', 
    'elec_bateria': 'Estado de la Batería',
}

# --- Funciones de Base de Datos y Inicialización ---

def init_db():
    """Inicializa la BD, crea tablas y asegura las columnas dinámicas (estado, diagnósticos y observaciones)."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            
            # 1. Tabla de Inspecciones (asegura que tenga estado y diagnóstico mecánico)
            c.execute('''
                CREATE TABLE IF NOT EXISTS inspections (
                    id INTEGER PRIMARY KEY, client_id INTEGER, fecha TEXT, tecnico TEXT, vehiculo_marca TEXT, 
                    vehiculo_modelo TEXT, vehiculo_ano INTEGER, vehiculo_placa TEXT, vehiculo_kilometraje INTEGER,
                    gen_rayones TEXT, gen_rayones_obs TEXT, gen_micas TEXT, gen_micas_obs TEXT, 
                    gen_vidrios TEXT, gen_vidrios_obs TEXT, gen_tapiceria TEXT, gen_tapiceria_obs TEXT,
                    foto_odometro TEXT, foto_frente TEXT, foto_izquierda TEXT, foto_derecha TEXT, foto_trasera TEXT, foto_interior TEXT,
                    motor_aceite TEXT, motor_aceite_obs TEXT, motor_refrigerante TEXT, motor_refrigerante_obs TEXT, motor_fugas TEXT, motor_fugas_obs TEXT,
                    frenos_pastillas TEXT, frenos_pastillas_obs TEXT, frenos_calibracion TEXT, frenos_calibracion_obs TEXT,
                    susp_amortiguadores TEXT, susp_amortiguadores_obs TEXT, dir_nivel_aceite TEXT, dir_nivel_aceite_obs TEXT, dir_fugas TEXT, dir_fugas_obs TEXT,
                    tren_rotulas TEXT, tren_rotulas_obs TEXT, tren_terminales TEXT, tren_terminales_obs TEXT,
                    ac_funcionamiento TEXT, ac_funcionamiento_obs TEXT, ac_filtro TEXT, ac_filtro_obs TEXT,
                    elec_luces_ext TEXT, elec_luces_ext_obs TEXT, elec_luces_int TEXT, elec_luces_int_obs TEXT, elec_bateria TEXT, elec_bateria_obs TEXT,
                    observaciones_generales TEXT, FOREIGN KEY (client_id) REFERENCES clients (id)
                )
            ''')
            
            # Asegurar columnas dinámicas
            c.execute("PRAGMA table_info(inspections)")
            columns = [col[1] for col in c.fetchall()]
            if 'estado' not in columns:
                c.execute("ALTER TABLE inspections ADD COLUMN estado TEXT DEFAULT 'Revisión en Mecánico'")
            if 'diagnostico_mecanico_general' not in columns:
                c.execute("ALTER TABLE inspections ADD COLUMN diagnostico_mecanico_general TEXT")
            
            # Columna de Observación de Aprobación del Cliente
            if 'observacion_aprobacion_cliente' not in columns:
                c.execute("ALTER TABLE inspections ADD COLUMN observacion_aprobacion_cliente TEXT")

            # 2. Tabla de Ítems de Presupuesto
            c.execute('''
                CREATE TABLE IF NOT EXISTS budget_items (
                    id INTEGER PRIMARY KEY,
                    inspection_id INTEGER,
                    tipo TEXT, 
                    descripcion TEXT,
                    costo REAL,
                    FOREIGN KEY (inspection_id) REFERENCES inspections (id)
                )
            ''')

            # Tablas de Clientes y Usuarios (existentes)
            c.execute('''CREATE TABLE IF NOT EXISTS clients (id INTEGER PRIMARY KEY, nombre_apellido TEXT, telefono TEXT, email TEXT, instagram TEXT)''')
            c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, nombre_apellido TEXT, usuario TEXT UNIQUE, clave TEXT, permiso TEXT)''')
            
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al inicializar la base de datos: {e}")
        return False

def insert_initial_users():
    """Inserta usuarios iniciales si la tabla está vacía."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM users")
            if c.fetchone()[0] == 0:
                initial_users = [
                    ('Jose Manuel Salazar', 'jmsalazar', hash_password('Jm1234567*'), 'Administrador'),
                    ('Humberto Moreno', 'hmoreno', hash_password('Hm1234567*'), 'Administrador'),
                    ('Rafael', 'rafael', hash_password('R1234567*'), 'Supervision'), 
                    ('Secretaria', 'secretaria', hash_password('S1234567*'), 'Recepcion'), # Rol de Secretaria/Administrativo
                    ('Mecanico Jefe', 'mecanico', hash_password('T1234567*'), 'Taller') 
                ]
                c.executemany("INSERT INTO users (nombre_apellido, usuario, clave, permiso) VALUES (?, ?, ?, ?)", initial_users)
                conn.commit()
    except Exception:
        pass

def check_login(username, password):
    """Verifica credenciales."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("SELECT nombre_apellido, clave, permiso FROM users WHERE usuario = ?", (username,))
            result = c.fetchone()
        if result:
            nombre_apellido, hashed_password, permiso = result
            if check_password(password, hashed_password):
                return nombre_apellido, permiso
        return None 
    except Exception:
        return None

def update_mechanic_diagnosis_and_status(inspection_id, diagnosis_text, new_status):
    """Guarda el diagnóstico general del mecánico y actualiza el estado."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute(
                "UPDATE inspections SET estado = ?, diagnostico_mecanico_general = ? WHERE id = ?", 
                (new_status, diagnosis_text, inspection_id)
            )
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al guardar diagnóstico y actualizar estado de la inspección {inspection_id}: {e}")
        return False

def update_inspection_status(inspection_id, new_status):
    """Actualiza solo el estado de una inspección (OS) específica."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("UPDATE inspections SET estado = ? WHERE id = ?", (new_status, inspection_id))
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al actualizar el estado de la inspección {inspection_id}: {e}")
        return False

def update_admin_approval_and_status(inspection_id, client_obs, new_status):
    """Guarda la observación de aprobación del cliente y actualiza el estado a Ejecutar."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute(
                "UPDATE inspections SET estado = ?, observacion_aprobacion_cliente = ? WHERE id = ?", 
                (new_status, client_obs, inspection_id)
            )
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al guardar la observación de aprobación y actualizar estado de la inspección {inspection_id}: {e}")
        return False

def save_budget_item(inspection_id, item_type, description, cost):
    """Guarda un ítem de presupuesto para una OS."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute(
                "INSERT INTO budget_items (inspection_id, tipo, descripcion, costo) VALUES (?, ?, ?, ?)",
                (inspection_id, item_type, description, cost)
            )
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al guardar el ítem de presupuesto: {e}")
        return False
        
def get_budget_items(inspection_id):
    """Obtiene los ítems de presupuesto para una OS."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            # Seleccionamos todos los campos para poder manejar el ID internamente
            df = pd.read_sql_query("SELECT id, tipo, descripcion, costo FROM budget_items WHERE inspection_id = ?", conn, params=(inspection_id,))
            return df
    except Exception:
        return pd.DataFrame(columns=['id', 'tipo', 'descripcion', 'costo'])

def get_inspection_details(inspection_id):
    """Obtiene todos los datos de la inspección por su ID."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = f"""
                SELECT i.*, c.nombre_apellido
                FROM inspections i
                JOIN clients c ON i.client_id = c.id
                WHERE i.id = ?
            """
            df = pd.read_sql_query(query, conn, params=(inspection_id,))
            if df.empty:
                return None
            return df.iloc[0].to_dict()
    except Exception:
        return None
        
def delete_budget_item(item_id):
    """Elimina un ítem de presupuesto por su ID."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("DELETE FROM budget_items WHERE id = ?", (item_id,))
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al eliminar el ítem de presupuesto {item_id}: {e}")
        return False

def get_active_inspections(status_list=None):
    """Busca las inspecciones filtradas por estado."""
    if status_list is None:
        status_filter = ""
        status_list = []
    else:
        status_placeholders = ','.join(['?'] * len(status_list))
        status_filter = f"WHERE i.estado IN ({status_placeholders})"
    
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = f"""
                SELECT 
                    i.id, 
                    i.vehiculo_placa, 
                    i.vehiculo_marca, 
                    i.vehiculo_modelo, 
                    c.nombre_apellido,
                    i.estado
                FROM inspections i
                JOIN clients c ON i.client_id = c.id
                {status_filter}
                ORDER BY i.fecha DESC
                LIMIT 50 
            """
            df = pd.read_sql_query(query, conn, params=status_list)
            df['display_name'] = df.apply(lambda row: f"OS ID: {row['id']} - {row['vehiculo_placa']} ({row['vehiculo_marca']} {row['vehiculo_modelo']}) - Cliente: {row['nombre_apellido']} - Estado: {row['estado']}", axis=1)
            return df
    except Exception as e:
        st.error(f"Error al listar inspecciones: {e}")
        return pd.DataFrame()

# --- Nuevas Funciones para el Dashboard ---

def get_os_status_counts():
    """Cuenta la cantidad de OS por estado."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = "SELECT estado, COUNT(id) FROM inspections GROUP BY estado"
            df = pd.read_sql_query(query, conn)
            counts = df.set_index('estado')['COUNT(id)'].to_dict()
            # Asegurar que los estados clave estén presentes, aunque sea con 0
            key_statuses = {'Revisión en Mecánico', 'Pendiente por Aprobación', 'Ejecutar', 'Control de Calidad', 'Finalizada'}
            for status in key_statuses:
                if status not in counts:
                    counts[status] = 0
            return counts
    except Exception:
        return {}

def get_budget_totals_by_date(start_date, end_date):
    """
    Obtiene los costos totales de presupuesto por tipo ('Actividad', 'Producto', 'Otro')
    para las inspecciones creadas dentro del rango de fechas (i.fecha).
    """
    try:
        with sqlite3.connect(DB_FILE) as conn:
            # Utilizamos SUBSTR para extraer la fecha (YYYY-MM-DD) de la columna 'fecha'
            query = """
                SELECT 
                    bi.tipo,
                    SUM(bi.costo) AS total_costo
                FROM budget_items bi
                JOIN inspections i ON bi.inspection_id = i.id
                WHERE SUBSTR(i.fecha, 1, 10) BETWEEN ? AND ?
                GROUP BY bi.tipo
            """
            df = pd.read_sql_query(query, conn, params=(start_date, end_date))
            
            # Pivotear el resultado para tener 'Actividad' y 'Producto' como elementos
            totals = df.set_index('tipo')['total_costo'].to_dict()
            
            return {
                'Actividad': totals.get('Actividad', 0.0),
                'Producto': totals.get('Producto', 0.0),
                'Otro': totals.get('Otro', 0.0)
            }
    except Exception:
        return {'Actividad': 0.0, 'Producto': 0.0, 'Otro': 0.0}

# --- Fin de Nuevas Funciones para el Dashboard ---

# Omitiendo list_taller_uploads y handle_file_upload por brevedad, asumiendo que ya existen

@st.cache_data
def get_image_base64(image_path):
    """Convierte la imagen a base64 para incrustarla en CSS/HTML."""
    try:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    except FileNotFoundError:
        return "" 

def display_sidebar_logo():
    """Muestra el logo centrado en la parte superior del sidebar."""
    base64_img = get_image_base64(LOGO_FILE)
    if base64_img:
        st.sidebar.markdown(
            f"""
            <div style="text-align: center; margin-bottom: 20px;">
                <img src="data:image/png;base64,{base64_img}" width="150" style="max-width: 100%; height: auto; border-radius: 5px;">
            </div>
            """, 
            unsafe_allow_html=True
        )
    else:
        st.sidebar.caption("Logo no disponible.")


def hide_sidebar_css():
    """Inyecta CSS para ocultar completamente el sidebar en la pantalla de Login."""
    hide_style = """
        <style>
        section[data-testid="stSidebar"] {
            display: none !important;
        }
        [data-testid="collapsed-sidebar"] {
            display: none !important;
        }
        </style>
    """
    st.markdown(hide_style, unsafe_allow_html=True)

def apply_scaling_css():
    """Inyecta CSS para reducir el tamaño de la aplicación al 75%."""
    scaling_style = """
        <style>
        .main {
            transform: scale(0.75);
            transform-origin: top left;
            width: 133.33%; 
            max-width: 133.33%;
        }
        div[data-testid="stVerticalBlock"] {
            padding-top: 0px !important;
        }
        </style>
    """
    st.markdown(scaling_style, unsafe_allow_html=True)

# --- Definición de Módulos (Funciones placeholder) ---
def module_admin_usuarios():
    st.title("🔑 Módulo Administrador de Usuarios")
    st.warning("⚠️ Contenido del módulo de Administrador de Usuarios.")

# =========================================================
# === MÓDULO DASHBOARD (NUEVO) ============================
# =========================================================

def module_dashboard():
    """Tablero de toma de decisiones que muestra estados de OS y análisis de costos."""
    st.title("📈 Dashboard Ejecutivo: Tablero de Decisiones")
    
    # --- 1. Resumen de Órdenes de Servicio (OS) por Estado ---
    st.header("1. Resumen de Órdenes de Servicio por Estado")
    
    status_counts = get_os_status_counts()
    
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    
    # Métrica de Conteo Total
    total_os = sum(status_counts.values())
    col1.metric("Total de OS Creadas", total_os)
    
    # Métricas de Estados Pendientes/Ejecución
    col2.info("OS Pendientes por Revisión")
    col2.metric("Revisión Mecánico", status_counts.get('Revisión en Mecánico', 0))
    
    col3.warning("OS Pendientes por Aprobación")
    col3.metric("Pendiente Aprobación", status_counts.get('Pendiente por Aprobación', 0))
    
    col4.success("OS En Ejecución")
    col4.metric("En Ejecución", status_counts.get('Ejecutar', 0))
    
    col5.info("OS en Control de Calidad")
    col5.metric("Control Calidad", status_counts.get('Control de Calidad', 0))

    col6.success("OS Finalizadas")
    col6.metric("Finalizadas", status_counts.get('Finalizada', 0))
    
    st.markdown("---")
    
    # --- 2. Análisis de Costos (Mano de Obra vs. Repuestos) ---
    st.header("2. Análisis de Costos (Mano de Obra vs. Repuestos)")
    
    # 2.1. Selector de Rango de Fechas
    today = datetime.now().date()
    
    date_options = {
        "Hoy": (today, today),
        "Ayer": (today - timedelta(days=1), today - timedelta(days=1)),
        "Últimos 7 Días": (today - timedelta(days=7), today),
        "Este Mes": (today.replace(day=1), today),
        "Mes Anterior": ((today.replace(day=1) - timedelta(days=1)).replace(day=1), today.replace(day=1) - timedelta(days=1)),
        "Día Específico": None 
    }
    
    selected_range_key = st.selectbox(
        "Selecciona un Rango de Fechas para el Análisis (Basado en la fecha de creación de la OS):", 
        list(date_options.keys()),
        key="dashboard_date_selector"
    )
    
    start_date_filter = None
    end_date_filter = None
    
    if selected_range_key == "Día Específico":
        specific_date = st.date_input("Selecciona el día específico:", today, key="dashboard_specific_date")
        start_date_filter = specific_date
        end_date_filter = specific_date
    else:
        start_date_filter, end_date_filter = date_options[selected_range_key]

    if start_date_filter and end_date_filter:
        
        # Formatear a string YYYY-MM-DD para la consulta SQL
        start_str = start_date_filter.strftime("%Y-%m-%d")
        end_str = end_date_filter.strftime("%Y-%m-%d")

        st.subheader(f"Totales entre {start_str} y {end_str}")
        
        # 2.2. Obtener y Mostrar Totales
        totals = get_budget_totals_by_date(start_str, end_str)
        
        cost_cols = st.columns(3)
        
        # Sumar todos los costos para el gran total
        grand_total = totals['Actividad'] + totals['Producto'] + totals['Otro']
        
        cost_cols[0].metric(
            "💰 Total General Presupuestado", 
            f"${grand_total:,.2f}"
        )
        
        cost_cols[1].metric(
            "🛠️ Mano de Obra (Actividad)", 
            f"${totals['Actividad']:,.2f}",
            delta_color="off"
        )

        cost_cols[2].metric(
            "📦 Repuestos Adquiridos (Producto)", 
            f"${totals['Producto']:,.2f}",
            delta_color="off"
        )
        
        if totals['Otro'] > 0:
            st.warning(f"Hay ${totals['Otro']:,.2f} en la categoría 'Otro'.")
        
        st.caption("Nota: Los montos reflejan los ítems presupuestados en inspecciones **creadas** en el rango de fechas seleccionado.")
        
    st.markdown("---")

# --- Fin de MÓDULO DASHBOARD (NUEVO) ---


# Omitiendo module_taller, module_supervisor, module_administracion por brevedad, asumiendo que ya existen

# =========================================================
# === MÓDULO MECÁNICO/TALLER (ASUMIDO RESTAURADO) ==========
# =========================================================

def module_taller():
    """Módulo Mecánico con selector de OS, visualización de fallas iniciales (no OK) y documentación, con opción de finalizar."""
    st.title("⚙️ Módulo Mecánico: Diagnóstico y Documentación")
    st.info(f"¡Bienvenido, {st.session_state.user_name} (Rol: {st.session_state.user_perm})! Documenta los hallazgos y cambia el estado a **Pendiente por Supervisión**.")

    # 1. Selector de Inspección (SOLO las OS en 'Revisión en Mecánico' o 'Ejecutar')
    status_filter = ['Revisión en Mecánico', 'Ejecutar']
    active_inspections_df = get_active_inspections(status_filter)
    
    if active_inspections_df.empty:
        st.warning("No hay OS pendientes por Revisión Mecánica o en estado Ejecutar.")
        return

    options = active_inspections_df['display_name'].tolist()
    option_to_placa = dict(zip(active_inspections_df['display_name'], active_inspections_df['vehiculo_placa']))
    option_to_id = dict(zip(active_inspections_df['display_name'], active_inspections_df['id']))
    
    selected_display = st.selectbox(
        "Selecciona una Orden de Servicio (OS) / Inspección activa",
        options,
        index=0, 
        key='taller_selected_os'
    )

    selected_placa = option_to_placa.get(selected_display)
    selected_id = option_to_id.get(selected_display)
    
    inspection_data = get_inspection_details(selected_id) 
        
    if inspection_data:
        st.session_state['current_placa'] = selected_placa
        st.session_state['current_inspection_id'] = selected_id
    else:
        st.error(f"Error al cargar los detalles de la inspección para la placa {selected_placa}.")
        return

    # 2. Mostrar Contenido
    placa = st.session_state['current_placa']
    current_status = inspection_data['estado']

    # Se agregó la información del cliente
    st.subheader(f"Vehículo: {inspection_data['vehiculo_marca']} {inspection_data['vehiculo_modelo']} (Placa: {placa}) | OS ID: {selected_id}")
    st.markdown(f"**Cliente:** {inspection_data.get('nombre_apellido')} | **Estado Actual:** **{current_status}**")
    st.markdown("---")
    
    if current_status == 'Ejecutar':
        st.success("Esta OS está en estado **Ejecutar**. Enfócate en la reparación y finaliza la tarea cuando esté lista.")
        
        # Muestra la observación del cliente
        client_obs = inspection_data.get('observacion_aprobacion_cliente')
        if client_obs:
            st.info(f"**Observación del Cliente al Aprobar:** *{client_obs}*")
        
        # Aquí podría ir la lógica para finalizar la ejecución de la tarea.
        if st.button("Finalizar Tarea Ejecutada (Ej. Cambiar a Control de Calidad)"):
             update_inspection_status(selected_id, 'Control de Calidad')
             if 'taller_selected_os' in st.session_state:
                del st.session_state['taller_selected_os']
             st.rerun()
        return # Sale del resto del flujo de diagnóstico

    # 2.1. Visualizar Fotos de Recepción
    st.header("📸 Fotos de Recepción (Estado inicial)")
    st.caption("Visualización de fotos de recepción (omitiendo código por brevedad).")
    st.markdown("---")
        
    # 3. Mostrar Hallazgos Pendientes de Diagnóstico y Trabajo (Lógica de Filtrado)
    st.header("📝 Hallazgos Pendientes de Diagnóstico y Trabajo")
    
    findings_list = []
    
    for db_key, display_name in CHECKLIST_MAP.items():
        status = inspection_data.get(db_key, 'N/A')
        observation_key = f"{db_key}_obs"
        observation = inspection_data.get(observation_key, '')
        
        # Criterio: Mostrar si es "Falla" O si es "OK" pero tiene observación no vacía
        if status == 'Falla' or (status == 'OK' and observation and observation.strip()):
            findings_list.append({
                'Item': display_name,
                'Estado Recepción': status,
                'Observación de Recepción': observation if observation else '(Sin observación)',
            })

    if findings_list:
        st.info("A continuación, se listan los ítems reportados como **Falla** o aquellos **OK** que tienen observaciones del técnico de recepción.")
        
        # Muestra la lista de hallazgos
        for i, finding in enumerate(findings_list):
            st.markdown(f"**{i+1}. {finding['Item']}**")
            col_status, col_obs = st.columns([1, 3])
            
            # Formato de estado visual
            status_text = f"**{finding['Estado Recepción']}**"
            if finding['Estado Recepción'] == 'Falla':
                col_status.error(status_text, icon="🚨")
            elif finding['Estado Recepción'] == 'OK':
                col_status.success(status_text, icon="👍")
            else:
                 col_status.warning(status_text)
                 
            col_obs.info(f"Obs. Recepción: {finding['Observación de Recepción']}")
            st.markdown("---")
            
    else:
        st.success("No se encontraron fallas o ítems con observaciones de la recepción. Proceda al Diagnóstico General.")

    st.markdown("---")
        
    # 4. Anexar Nueva Falla (Omitido por brevedad, se asume funcional)
    st.header("➕ Anexar Nueva Falla Encontrada")
    st.caption("Formulario para anexar nuevas fallas (omitiendo código por brevedad).")
            
    st.markdown("---")
    
    # 5. Diagnóstico General y Finalización 
    st.header("📝 Diagnóstico General del Mecánico (Resumen Final)")
    
    # Intenta precargar el diagnóstico si ya existe
    default_diagnosis = inspection_data.get('diagnostico_mecanico_general', '') or ''
    
    mechanic_diagnosis = st.text_area(
        "Diagnóstico General del Mecánico (Obligatorio para finalizar):",
        key="mechanic_final_diagnosis",
        height=150,
        value=default_diagnosis
    )
    
    if st.button("✅ Finalizar Revisión Mecánica (Cambiar a Pendiente por Supervisión)", use_container_width=True, type="primary"):
        if not mechanic_diagnosis:
            st.warning("Debes ingresar un **Diagnóstico General** para finalizar y pasar al Supervisor.")
        else:
            if update_mechanic_diagnosis_and_status(selected_id, mechanic_diagnosis, 'Pendiente por Supervisión'):
                st.success(f"OS ID: {selected_id} cambiada a estado **'Pendiente por Supervisión'**.")
                if 'taller_selected_os' in st.session_state:
                    del st.session_state['taller_selected_os']
                st.rerun()

# =========================================================
# === MÓDULO SUPERVISOR (ASUMIDO RESTAURADO) ==============
# =========================================================

def module_supervisor():
    """Módulo Supervisor: Revisa documentación, presupuesta y cambia a 'Pendiente por Aprobación' o da seguimiento a 'Ejecutar'."""
    st.title("🛡️ Módulo Supervisor: Presupuesto, Aprobación y Seguimiento")
    st.info(f"¡Bienvenido, {st.session_state.user_name}! Revisa diagnósticos, prepara presupuestos o monitorea la ejecución.")

    # 1. Selector de Inspección
    status_filter = ['Revisión en Mecánico', 'Pendiente por Supervisión', 'Ejecutar', 'Pendiente por Aprobación']
    active_inspections_df = get_active_inspections(status_filter)
    
    if active_inspections_df.empty:
        st.warning("No hay OS pendientes por revisión, supervisión o ejecución.")
        return

    options = active_inspections_df['display_name'].tolist()
    option_to_id = dict(zip(active_inspections_df['display_name'], active_inspections_df['id']))
    
    selected_display = st.selectbox(
        "Selecciona una Orden de Servicio (OS) para Revisar/Seguimiento",
        options,
        index=0, 
        key='supervisor_selected_os'
    )
    
    selected_id = option_to_id.get(selected_display)
    
    if not selected_id:
        return

    inspection_data = get_inspection_details(selected_id) 
    placa = inspection_data['vehiculo_placa']
    current_status = inspection_data['estado']
    
    st.subheader(f"OS ID: {selected_id} | Placa: {placa} | Estado Actual: **{current_status}**")
    st.markdown(f"**Cliente:** {inspection_data.get('nombre_apellido')} | **Vehículo:** {inspection_data['vehiculo_marca']} {inspection_data['vehiculo_modelo']}")
    st.markdown("---")
    
    # Flujo de Ejecución (Seguimiento)
    if current_status == 'Ejecutar':
        st.success("Esta OS está en estado **Ejecutar**. Realiza seguimiento de la ejecución en el taller.")
        
        # Muestra la observación del cliente
        client_obs = inspection_data.get('observacion_aprobacion_cliente')
        if client_obs:
            st.info(f"**Observación del Cliente al Aprobar:** *{client_obs}*")
            
        budget_df = get_budget_items(selected_id)
        if not budget_df.empty:
             total_cost = budget_df['costo'].sum()
             st.metric("Presupuesto Aprobado (Ejecución)", f"${total_cost:,.2f}")
             with st.expander("Ver Detalles del Presupuesto"):
                 st.dataframe(budget_df.drop(columns=['id']).set_index('tipo'), use_container_width=True)
        else:
             st.warning("No hay presupuesto cargado para esta OS en ejecución.")
        st.markdown("---")
        return

    # Flujo de Presupuesto (Solo para 'Pendiente por Supervisión' o 'Revisión en Mecánico')
    
    # 2. Visualizar Diagnóstico Textual del Mecánico (RESTAURADO)
    st.header("📝 Diagnóstico General del Mecánico")
    
    diagnosis_text = inspection_data.get('diagnostico_mecanico_general')
    if diagnosis_text:
        st.text_area("Resumen Diagnóstico Mecánico:", value=diagnosis_text, height=100, disabled=True, key='sup_diag_view')
    else:
        st.warning("⚠️ El Mecánico Jefe aún no ha completado el Diagnóstico General.")

    st.markdown("---")
        
    # 3. Creación de Presupuesto Preliminar (RESTAURADO)
    st.header("💵 Creación de Presupuesto Preliminar")
    
    budget_df = get_budget_items(selected_id)
    
    # 3.1 Data Editor para gestión del presupuesto
    edited_budget_df = st.data_editor(
        budget_df.drop(columns=['id'], errors='ignore') if 'id' in budget_df.columns else budget_df,
        column_config={
            "tipo": st.column_config.SelectboxColumn(
                "Tipo",
                options=['Actividad', 'Producto', 'Otro'],
                required=True,
                default='Actividad'
            ),
            "descripcion": st.column_config.TextColumn("Descripción del Ítem (Reparación/Pieza)", required=True),
            "costo": st.column_config.NumberColumn("Costo Preliminar ($)", format="$%.2f", required=True, min_value=0.00)
        },
        hide_index=True,
        num_rows="dynamic",
        key="supervisor_budget_editor"
    )
    
    # 3.2 Botón de Guardar/Actualizar
    if st.button("Guardar/Actualizar Ítems de Presupuesto", type="secondary", key="save_budget_items"):
        
        # Lógica para re-insertar o actualizar el presupuesto
        saved_success = True
        try:
            with sqlite3.connect(DB_FILE) as conn:
                c = conn.cursor()
                
                # 1. Eliminar todos los ítems existentes para esta inspección
                c.execute("DELETE FROM budget_items WHERE inspection_id = ?", (selected_id,))
                
                # 2. Re-insertar los ítems editados (incluyendo nuevos)
                for index, row in edited_budget_df.iterrows():
                    if not row['descripcion'] or row['costo'] is None or row['costo'] < 0.01:
                        if row['descripcion'] and row['costo'] is not None and row['costo'] == 0.0:
                             pass 
                        else:
                            st.error(f"Error: La fila con descripción '{row['descripcion']}' tiene un costo inválido o está incompleta. Fila {index+1} omitida.")
                            saved_success = False
                            continue
                    
                    c.execute(
                        "INSERT INTO budget_items (inspection_id, tipo, descripcion, costo) VALUES (?, ?, ?, ?)",
                        (selected_id, row['tipo'], row['descripcion'], row['costo'])
                    )
                
                if saved_success:
                    conn.commit()
                    st.success("✅ Presupuesto preliminar guardado/actualizado con éxito.")
                else:
                    conn.rollback()
                    st.error("❌ Error al guardar el presupuesto. Revisa los datos.")

        except Exception as e:
            st.error(f"Error de base de datos al guardar ítems: {e}")
            saved_success = False
            
        if saved_success:
            st.rerun()

    
    # Cálculo total (solo informativo)
    current_budget_df = get_budget_items(selected_id)
    total_cost = current_budget_df['costo'].sum() if not current_budget_df.empty else 0.00
    st.markdown(f"**Costo Total Actual:** **${total_cost:,.2f}**")

    st.markdown("---")
    
    # 4. Finalizar Supervisión (Cambiar Estado)
    if current_status == 'Pendiente por Supervisión':
        if st.button("✅ Finalizar Presupuesto Preliminar (Cambiar a Pendiente por Aprobación)", type="primary", key="finalize_supervisor_review"):
            if get_budget_items(selected_id).empty:
                st.warning("Debes agregar al menos un ítem al presupuesto antes de finalizar la supervisión.")
            elif not inspection_data.get('diagnostico_mecanico_general'):
                 st.warning("El diagnóstico del Mecánico aún está vacío.")
            else:
                if update_inspection_status(selected_id, 'Pendiente por Aprobación'):
                    st.success(f"OS ID: {selected_id} cambiada a estado **'Pendiente por Aprobación'**.")
                    if 'supervisor_selected_os' in st.session_state:
                         del st.session_state['supervisor_selected_os']
                    st.rerun()
    elif current_status == 'Pendiente por Aprobación':
        st.success("Esta OS ya fue procesada por Supervisión y está **Pendiente por Aprobación** del cliente (Módulo Administración).")
    elif current_status == 'Revisión en Mecánico':
         st.info("El Mecánico debe finalizar su revisión para poder cambiar el estado a 'Pendiente por Supervisión'.")

# =========================================================
# === MÓDULO ADMINISTRACIÓN (ASUMIDO RESTAURADO) ==========
# =========================================================

def module_administracion():
    """Módulo Administrativo: Consolidación de presupuesto, ajustes finales y aprobación del cliente."""
    st.title("💰 Módulo Administrativo: Consolidación de Presupuesto")
    st.info(f"¡Bienvenido, {st.session_state.user_name} (Rol: {st.session_state.user_perm})! Consolida, ajusta los precios finales y aprueba los presupuestos pendientes.")

    # 1. Selector de Inspección (SOLO las OS en 'Pendiente por Aprobación')
    status_filter = ['Pendiente por Aprobación']
    active_inspections_df = get_active_inspections(status_filter)
    
    if active_inspections_df.empty:
        st.warning("No hay OS pendientes por Consolidación y Aprobación Administrativa.")
        return

    options = active_inspections_df['display_name'].tolist()
    option_to_id = dict(zip(active_inspections_df['display_name'], active_inspections_df['id']))
    
    selected_display = st.selectbox(
        "Selecciona una Orden de Servicio (OS) con presupuesto preliminar",
        options,
        index=0, 
        key='admin_selected_os'
    )
    
    selected_id = option_to_id.get(selected_display)
    
    if not selected_id:
        return

    inspection_data = get_inspection_details(selected_id) 
    placa = inspection_data['vehiculo_placa']
    current_status = inspection_data['estado']
    
    st.subheader(f"OS ID: {selected_id} | Placa: {placa} | Estado Actual: **{current_status}**")
    st.markdown(f"**Cliente:** {inspection_data.get('nombre_apellido')} | **Vehículo:** {inspection_data['vehiculo_marca']} {inspection_data['vehiculo_modelo']}")
    st.markdown("---")

    # 2. Visualización y Edición del Presupuesto
    st.header("📝 Ajuste y Consolidación de Ítems de Presupuesto")
    
    budget_df = get_budget_items(selected_id)
    
    if budget_df.empty:
        st.error("No se encontraron ítems de presupuesto para esta OS.")
        return
    
    # Mostrar solo las columnas relevantes para edición
    edited_budget_df = st.data_editor(
        budget_df.drop(columns=['id']), # Usamos el DF sin ID para edición visual
        column_config={
            "tipo": st.column_config.SelectboxColumn(
                "Tipo",
                options=['Actividad', 'Producto', 'Otro'],
                required=True,
                default='Actividad'
            ),
            "descripcion": st.column_config.TextColumn("Descripción", required=True),
            "costo": st.column_config.NumberColumn("Costo Final ($)", format="$%.2f", required=True, min_value=0.00)
        },
        hide_index=True,
        num_rows="dynamic", # Permite añadir/eliminar filas
        key="admin_budget_editor"
    )

    st.markdown("---")

    # Cálculo total
    total_cost = edited_budget_df['costo'].sum() if not edited_budget_df.empty else 0.00
    st.metric("Costo Total Consolidado", f"${total_cost:,.2f}")

    st.markdown("---")

    # 3. Observación de Aprobación del Cliente
    st.header("🗣️ Observación de Aprobación del Cliente")
    
    client_approval_obs = st.text_area(
        "Observación indicada por el Cliente al momento de la Aprobación (Opcional):",
        key="client_approval_observation",
        height=100,
        value=inspection_data.get('observacion_aprobacion_cliente', '') or '' # Precarga si ya existe
    )

    st.markdown("---")
    
    # 4. Finalizar Consolidación y Aprobar Cliente
    
    if st.button("✅ Consolidar Presupuesto y Aprobar Cliente (Cambiar a Ejecutar)", use_container_width=True, type="primary"):
        
        # 4.1. Validar y Guardar Cambios (Destructive Re-Insert)
        saved_success = True
        
        try:
            with sqlite3.connect(DB_FILE) as conn:
                c = conn.cursor()
                
                # 1. Eliminar todos los ítems existentes para esta inspección
                c.execute("DELETE FROM budget_items WHERE inspection_id = ?", (selected_id,))
                
                # 2. Re-insertar los ítems editados (incluyendo nuevos)
                for index, row in edited_budget_df.iterrows():
                    # Validación: descripción y costo > 0 (ajustado a >= 0.01)
                    if not row['descripcion'] or row['costo'] is None or row['costo'] < 0.01:
                        st.error(f"Error: La fila con descripción '{row['descripcion']}' tiene un costo inválido o está incompleta. Costo debe ser mayor a cero.")
                        saved_success = False
                        break
                    
                    c.execute(
                        "INSERT INTO budget_items (inspection_id, tipo, descripcion, costo) VALUES (?, ?, ?, ?)",
                        (selected_id, row['tipo'], row['descripcion'], row['costo'])
                    )
                
                if saved_success:
                    conn.commit() # Si no hubo error de validación, confirmamos la BD
        except Exception as e:
            st.error(f"Error al re-insertar ítems de presupuesto en la base de datos: {e}")
            saved_success = False
        
        if saved_success:
            # 4.2. Cambiar Estado a 'Ejecutar' y guardar observación (USAR FUNCIÓN)
            if update_admin_approval_and_status(selected_id, client_approval_obs, 'Ejecutar'):
                st.success(f"OS ID: {selected_id} consolidada, aprobada por el cliente y cambiada a estado **'Ejecutar'**. El taller puede comenzar el trabajo.")
                if 'admin_selected_os' in st.session_state:
                    del st.session_state['admin_selected_os']
                st.rerun()
        else:
            if 'admin_selected_os' in st.session_state:
                del st.session_state['admin_selected_os']
            st.rerun() # Forzar rerun para mostrar el estado actual/error


# =========================================================
# === LÓGICA PRINCIPAL Y RUTEO ==============================
# =========================================================

# Inicialización robusta de la BD
if init_db():
    insert_initial_users()
    
st.set_page_config(page_title="Checklist Vehicular Pro", layout="wide") 

# Inyectar el CSS que oculta la navegación multipágina en todos los estados
st.markdown(hide_st_page_style, unsafe_allow_html=True)

# *** INICIALIZACIÓN ROBUSTA DE SESSION STATE ***
if 'current_module' not in st.session_state:
    st.session_state.current_module = 'Dashboard' 
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False 
# **********************************************

# --- Lógica de Sesión y Login ---
if not st.session_state.logged_in:
    hide_sidebar_css()
    
    col1, col2, col3 = st.columns([2, 3, 2])
    with col2:
        try:
            st.image(LOGO_FILE, width=125, use_container_width=True) 
        except FileNotFoundError:
            st.error(f"No se encontró el archivo de logo: {LOGO_FILE}. Revisa el nombre.")

    st.title("🔐 Inicio de Sesion")
    st.markdown("---")
    
    with st.form("login_form_unique"):
        username = st.text_input("Usuario")
        password = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Ingresar", type="primary"):
            login_result = check_login(username, password)
            if login_result:
                st.session_state.logged_in = True
                st.session_state.user_name, st.session_state.user_perm = login_result
                
                if st.session_state.user_perm == 'Recepcion':
                    st.session_state.current_module = 'Recepción'
                elif st.session_state.user_perm == 'Taller':
                    st.session_state.current_module = 'Mecánico'
                elif st.session_state.user_perm == 'Supervision':
                    st.session_state.current_module = 'Supervisor' 
                else:
                    st.session_state.current_module = 'Dashboard' 
                    
                st.rerun()
            else:
                st.error("Usuario o contraseña incorrectos.")
else:
    # --- Zona de aplicación redimensionada y navegación ---
    apply_scaling_css() 
    
    # Logo Centrado en Sidebar
    display_sidebar_logo()

    st.sidebar.subheader(f"👋 {st.session_state.user_name}") 
    st.sidebar.caption(f"Rol: {st.session_state.user_perm}")

    permiso = st.session_state.user_perm

    # Botón Cerrar Sesión en secondary
    if st.sidebar.button("Cerrar Sesión", use_container_width=True, type="secondary"): 
        st.session_state.logged_in = False
        st.session_state.current_module = 'Dashboard' 
        st.rerun()

    st.markdown("---")
    
    # Navegación de Módulos (Todos los botones en secondary)
    
    st.sidebar.subheader("Navegación de Módulos")
    
    if permiso == 'Administrador':
        opciones_menu = ['Dashboard', 'Recepción', 'Mecánico', 'Supervisor', 'Administración', 'Admin. de Usuarios']
    elif permiso == 'Supervision':
        opciones_menu = ['Supervisor', 'Recepción', 'Dashboard']
    elif permiso == 'Taller':
        opciones_menu = ['Mecánico']
    elif permiso == 'Recepcion': # Secretaria
        opciones_menu = ['Recepción', 'Administración', 'Dashboard']
    else:
        opciones_menu = [] 

    
    if opciones_menu:
        for opcion in opciones_menu:
            btn_type = "primary" if st.session_state.current_module == opcion else "secondary"
            if st.sidebar.button(opcion, use_container_width=True, type=btn_type): 
                st.session_state.current_module = opcion
                st.rerun() 
    
    if permiso in ['Recepcion', 'Taller'] and len(opciones_menu) == 1:
        st.sidebar.info(f"Módulo Activo: {opciones_menu[0]}")

    st.markdown("---")
    
    # Lógica de ruteo y llamada a módulos
    if st.session_state.current_module == 'Recepción':
        module_recepcion() 
    elif st.session_state.current_module == 'Mecánico':
        module_taller()
    elif st.session_state.current_module == 'Supervisor':
        module_supervisor()
    elif st.session_state.current_module == 'Administración':
        module_administracion()
    elif st.session_state.current_module == 'Admin. de Usuarios':
        module_admin_usuarios()
    elif st.session_state.current_module == 'Dashboard':
        module_dashboard()
    else:
        st.error("Rol o Módulo no reconocido.")
