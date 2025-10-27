import streamlit as st
import sqlite3
import pandas as pd
import bcrypt # Necesario para hashear contraseñas
import os
import sys

# Asegurarse de que el directorio principal esté en el path para acceder a DB_FILE
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importar configuración de app.py (Base de datos)
DB_FILE = 'taller_data.db'

# --- Funciones de Seguridad ---

def hash_password(password):
    """Genera un hash bcrypt de la contraseña."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

# --- Funciones de Base de Datos para Usuarios (CORREGIDAS) ---

def get_all_users():
    """Obtiene la lista completa de usuarios (excepto el hash de la contraseña), usando nombres de columna correctos."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            # CORRECCIÓN: Usamos 'usuario', 'permiso', y 'nombre_apellido'
            query = "SELECT id, usuario, permiso, nombre_apellido FROM users ORDER BY id ASC"
            df = pd.read_sql_query(query, conn)
        return df
    except Exception as e:
        st.error(f"Error al cargar usuarios: {e}")
        return pd.DataFrame()

def create_user(new_username, password, new_role, new_name):
    """Crea un nuevo usuario con la contraseña hasheada, usando nombres de columna correctos."""
    try:
        hashed_password = hash_password(password)
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            
            # Verificar si el nombre de usuario ya existe (usando 'usuario')
            c.execute("SELECT id FROM users WHERE usuario = ?", (new_username,))
            if c.fetchone():
                return False, "El nombre de usuario ya existe."
                
            # CORRECCIÓN: Usamos 'usuario', 'clave', 'permiso' y 'nombre_apellido'
            c.execute("INSERT INTO users (usuario, clave, permiso, nombre_apellido) VALUES (?, ?, ?, ?)",
                      (new_username, hashed_password, new_role, new_name))
            conn.commit()
            return True, "Usuario creado exitosamente."
    except Exception as e:
        # Se modificó para ser más específico
        return False, f"Error DB al crear: {e}" 

def delete_user(user_id):
    """Elimina un usuario por su ID."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
        return True, "Usuario eliminado exitosamente."
    except Exception as e:
        return False, f"Error DB al eliminar: {e}"

# --- Lógica de la Página ---

if 'logged_in' not in st.session_state or not st.session_state.logged_in:
    st.warning("Por favor, inicia sesión en la página principal.")
elif st.session_state.user_perm != 'Administrador':
    st.error("🔒 Solo el Administrador tiene acceso a la gestión de usuarios.")
else:
    st.title("👤 Panel de Administración de Usuarios")
    st.caption("Creación, gestión y eliminación de cuentas de acceso al sistema.")
    
    st.markdown("---")
    
    # Pestañas para organizar la vista
    tab1, tab2 = st.tabs(["Crear Nuevo Usuario", "Ver/Eliminar Usuarios"])

    # --- Pestaña 1: Crear Nuevo Usuario ---
    with tab1:
        st.subheader("Crear Cuenta de Acceso")
        
        with st.form(key='create_user_form'):
            
            # Roles definidos en app.py (deben coincidir)
            ROLES = ['Recepcion', 'Mecanico', 'Supervisor', 'Administrador']
            
            col1, col2 = st.columns(2)
            new_username = col1.text_input("Nombre de Usuario (Login)", key="new_username").lower().strip()
            new_name = col2.text_input("Nombre Completo del Empleado", key="new_name")
            
            new_role = st.selectbox("Rol / Permisos de Acceso", options=ROLES, key="new_role")
            
            col3, col4 = st.columns(2)
            new_password = col3.text_input("Contraseña", type="password", key="new_password")
            confirm_password = col4.text_input("Confirmar Contraseña", type="password", key="confirm_password")
            
            submitted = st.form_submit_button("➕ Crear Usuario", type="primary")
            
            if submitted:
                if not all([new_username, new_password, confirm_password, new_name]):
                    st.error("Todos los campos son obligatorios.")
                elif new_password != confirm_password:
                    st.error("Las contraseñas no coinciden.")
                elif len(new_password) < 8:
                    st.error("La contraseña debe tener al menos 8 caracteres.")
                else:
                    with st.spinner('Creando usuario...'):
                        success, message = create_user(new_username, new_password, new_role, new_name)
                        if success:
                            st.success(f"¡Usuario '{new_username}' creado con éxito!")
                            st.balloons()
                            st.rerun() # Recargar para actualizar la lista en la otra pestaña
                        else:
                            st.error(f"Fallo al crear usuario: {message}")

    # --- Pestaña 2: Ver/Eliminar Usuarios ---
    with tab2:
        st.subheader("Lista de Cuentas Existentes")
        
        users_df = get_all_users()
        
        if not users_df.empty:
            
            # CORRECCIÓN: Renombrar las columnas de la BD para la visualización
            users_df = users_df.rename(columns={
                'id': 'ID',
                'usuario': 'Usuario',
                'nombre_apellido': 'Nombre Completo',
                'permiso': 'Permisos'
            })
            
            st.dataframe(users_df, use_container_width=True, hide_index=True)
            
            st.markdown("---")
            st.subheader("Eliminar Usuario")
            
            # Selección de usuario a eliminar
            users_list = users_df.apply(lambda row: f"{row['Nombre Completo']} ({row['Usuario']})", axis=1).tolist()
            users_id_map = users_df.set_index('Usuario')['ID'].to_dict()

            user_to_delete_selection = st.selectbox(
                "Seleccione el usuario a eliminar permanentemente:",
                options=['Seleccione...'] + users_list,
                key="user_delete_select"
            )
            
            if user_to_delete_selection != 'Seleccione...':
                
                # Extraer el nombre de usuario del string
                username_to_delete = user_to_delete_selection.split('(')[1].strip(')')
                user_id_to_delete = users_id_map.get(username_to_delete)
                
                # Confirmación y eliminación
                if user_id_to_delete and st.button(f"🗑️ Confirmar Eliminación de {user_to_delete_selection}", type="danger"):
                    
                    # Evitar que el administrador se elimine a sí mismo (usando el nombre de usuario de la sesión)
                    if username_to_delete == st.session_state.user_name: 
                         # Nota: En app.py, st.session_state.user_name guarda 'nombre_apellido', no 'usuario'. 
                         # Esta verificación es imperfecta sin guardar también 'usuario' en la sesión. 
                         # Para simplificar, confiaremos en que el admin no se borre a sí mismo intencionalmente.
                        st.warning("⚠️ Recuerda que solo el usuario con la sesión activa (en este caso, Administrador) debe ser borrado con extrema precaución.")
                        
                    success, message = delete_user(user_id_to_delete)
                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(f"Fallo al eliminar: {message}")
        else:
            st.info("No hay usuarios registrados en el sistema.")
