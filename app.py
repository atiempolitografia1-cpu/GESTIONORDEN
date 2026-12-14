import streamlit as st
import pandas as pd
from datetime import datetime, timedelta # Agregamos timedelta aquí
import requests
import io
import re
from fpdf import FPDF


# gastos pestaña 
def mostrar_modulo_carga_masiva_gastos():
    st.markdown("---")
    with st.expander("📂 Importar Gastos Masivamente desde Excel (.xlsx)"):
        st.caption("Sube tu archivo mensual de Excel para procesar automáticamente todos los días y clasificarlos.")
        
        archivo_excel = st.file_uploader("Selecciona el archivo Excel del mes", type=["xlsx"])
        
        if archivo_excel is not None:
            if st.button("🚀 INICIAR CARGA MASIVA", use_container_width=True, type="primary"):
                with st.spinner("Procesando hojas de Excel y enviando a Google Sheets..."):
                    try:
                        xls = pd.ExcelFile(archivo_excel)
                        columnas_gastos = [
                            (10, 11, "EFECTIVO"),
                            (12, 13, "NEQUI"),
                            (14, 15, "BANCOLOMBIA")
                        ]
                        
                        gastos_a_subir = []
                        
                        for sheet_name in xls.sheet_names:
                            if not sheet_name.strip().isdigit():
                                continue
                                
                            dia = sheet_name.strip().zfill(2)
                            fecha_str = f"{dia}/07/2026"
                            
                            df = pd.read_excel(archivo_excel, sheet_name=sheet_name)
                            
                            for col_concepto, col_valor, medio_pago in columnas_gastos:
                                for i in range(4, min(34, len(df))):
                                    concepto = df.iloc[i, col_concepto]
                                    valor = df.iloc[i, col_valor]

                                    if pd.notna(concepto) and pd.notna(valor):
                                        try:
                                            valor_num = float(valor)
                                            if valor_num <= 0:
                                                continue
                                        except ValueError:
                                            continue

                                        if any(x in str(concepto).lower() for x in ["total", "gasto", "saldo", "suma"]):
                                            continue

                                        c = str(concepto).lower()
                                        if any(p in c for p in ["andres", "roberto", "miguel", "deisy", "yeison", "niyire", "harvey", "sueldo", "bono", "mensa", "diseñador", "impresor"]):
                                            categoria = "Empleado"
                                        elif "arriendo" in c:
                                            categoria = "Arriendo"
                                        elif any(p in c for p in ["luz", "agua", "gasolina", "gas"]):
                                            categoria = "Servicios"
                                        elif any(p in c for p in ["broca", "corcho", "cinta", "almohadilla", "papel", "tinta"]):
                                            categoria = "Insumos"
                                        else:
                                            categoria = "Otros"

                                        payload = {
                                            "accion": "insertar",
                                            "tipo_registro": "gastos",
                                            "fecha": fecha_str,
                                            "empresa": str(concepto).strip().upper(),
                                            "valor_total": valor_num,
                                            "abono": valor_num,
                                            "saldo": 0.0,
                                            "tipo": categoria,
                                            "factura_e": "NO",
                                            "descripcion": f"Carga Masiva Excel (Día {dia})",
                                            "medio": medio_pago
                                        }
                                        gastos_a_subir.append(payload)

                        exitosos = 0
                        barra_progreso = st.progress(0)
                        total_items = len(gastos_a_subir)
                        
                        for idx, g in enumerate(gastos_a_subir):
                            if enviar_google(g):
                                exitosos += 1
                            barra_progreso.progress((idx + 1) / total_items)

                        st.success(f"✅ ¡Carga masiva completada! Se registraron {exitosos} de {total_items} gastos correctamente.")
                        st.rerun()

                    except Exception as e:
                        st.error(f"❌ Ocurrió un error al procesar el archivo: {e}")
# --- 1. CONFIGURACIÓN Y ESTILOS ---
st.set_page_config(page_title="Gestión Negocio Pro", layout="centered", initial_sidebar_state="expanded")

# VARIABLE GLOBAL PARA FECHA COLOMBIA (Soluciona el error de las 7:00 PM)
fecha_hoy_col = (datetime.now() - timedelta(hours=5)).date()

st.markdown("""
    <style>
    #MainMenu {visibility: hidden;} footer {visibility: hidden;} header {visibility: hidden;}
    .stDeployButton {display:none;}
    button[kind="headerNoPadding"] { visibility: visible !important; z-index: 9999991; background-color: rgba(255,255,255,0.1); border-radius: 5px; }
    /* Estilo para métricas */
    [data-testid="stMetricValue"] { font-size: 1.8rem; color: #00802b; }
    /* Estilo para el visor de moneda en tiempo real */
    .money-helper {
        font-size: 1.1rem;
        font-weight: bold;
        color: #00802b;
        background-color: #e6f4ea;
        padding: 5px 10px;
        border-radius: 5px;
        margin-top: -15px;
        margin-bottom: 15px;
        display: inline-block;
    }
    </style>
    """, unsafe_allow_html=True)

# --- CONFIGURACIÓN MULTIAÑO ---
CONFIG_ANOS = {
    "2027 (Actual)": {
        "sheet_id": "1k1jLuh1R5wiFFC-b28-J1sVLf_5nCbhdc-A0Xsr9yi8",
        "url_script": "https://script.google.com/macros/s/AKfycbzSGTW_iuSLqj8aXgbNoLmsR4oVtqMY0BjdfcZCerWSzzsRV-itZab-f03BwKKe0FVwzw/exec"
    },
    "2026 (Histórico)": {
        "sheet_id": "1UGxbXTQhXKJ-JmKxpzglccDJrZgpCsTDflKO9N8RMTc",
        "url_script": "https://script.google.com/macros/s/AKfycby9QPuzJMxPxNtgAY4bgdGhNoAhsSH9SYWoIx_WV-VDwiSj8SwgQ0LDBwPrMroDMZJ2_A/exec"
    }
}

# Selector en la barra lateral (debe ir ANTES de leer_datos)
with st.sidebar:
    ano_activo = st.selectbox("📅 Año de Trabajo:", list(CONFIG_ANOS.keys()), index=0)

SHEET_ID = CONFIG_ANOS[ano_activo]["sheet_id"]
URL_SCRIPT = CONFIG_ANOS[ano_activo]["url_script"]

# --- 2. FUNCIONES DE FORMATO Y DATOS ---
def formato_pesos(valor):
    try:
        val = float(valor)
        return f"$ {val:,.0f}".replace(",", ".")
    except:
        return "$ 0"

def generar_recibo_pdf(datos):
    pdf = FPDF(orientation='P', unit='mm', format='A5')
    pdf.add_page()
    
    # --- LOGO (Nombre exacto de tu archivo) ---
    try:
        # Usamos el nombre exacto de tu captura: 'logo atiempo.png'
        pdf.image('logo atiempo.png', 10, 10, 35) 
    except Exception as e:
        # Si algo falla con el logo, no detiene el programa
        print(f"Error cargando logo: {e}")
    
    # --- Encabezado ---
    # Empujamos el texto a la derecha (45mm) para dejar espacio al logo
    pdf.set_font("Arial", "B", 16)
    pdf.set_x(50) 
    pdf.cell(0, 10, "RECIBO DE CAJA", ln=True, align="L")
    
    pdf.set_font("Arial", "B", 10)
    pdf.set_x(50)
    pdf.cell(0, 5, "ATIEMPO IMPRESORES", ln=True, align="L")
    
    pdf.ln(12) # Espacio extra para bajar y que no se pegue al logo
    
    # --- Datos del Cliente ---
    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 7, f"Comprobante: RC-{datos['n_orden']}", ln=True)
    pdf.cell(0, 7, f"Cliente: {datos['cliente']}", ln=True)
    pdf.cell(0, 7, f"Fecha: {datos['fecha']}", ln=True)
    pdf.ln(5)

    # ... (Sigue el resto de tu código de la tabla de conceptos y resumen) ...
    # Asegúrate de mantener la parte final de: return bytes(pdf.output())
    
    # --- Tabla de Conceptos (AJUSTADA PARA DESCRIPCIONES LARGAS) ---
    pdf.set_fill_color(230, 230, 230)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(90, 8, "CONCEPTO / DESCRIPCIÓN", 1, 0, "C", True)
    pdf.cell(35, 8, "VALOR", 1, 1, "C", True)
    
    pdf.set_font("Arial", "", 9)
    # Texto a mostrar
    texto_concepto = f"Abono a orden N° {datos['n_orden']}\nTrabajo: {datos.get('descripcion', 'N/A')}"
    
    # 1. Guardamos la posición inicial
    x_inicial = pdf.get_x()
    y_antes = pdf.get_y()
    
    # 2. Escribimos la descripción (esto puede ocupar varias líneas)
    pdf.multi_cell(90, 6, texto_concepto, 1, "L")
    
    # 3. Guardamos la posición final después de la descripción
    y_despues = pdf.get_y()
    altura_final = y_despues - y_antes
    
    # 4. Volvemos arriba para dibujar la celda del VALOR con la misma altura
    pdf.set_xy(x_inicial + 90, y_antes)
    pdf.cell(35, altura_final, f"{formato_pesos(datos['abono_hoy'])}", 1, 1, "R")
    
    # 5. IMPORTANTE: Forzamos a que el cursor esté debajo de lo más alto que se dibujó
    pdf.set_y(y_despues) 

    # --- Historial de Pagos (Ahora sí aparecerá debajo) ---
    if 'historial_pagos' in datos and datos['historial_pagos']:
        pdf.ln(5) # Espacio de seguridad
        pdf.set_font("Arial", "B", 9)
        pdf.cell(0, 5, "Historial de abonos:", ln=True)
        pdf.set_font("Arial", "I", 8)
        pdf.multi_cell(0, 5, datos['historial_pagos'].replace("|", "\n"), align="L")
    
    # --- Resumen Financiero ---
    pdf.ln(5)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(90, 7, "VALOR TOTAL DE LA ORDEN:", 0, 0, "R")
    pdf.cell(35, 7, f"{formato_pesos(datos['total'])}", 0, 1, "R")
    
    pdf.cell(90, 7, "TOTAL ABONADO:", 0, 0, "R")
    pdf.cell(35, 7, f"{formato_pesos(datos['total_abonado'])}", 0, 1, "R")
    
    pdf.set_font("Arial", "B", 11)
    pdf.cell(90, 10, "SALDO PENDIENTE:", 0, 0, "R")
    pdf.cell(35, 10, f"{formato_pesos(datos['saldo_pendiente'])}", 0, 1, "R")
    
    pdf.ln(10)
    pdf.set_font("Arial", "I", 8)
    pdf.multi_cell(0, 5, "Soporte interno de pago - Atiempo litografia SAS ", align="C")
    pdf.ln(4)
    pdf.set_font("Arial", "I", 8)
    pdf.multi_cell(0, 5, "ESTE DOCUMENTO NO REMPLAZA LA FACTURA DE VENTA ", align="C")
    
    return bytes(pdf.output())
        

def a_numero(valor):
    try:
        if not valor: return 0.0
        s = re.sub(r'[^\d,]', '', str(valor)).replace(',', '.')
        return float(s) if s else 0.0
    except: return 0.0

def leer_datos(pestana):
    cols_por_defecto = {
        "ventas": ['fecha', 'n_orden', 'descripcion', 'total', 'abono', 'saldo', 'metodo_pago', 'estado', 'empleado', 'cliente', 'nit', 'celular', 'correo', 'factura', 'historial_pagos', 'total_n', 'abono_n', 'saldo_n', 'fecha_dt', 'solo_dia'],
        "caja": ['fecha', 'n_orden', 'valor', 'metodo', 'empleado', 'valor_n', 'fecha_dt', 'solo_dia'],
        "gastos": ['id_gasto', 'fecha', 'empresa', 'valor_total', 'abono', 'saldo', 'tipo', 'factura_e', 'descripcion', 'medio', 'total_n', 'abono_n', 'saldo_n', 'fecha_dt', 'solo_dia'],
        "usuarios": ['nombre', 'clave', 'rol'],
        "horarios": ['fecha', 'empleado', 'evento', 'hora']
    }
    try:
        # Usamos microsegundos para evitar el caché de Google
        url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={pestana}&t={datetime.now().microsecond}"
        res = requests.get(url, timeout=10)
        df = pd.read_csv(io.StringIO(res.text), dtype=str).fillna('')
        
        if df.empty and pestana in cols_por_defecto:
            return pd.DataFrame(columns=cols_por_defecto[pestana])

        if pestana == "ventas":
            cols = ['fecha', 'n_orden', 'descripcion', 'total', 'abono', 'saldo', 'metodo_pago', 'estado', 'empleado', 'cliente', 'nit', 'celular', 'correo', 'factura', 'historial_pagos']
            df = df.iloc[:, :len(cols)]
            df.columns = cols
            df['total_n'] = df['total'].apply(a_numero)
            df['abono_n'] = df['abono'].apply(a_numero)
            df['saldo_n'] = df['total_n'] - df['abono_n']
            df['fecha_dt'] = pd.to_datetime(df['fecha'], dayfirst=True, errors='coerce')
            df['solo_dia'] = df['fecha_dt'].dt.date
            
        elif pestana == "usuarios":
            df.columns = ['nombre', 'clave', 'rol'] + list(df.columns[3:])
            
        elif pestana == "caja":
            cols_caja = ['fecha', 'n_orden', 'valor', 'metodo', 'empleado']
            df = df.iloc[:, :len(cols_caja)]
            df.columns = cols_caja
            df['valor_n'] = df['valor'].apply(a_numero)
            df['fecha_dt'] = pd.to_datetime(df['fecha'], dayfirst=True, errors='coerce')
            df = df.dropna(subset=['fecha_dt'])
            df['solo_dia'] = df['fecha_dt'].dt.date

        elif pestana == "gastos":
            cols_g = ['id_gasto', 'fecha', 'empresa', 'valor_total', 'abono', 'saldo', 'tipo', 'factura_e', 'descripcion', 'medio']
            df = df.iloc[:, :len(cols_g)]
            df.columns = cols_g
            df['total_n'] = df['valor_total'].apply(a_numero)
            df['abono_n'] = df['abono'].apply(a_numero)
            df['saldo_n'] = df['saldo'].apply(a_numero)
            df['fecha_dt'] = pd.to_datetime(df['fecha'], dayfirst=True, errors='coerce')
            df['solo_dia'] = df['fecha_dt'].dt.date
        
        elif pestana == "horarios":
            df = df.iloc[:, :4] 
            df.columns = ['fecha', 'empleado', 'evento', 'hora']
            
        return df
    except: 
        return pd.DataFrame(columns=cols_por_defecto.get(pestana, []))

def enviar_google(payload):
    try:
        res = requests.post(URL_SCRIPT, json=payload, timeout=15)
        return res.status_code == 200
    except: return False

def leer_ventas_ano(clave_ano):
    sheet_id_temp = CONFIG_ANOS[clave_ano]["sheet_id"]
    cols = ['fecha', 'n_orden', 'descripcion', 'total', 'abono', 'saldo', 'metodo_pago', 'estado', 'empleado', 'cliente', 'nit', 'celular', 'correo', 'factura', 'historial_pagos']
    try:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id_temp}/gviz/tq?tqx=out:csv&sheet=ventas&t={datetime.now().microsecond}"
        res = requests.get(url, timeout=10)
        df = pd.read_csv(io.StringIO(res.text), dtype=str).fillna('')
        if df.empty:
            return pd.DataFrame(columns=cols + ['total_n', 'abono_n', 'saldo_n', 'origen_ano'])
        df = df.iloc[:, :len(cols)]
        df.columns = cols
        df['total_n'] = df['total'].apply(a_numero)
        df['abono_n'] = df['abono'].apply(a_numero)
        df['saldo_n'] = df['total_n'] - df['abono_n']
        df['origen_ano'] = clave_ano
        return df
    except:
        return pd.DataFrame(columns=cols + ['total_n', 'abono_n', 'saldo_n', 'origen_ano'])

def enviar_google_url(payload, url_destino):
    try:
        res = requests.post(url_destino, json=payload, timeout=15)
        return res.status_code == 200
    except:
        return False
# --- 3. LOGIN ---
if 'autenticado' not in st.session_state: st.session_state['autenticado'] = False
df_users_db = leer_datos("usuarios")

if not st.session_state['autenticado']:
    st.title("🔐 Acceso al Sistema")
    with st.form("login"):
        tiene_usuarios = not df_users_db.empty and 'nombre' in df_users_db.columns
        u_list = df_users_db['nombre'].unique().tolist() if tiene_usuarios else ["Administrador"]
        u_input = st.selectbox("Usuario", u_list)
        p_input = st.text_input("Contraseña", type="password")
        if st.form_submit_button("INGRESAR", use_container_width=True):
            if not tiene_usuarios:
                st.error("⚠️ No se pudo leer la pestaña 'usuarios' de este año. Revisa que el 'sheet_id' sea el del Google Sheet (no el del Script) y que esté compartido como 'Cualquier persona con el enlace'.")
            else:
                user_data = df_users_db[df_users_db['nombre'] == u_input]
                if not user_data.empty and str(user_data.iloc[0]['clave']).strip() == str(p_input).strip():
                    st.session_state.update({"autenticado": True, "usuario": u_input, "rol": str(user_data.iloc[0]['rol']).lower()})
                    st.rerun()
                else:
                    st.error("❌ Datos incorrectos")
    st.stop()

# --- 4. INTERFAZ ---
with st.sidebar:
    # 1. Colocamos el logo al principio de la barra lateral
    st.image("logo atiempo.png", use_container_width=True)
    
    # 2. Debajo aparecerá el nombre del usuario
    st.markdown(f"### 👤 {st.session_state['usuario'].upper()}")
    
    menu = ["Ventas", "Gestión de Empleados"] if st.session_state['rol'] == 'admin' else ["Ventas"]
    opcion = st.radio("Menú:", menu)
    
    if st.button("🚪 Cerrar Sesión", use_container_width=True):
        st.session_state['autenticado'] = False
        st.rerun()

if opcion == "Ventas":
    st.title("🚀 Gestión de Ventas")
    df_v_comp = leer_datos("ventas")
    df_gastos = leer_datos("gastos")
    
    # ... resto de tu código de lógica de ventas
    if st.session_state['rol'] == 'admin':
        df_v = df_v_comp.copy()
    else:
        df_v = df_v_comp[df_v_comp['empleado'] == st.session_state['usuario']].copy()
    
    if st.session_state['rol'] == 'admin': 
        t_labels = ["📝 Registrar", "✏️ Editar / Abonar", "📊 Reportes Avanzados", "💸 Gastos", "⏰ Horarios"]
    else:
        t_labels = ["📝 Registrar", "✏️ Editar / Abonar", "⏰ Mi Asistencia"]
        
    tabs = st.tabs(t_labels)
    
    # --- PESTAÑA REGISTRAR ---
    with tabs[0]:
        v = str(st.session_state.get('limp', 0)) 
        st.subheader("📝 Registrar Nueva Orden")

        # --- INICIO BLOQUE: RESUMEN PERSONAL DEL DÍA ---
        # Filtramos las ventas del usuario actual creadas hoy
        df_mi_dia = df_v_comp[
            (df_v_comp['solo_dia'] == fecha_hoy_col) & 
            (df_v_comp['empleado'] == st.session_state['usuario'])
        ]
        
        # Solo mostramos el resumen si el empleado ya tiene al menos una venta hoy
        if not df_mi_dia.empty:
            with st.container():
                st.markdown(f"**Mi progreso de hoy, {st.session_state['usuario']}:**")
                c_mi1, c_mi2, c_mi3 = st.columns(3)
                
                mis_ventas_total = df_mi_dia['total_n'].sum()
                mis_pedidos_count = len(df_mi_dia)
                # Recaudo es el abono que entró hoy en esas órdenes nuevas
                mi_recaudo_hoy = df_mi_dia['abono_n'].sum() 

                c_mi1.metric("💰 Ventas Nuevas", formato_pesos(mis_ventas_total))
                c_mi2.metric("📦 Pedidos", f"{mis_pedidos_count}")
                c_mi3.metric("📥 Abono Recibido", formato_pesos(mi_recaudo_hoy))
                st.divider()
        # --- FIN BLOQUE: RESUMEN PERSONAL ---

        c_f1, c_f2 = st.columns([1, 2])
        fecha_manual = c_f1.date_input("📅 Fecha de la Orden", value=fecha_hoy_col)
        
        c1, c2 = st.columns(2)
        ord = c1.text_input("N° Orden", value=st.session_state.get('n_ord_s', ""), key="or"+v)
        cli = c2.text_input("Cliente", key="cl"+v)
        c3, c4, c5 = st.columns(3)
        nit = c3.text_input("NIT / CC", key="ni"+v)
        cel = c4.text_input("Celular", key="ce"+v)
        cor = c5.text_input("Correo", key="co"+v)
        c6, c7 = st.columns(2)
        tot = a_numero(c6.text_input("Total ($ COP)", value="0", key="t"+v))
        abo = a_numero(c7.text_input("Abono Inicial ($ COP)", value="0", key="a"+v))
        c6.markdown(f'<div class="money-helper">{formato_pesos(tot)}</div>', unsafe_allow_html=True)
        c7.markdown(f'<div class="money-helper">{formato_pesos(abo)}</div>', unsafe_allow_html=True)
        desc = st.text_area("Descripción del Trabajo", key="d"+v)
        c8, c9, c10 = st.columns(3)
        est = c8.selectbox("Estado", ["EN PROCESO", "TERMINADO", "ENTREGADO"], key="e"+v)
        pag = c9.selectbox("Método de Pago", ["SIN ABONO", "EFECTIVO", "NEQUI", "BANCOLOMBIA", "DAVIPLATA"], key="p"+v)
        fac = c10.selectbox("¿Requiere Factura?", ["NO", "SI"], key="f"+v)

        if st.button("💾 GUARDAR VENTA", use_container_width=True):
            if abo > 0 and pag == "SIN ABONO":
                st.error("🚫 ¡Atención! Si hay un abono, debes elegir el medio de pago.")
            elif not ord or not cli:
                st.error("⚠️ El N° de Orden y el Cliente son obligatorios.")
            else:
                fecha_str = fecha_manual.strftime("%d/%m/%Y")
                historial_inicial = f"{formato_pesos(abo)} ({pag}) {fecha_str}"
                
                # Estructura unificada que envía las ventas y la caja juntas en un solo request
                p_venta = {
                    "accion": "insertar", 
                    "tipo_registro": "ventas", 
                    "fecha": fecha_str,
                    "n_orden": str(ord), 
                    "descripcion": str(desc), 
                    "total": float(tot),
                    "abono": float(abo), 
                    "saldo": float(tot - abo), 
                    "metodo_pago": str(pag),
                    "estado": str(est), 
                    "empleado": str(st.session_state['usuario']),
                    "cliente": str(cli), 
                    "nit": str(nit), 
                    "celular": str(cel),
                    "correo": str(cor), 
                    "factura": str(fac), 
                    "historial_pagos": historial_inicial,
                    "datos_caja": {
                        "fecha": fecha_str,
                        "n_orden": str(ord),
                        "valor": float(abo),
                        "metodo": str(pag),
                        "empleado": str(st.session_state['usuario'])
                    } if abo > 0 else None
                }
                
                if enviar_google(p_venta):
                    st.session_state['pdf_registro'] = {
                        "n_orden": str(ord),
                        "cliente": str(cli),
                        "nit": str(nit),
                        "fecha": fecha_str,
                        "abono_hoy": float(abo),
                        "total": float(tot),
                        "total_abonado": float(abo),
                        "saldo_pendiente": float(tot - abo),
                        "descripcion": desc,
                        "historial_pagos": historial_inicial
                    }
                    st.success(f"✅ Orden {ord} registrada con éxito.")
                    st.session_state['limp'] = st.session_state.get('limp', 0) + 1
                    st.rerun()
                else:
                    st.error("❌ Ocurrió un error al guardar. Reintente.")

        
        if 'pdf_registro' in st.session_state:
            # ... (tu código del botón de descarga sigue igual)
            dat = st.session_state['pdf_registro']
            st.write("---")
            st.info(f"📄 Recibo de entrada disponible para la orden {dat['n_orden']}")
            try:
                archivo_pdf = generar_recibo_pdf(dat)
                c_desc, c_limp = st.columns([3, 1])
                c_desc.download_button(
                    label=f"📥 DESCARGAR RECIBO {dat['n_orden']}",
                    data=archivo_pdf,
                    file_name=f"Recibo_Entrada_{dat['n_orden']}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    type="primary"
                )
                if c_limp.button("✖️ Finalizar", key="limp_reg"):
                    del st.session_state['pdf_registro']
                    st.rerun()
            except Exception as e:
                st.error(f"Error al generar el recibo: {e}")

    # --- PESTAÑA EDITAR / ABONAR ---
    with tabs[1]:
        df_edicion = df_v.copy()
        df_edicion['origen_ano'] = ano_activo

        # Si estamos en 2027, traemos también las órdenes de 2026 con saldo pendiente
        if "2027" in ano_activo and "2026 (Histórico)" in CONFIG_ANOS:
            df_2026_pend = leer_ventas_ano("2026 (Histórico)")
            if not df_2026_pend.empty:
                df_2026_pend = df_2026_pend[df_2026_pend['saldo_n'] > 0]
                if st.session_state['rol'] != 'admin':
                    df_2026_pend = df_2026_pend[df_2026_pend['empleado'] == st.session_state['usuario']]
                df_edicion = pd.concat([df_edicion, df_2026_pend], ignore_index=True)

        if not df_edicion.empty:
            # Creamos etiquetas claras para distinguir si una orden es de 2027 o pendiente de 2026
            df_edicion['etiqueta_sel'] = df_edicion.apply(
                lambda r: f"[2026] {r['n_orden']} - {r['cliente']} (Saldo: {formato_pesos(r['saldo_n'])})"
                if "2026" in str(r['origen_ano']) else f"{r['n_orden']} - {r['cliente']}",
                axis=1
            )

            sel_label = st.selectbox("Seleccione la Orden a editar:", ["Seleccionar..."] + df_edicion['etiqueta_sel'].tolist())
            if sel_label != "Seleccionar...":
                val = df_edicion[df_edicion['etiqueta_sel'] == sel_label].iloc[0]
                sel = val['n_orden']
                ano_de_esta_orden = val['origen_ano']
                es_orden_2026 = "2026" in str(ano_de_esta_orden)

                if es_orden_2026:
                    st.warning(f"📌 **Orden del año 2026 (N° {sel})** | Registrada por: **{val['empleado']}**. El saldo se descontará en 2026 y el dinero entrará a la caja de **{ano_activo}**.")
                else:
                    st.info(f"Orden: **{sel}** | Registrada por: **{val['empleado']}**")
                
                with st.form("f_edicion_pro"):
                    c1, c2 = st.columns(2)
                    e_cli = c1.text_input("Cliente", value=val['cliente'])
                    e_nit = c2.text_input("NIT / CC", value=val['nit'])
                    c3, c4, c5 = st.columns(3)
                    e_cel = c3.text_input("Celular", value=val['celular'])
                    e_cor = c4.text_input("Correo", value=val['correo'])
                    e_fac = c5.selectbox("Factura", ["NO", "SI"], index=0 if val['factura'] == "NO" else 1)
                    e_desc = st.text_area("Descripción Trabajo", value=val['descripcion'])
                    st.divider()
                    c6, c7 = st.columns(2)
                    es_admin = st.session_state.get('rol') == 'admin'
                    e_tot = a_numero(c6.text_input("Total ($ COP)", value=str(int(val['total_n'])), disabled=not es_admin))
                    e_nab = a_numero(c7.text_input("Añadir nuevo abono ($ COP)", value="0"))
                    c_fecha_edit, c_met_edit = st.columns(2)
                    fecha_abono_manual = c_fecha_edit.date_input("📅 Fecha de este abono", value=fecha_hoy_col)
                    e_met = c_met_edit.selectbox("Medio del nuevo abono", ["EFECTIVO", "NEQUI", "BANCOLOMBIA", "DAVIPLATA"])
                    
                    nuevo_abono_total = val['abono_n'] + e_nab
                    nuevo_saldo = e_tot - nuevo_abono_total
                    st.warning(f"Saldo actual: {formato_pesos(val['saldo_n'])} | **Nuevo Saldo: {formato_pesos(nuevo_saldo)}**")
                    
                    estados_list = ["EN PROCESO", "TERMINADO", "ENTREGADO"]
                    idx_est = estados_list.index(val['estado']) if val['estado'] in estados_list else 0
                    e_est = st.selectbox("Estado de la Orden", estados_list, index=idx_est)
                    
                    submit = st.form_submit_button("💾 ACTUALIZAR ORDEN", use_container_width=True)

                    if submit:
                        h_pago = val['historial_pagos']
                        f_abono_str = fecha_abono_manual.strftime('%d/%m/%Y')
                        if e_nab > 0:
                            h_pago += f" | +{formato_pesos(e_nab)} ({e_met}) {f_abono_str}"

                        url_script_orden = CONFIG_ANOS[ano_de_esta_orden]["url_script"]

                        if es_orden_2026:
                            # 1. Actualizamos la orden en el Excel de 2026 (sin duplicar caja allá)
                            payload_orden_2026 = {
                                "accion": "actualizar",
                                "tipo_registro": "ventas",
                                "id_busqueda": sel,
                                "cliente": e_cli,
                                "nit": e_nit,
                                "celular": e_cel,
                                "correo": e_cor,
                                "factura": e_fac,
                                "descripcion": e_desc,
                                "total": float(e_tot),
                                "abono": float(nuevo_abono_total),
                                "saldo": float(nuevo_saldo),
                                "estado": e_est,
                                "historial_pagos": h_pago,
                                "datos_caja": None
                            }
                            ok_orden = enviar_google_url(payload_orden_2026, url_script_orden)

                            # 2. Registramos el ingreso de dinero directamente en la caja del año actual (2027)
                            ok_caja = True
                            if e_nab > 0:
                                payload_caja_2027 = {
                                    "accion": "insertar",
                                    "tipo_registro": "caja",
                                    "fecha": f_abono_str,
                                    "n_orden": f"{sel} (2026)",
                                    "valor": float(e_nab),
                                    "metodo": str(e_met),
                                    "empleado": str(st.session_state['usuario'])
                                }
                                ok_caja = enviar_google_url(payload_caja_2027, URL_SCRIPT)
                            exito = ok_orden and ok_caja
                        else:
                            # Flujo normal para órdenes del mismo año seleccionado
                            payload = {
                                "accion": "actualizar", 
                                "tipo_registro": "ventas", 
                                "id_busqueda": sel,
                                "cliente": e_cli, 
                                "nit": e_nit, 
                                "celular": e_cel, 
                                "correo": e_cor, 
                                "factura": e_fac,
                                "descripcion": e_desc, 
                                "total": float(e_tot), 
                                "abono": float(nuevo_abono_total),
                                "saldo": float(nuevo_saldo), 
                                "estado": e_est, 
                                "historial_pagos": h_pago,
                                "datos_caja": {
                                    "fecha": f_abono_str,
                                    "n_orden": str(sel),
                                    "valor": float(e_nab),
                                    "metodo": str(e_met),
                                    "empleado": str(st.session_state['usuario'])
                                } if e_nab > 0 else None
                            }
                            exito = enviar_google_url(payload, url_script_orden)

                        if exito:
                            st.session_state['pdf_edicion'] = {
                                "n_orden": sel,
                                "cliente": e_cli,
                                "nit": e_nit,
                                "fecha": f_abono_str,
                                "abono_hoy": e_nab,
                                "total": e_tot,
                                "total_abonado": nuevo_abono_total,
                                "saldo_pendiente": nuevo_saldo,
                                "descripcion": e_desc,
                                "historial_pagos": h_pago
                            }
                            st.success(f"✅ Orden {sel} actualizada.")
                            st.rerun()
                        else:
                            st.error("❌ Ocurrió un error al actualizar.")

                # --- BOTÓN DE DESCARGA (FUERA DEL FORMULARIO) ---
                if 'pdf_edicion' in st.session_state:
                    dat = st.session_state['pdf_edicion']
                    st.divider()
                    st.info(f"📄 Recibo de Abono disponible: {dat['n_orden']}")
                    try:
                        archivo_pdf = generar_recibo_pdf(dat)
                        col_d, col_l = st.columns([3, 1])
                        col_d.download_button(
                            label=f"📥 DESCARGAR RECIBO DE ABONO",
                            data=archivo_pdf,
                            file_name=f"Recibo_Abono_{dat['n_orden']}.pdf",
                            mime="application/pdf",
                            use_container_width=True,
                            type="primary"
                        )
                        if col_l.button("✖️ Finalizar", key="limp_edit"):
                            del st.session_state['pdf_edicion']
                            st.rerun()
                    except Exception as e:
                        st.error(f"Error al generar el recibo: {e}")

                # --- ZONA DE PELIGRO ---
                if st.session_state.get('rol') == 'admin':
                    st.divider()
                    with st.expander("🗑️ Zona de Peligro"):
                        if st.button(f"ELIMINAR ORDEN {sel}", type="primary", use_container_width=True):
                            if enviar_google_url({"accion": "eliminar", "tipo_registro": "ventas", "id_busqueda": sel}, CONFIG_ANOS[ano_de_esta_orden]["url_script"]):
                                st.success(f"✅ Orden {sel} eliminada.")
                                st.rerun()
                                
    # --- PESTAÑA REPORTES (ADMIN) ---
    if st.session_state['rol'] == 'admin':
        with tabs[2]:
            st.subheader("🧐 Auditoría de Ventas, Caja y Cartera")
            df_caja = leer_datos("caja")
            
            c1, c2, c3 = st.columns(3)
            f_ini = c1.date_input("📅 Desde", value=fecha_hoy_col, key="f_ini_rep")
            f_fin = c2.date_input("📅 Hasta", value=fecha_hoy_col, key="f_fin_rep")
            lista_emp = ["TODOS"] + df_users_db['nombre'].tolist()
            e_sel = c3.selectbox("👤 Empleado", lista_emp)

            # --- 1. REPORTE PARA LA CONTADORA: PRODUCCIÓN BRUTA (ÓRDENES NUEVAS) ---
            st.markdown("---")
            st.markdown("### 📊 Producción: Valor de Órdenes Segun fecha")
            st.caption("Muestra el valor total de trabajos creados en estas fechas. No incluye abonos de trabajos antiguos.")
            
            # Filtramos estrictamente por la fecha de creación de la orden
            df_v_dia = df_v_comp[(df_v_comp['solo_dia'] >= f_ini) & (df_v_comp['solo_dia'] <= f_fin)]
            if e_sel != "TODOS":
                df_v_dia = df_v_dia[df_v_dia['empleado'] == e_sel]
            
            prod_bruta = df_v_dia['total_n'].sum()
            cant_ord = len(df_v_dia)
            
            m1, m2, m3 = st.columns(3)
            m1.metric("💰 TOTAL VENTAS FECHA", formato_pesos(prod_bruta))
            m2.metric("📝 ÓRDENES CREADAS", f"{cant_ord} Pedidos")
            
            # Cartera generada de esas órdenes nuevas
            cartera_nueva = df_v_dia['saldo_n'].sum()
            m3.metric("🚩 CARTERA DE FECHA", formato_pesos(cartera_nueva), delta_color="inverse")
            
            with st.expander("🔍 Ver detalle de producción (Solo órdenes creadas Fecha)"):
                st.dataframe(df_v_dia[['fecha', 'n_orden', 'descripcion', 'cliente', 'total', 'empleado']], use_container_width=True, hide_index=True)

            # --- 2. RECAUDO: DINERO QUE INGRESÓ A CAJA (INCLUYE ABONOS VIEJOS) ---
            st.markdown("---")
            st.markdown("### 💰 Cuadre de Caja (Recaudo Total)")
            st.caption("Muestra TODO el dinero que entró a la caja (Abonos nuevos + Abonos de órdenes viejas).")
            
            if not df_caja.empty:
                df_c_fil = df_caja[(df_caja['solo_dia'] >= f_ini) & (df_caja['solo_dia'] <= f_fin)]
                if e_sel != "TODOS": 
                    df_c_fil = df_c_fil[df_c_fil['empleado'] == e_sel]
                
                g_efe, g_neq, g_ban, g_dav = 0.0, 0.0, 0.0, 0.0
                for emp in df_c_fil['empleado'].unique():
                    with st.expander(f"📥 Ver Caja de: {emp.upper()}", expanded=False):
                        df_emp = df_c_fil[df_c_fil['empleado'] == emp]
                        col1, col2, col3, col4 = st.columns(4)
                        s_efe = df_emp[df_emp['metodo'].astype(str).str.upper().str.strip() == "EFECTIVO"]['valor_n'].sum()
                        s_neq = df_emp[df_emp['metodo'].astype(str).str.upper().str.strip() == "NEQUI"]['valor_n'].sum()
                        s_ban = df_emp[df_emp['metodo'].astype(str).str.upper().str.strip() == "BANCOLOMBIA"]['valor_n'].sum()
                        s_dav = df_emp[df_emp['metodo'].astype(str).str.upper().str.strip() == "DAVIPLATA"]['valor_n'].sum()
                        
                        col1.metric("💵 EFECTIVO", formato_pesos(s_efe))
                        col2.metric("📱 NEQUI", formato_pesos(s_neq))
                        col3.metric("🏦 BANCO", formato_pesos(s_ban))
                        col4.metric("📲 DAVIPLATA", formato_pesos(s_dav))
                        g_efe += s_efe; g_neq += s_neq; g_ban += s_ban; g_dav += s_dav
                        st.write(f"**Total de {emp}:** {formato_pesos(df_emp['valor_n'].sum())}")

                if e_sel == "TODOS" and not df_c_fil.empty:
                    st.divider()
                    st.markdown("### 🏆 RESUMEN TOTAL DE RECAUDO")
                    m1, m2, m3, m4 = st.columns(4)
                    m1.info(f"**Total Efectivo**\n\n{formato_pesos(g_efe)}")
                    m2.info(f"**Total Nequi**\n\n{formato_pesos(g_neq)}")
                    m3.info(f"**Total Banco**\n\n{formato_pesos(g_ban)}")
                    m4.info(f"**Total Daviplata**\n\n{formato_pesos(g_dav)}")
                    st.success(f"## **RECAUDO TOTAL GLOBAL: {formato_pesos(g_efe + g_neq + g_ban + g_dav)}**")

            st.divider()
            st.markdown("### 🔍 Buscador de Órdenes y Cartera")
            filtro_pago = st.radio("Estado de cuenta:", ["📑 Todo", "💸 Solo Pendientes", "✅ Solo Canceladas"], horizontal=True)
            df_r = df_v_comp.copy()
            if not df_r.empty and 'solo_dia' in df_r.columns:
                df_r = df_r[(df_r['solo_dia'] >= f_ini) & (df_r['solo_dia'] <= f_fin)]
                if e_sel != "TODOS": df_r = df_r[df_r['empleado'] == e_sel]
                if "Pendientes" in filtro_pago: df_final = df_r[df_r['saldo_n'] > 0]
                elif "Canceladas" in filtro_pago: df_final = df_r[df_r['saldo_n'] <= 0]
                else: df_final = df_r.copy()
                st.dataframe(df_final.sort_values('n_orden', ascending=False), use_container_width=True, hide_index=True)
                
    # --- PESTAÑA 3: GESTIÓN DE GASTOS ---
    if st.session_state['rol'] == 'admin':
        with tabs[3]:
            # Agregar el módulo al final de la pestaña
            mostrar_modulo_carga_masiva_gastos()
            st.subheader("💸 Módulo de Gastos Operativos")
            
            # Dividimos la pantalla en dos columnas funcionales
            col_izq, col_der = st.columns(2)
            
            # --- COLUMNA IZQUIERDA: CREAR GASTO ---
            with col_izq:
                st.markdown("### 📝 Registrar Nuevo Gasto")
                with st.form("form_gastos_empresa", clear_on_submit=True):
                    f_gasto = st.date_input("Fecha", value=fecha_hoy_col, key="g_fec")
                    proveedor = st.text_input("Proveedor / Concepto", key="g_prov")
                    
                    c3, c4 = st.columns(2)
                    v_total = c3.text_input("Valor Total del Gasto", value="0", key="g_tot")
                    v_abono = c4.text_input("¿Cuánto pagas hoy? (Abono)", value="0", key="g_abo")
                    
                    total_n = a_numero(v_total)
                    abono_n = a_numero(v_abono)
                    saldo_n = total_n - abono_n
                    
                    st.metric("Deuda Generada (Saldo)", formato_pesos(saldo_n))
                    detalles = st.text_area("Descripción o notas", key="g_desc")
                    
                    cx, cy, cz = st.columns(3)
                    tipo_gasto = cx.selectbox("Categoría", ["Insumos", "Transporte", "Tercero", "Empleado", "Servicios", "Arriendo", "Otros"], key="g_tip")
                    es_factura = cy.selectbox("¿Factura Elec.?", ["NO", "SI"], key="g_fac")
                    metodo_g = cz.selectbox("Medio de Pago", ["EFECTIVO", "NEQUI", "BANCOLOMBIA", "DAVIPLATA"], key="g_med")
                    
                    if st.form_submit_button("💾 GUARDAR NUEVO GASTO", use_container_width=True):
                        if not proveedor or total_n <= 0:
                            st.error("⚠️ Indica el proveedor y un valor válido.")
                        else:
                            datos_gasto = {
                                "accion": "insertar",
                                "tipo_registro": "gastos",
                                "fecha": f_gasto.strftime("%d/%m/%Y"),
                                "empresa": proveedor.upper(),
                                "valor_total": float(total_n),
                                "abono": float(abono_n),
                                "saldo": float(saldo_n),
                                "tipo": tipo_gasto,
                                "factura_e": es_factura,
                                "descripcion": detalles,
                                "medio": metodo_g
                            }
                            if enviar_google(datos_gasto):
                                st.success("✅ Gasto guardado correctamente.")
                                st.rerun()
                            else:
                                st.error("❌ Error al guardar en la nube.")

            # --- COLUMNA DERECHA: BUSCAR Y EDITAR/ABONAR GASTO ---
            with col_der:
                st.markdown("### ✏️ Editar / Abonar a Gasto existente")
                if not df_gastos.empty:
                    # Creamos una lista combinando ID y Empresa de forma limpia. Si no hay ID, se muestra solo la empresa.
                    opciones_gasto = ["Seleccionar..."]
                    for _, row in df_gastos.iterrows():
                        id_txt = f"{row['id_gasto']} - " if str(row['id_gasto']).strip() and str(row['id_gasto']) != "nan" else ""
                        opciones_gasto.append(f"{id_txt}{row['empresa']} (Saldo: {formato_pesos(row['saldo_n'])})")
                    
                    gasto_sel = st.selectbox("Buscar Gasto por Número o Proveedor:", opciones_gasto, key="selector_gasto_editar")
                    
                    if gasto_sel != "Seleccionar...":
                        try:
                            # Lógica de búsqueda inteligente: Intentamos por ID, si no, por nombre de Empresa
                            val_g = None
                            id_gasto_edit = ""
                            
                            if " - " in gasto_sel:
                                posible_id = gasto_sel.split(" - ")[0].strip()
                                # Verificamos si lo que encontramos antes del guion es un número real
                                if posible_id.isdigit():
                                    id_gasto_edit = posible_id
                                    filtro = df_gastos[df_gastos['id_gasto'].astype(str) == str(id_gasto_edit)]
                                    if not filtro.empty:
                                        val_g = filtro.iloc[0]
                            
                            # Si no se encontró por ID (registros viejos sin número), buscamos coincidencia por nombre de empresa
                            if val_g is None:
                                # Extraemos el nombre de la empresa quitando el texto del saldo
                                nombre_empresa_busq = gasto_sel.split(" (Saldo:")[0].replace(f"{id_gasto_edit} - ", "").strip().upper()
                                filtro = df_gastos[df_gastos['empresa'].astype(str).str.upper() == nombre_empresa_busq]
                                if not filtro.empty:
                                    val_g = filtro.iloc[0]
                                    # Usamos el nombre de la empresa como ID de búsqueda si no tiene número asignado
                                    id_gasto_edit = str(val_g['id_gasto']) if str(val_g['id_gasto']).strip() and str(val_g['id_gasto']) != "nan" else nombre_empresa_busq
                            
                            if val_g is not None:
                                st.info(f"Modificando Gasto: **{val_g['empresa']}** (ID/Ref: {id_gasto_edit})")
                                
                                # Llave dinámica única usando el índice o nombre para que Streamlit refresque la pantalla al cambiar
                                key_formulario = f"form_edit_{str(id_gasto_edit).replace(' ', '_')}"
                                
                                with st.form(key_formulario):
                                    e_proveedor = st.text_input("Proveedor / Concepto", value=val_g['empresa'], key=f"e_prov_{key_formulario}")
                                    
                                    c_val1, c_val2 = st.columns(2)
                                    e_v_total = a_numero(c_val1.text_input("Valor Total ($ COP)", value=str(int(val_g['total_n'])), key=f"e_tot_{key_formulario}"))
                                    
                                    st.markdown(f"**Abonado anteriormente:** {formato_pesos(val_g['abono_n'])}")
                                    e_nuevo_abono = a_numero(st.text_input("Añadir nuevo abono ($ COP)", value="0", key=f"e_f_abo_{key_formulario}"))
                                    
                                    e_abono_acumulado = val_g['abono_n'] + e_nuevo_abono
                                    e_nuevo_saldo = e_v_total - e_abono_acumulado
                                    
                                    st.warning(f"Saldo Pendiente Anterior: {formato_pesos(val_g['saldo_n'])} | **Nuevo Saldo: {formato_pesos(e_nuevo_saldo)}**")
                                    
                                    e_detalles = st.text_area("Descripción o notas", value=val_g['descripcion'], key=f"e_desc_{key_formulario}")
                                    
                                    cx_e, cy_e, cz_e = st.columns(3)
                                    cats = ["Insumos", "Transporte", "Tercero", "Empleado", "Servicios", "Arriendo", "Otros"]
                                    idx_cat = cats.index(val_g['tipo']) if val_g['tipo'] in cats else 0
                                    e_tipo = cx_e.selectbox("Categoría", cats, index=idx_cat, key=f"e_tip_{key_formulario}")
                                    
                                    e_factura = cy_e.selectbox("¿Factura?", ["NO", "SI"], index=0 if val_g['factura_e'] == "NO" else 1, key=f"e_fac_{key_formulario}")
                                    e_medio = cz_e.selectbox("Medio Pago", ["EFECTIVO", "NEQUI", "BANCOLOMBIA", "DAVIPLATA"], index=["EFECTIVO", "NEQUI", "BANCOLOMBIA", "DAVIPLATA"].index(val_g['medio']) if val_g['medio'] in ["EFECTIVO", "NEQUI", "BANCOLOMBIA", "DAVIPLATA"] else 0, key=f"e_med_{key_formulario}")
                                    
                                    if st.form_submit_button("💾 ACTUALIZAR REGISTRO DE GASTO", use_container_width=True):
                                        payload_edit = {
                                            "accion": "actualizar",
                                            "tipo_registro": "gastos",
                                            # Enviamos el ID numérico, o el nombre si es un registro viejo para que el Apps Script lo busque
                                            "id_busqueda": str(id_gasto_edit),
                                            "empresa": e_proveedor.upper(),
                                            "valor_total": float(e_v_total),
                                            "abono": float(e_abono_acumulado),
                                            "saldo": float(e_nuevo_saldo),
                                            "tipo": e_tipo,
                                            "factura_e": e_factura,
                                            "descripcion": e_detalles,
                                            "medio": e_medio
                                        }
                                        
                                        if enviar_google(payload_edit):
                                            st.success(f"✅ Registro actualizado con éxito.")
                                            st.rerun()
                                        else:
                                            st.error("❌ Error de comunicación al actualizar.")
                            else:
                                st.error("⚠️ No se pudieron estructurar los datos para este registro.")
                        except Exception as err:
                            st.error(f"⚠️ Error al cargar los datos de este gasto: {err}")
                else:
                    st.info("No hay registros de gastos almacenados en el sistema.")
            # --- TABLA COMPLETA DE SEGUIMIENTO EN LA PARTE INFERIOR ---
            if not df_gastos.empty:
                st.markdown("---")
                st.write("### 📜 Historial y Buscador de Gastos")
                
                # Barra de búsqueda unificada para buscar por ID de gasto o Nombre de proveedor
                busq_gasto = st.text_input("🔍 Filtrar historial por N° Gasto o Proveedor:")
                df_g_visualizar = df_gastos.copy()
                if busq_gasto:
                    df_g_visualizar = df_g_visualizar[
                        df_g_visualizar['id_gasto'].astype(str).str.contains(busq_gasto, case=False) | 
                        df_g_visualizar['empresa'].astype(str).str.contains(busq_gasto, case=False)
                    ]
                
                st.dataframe(
                    df_g_visualizar.sort_values('id_gasto', ascending=False),
                    column_order=("id_gasto", "fecha", "empresa", "valor_total", "abono", "saldo", "tipo", "descripcion", "medio"),
                    column_config={
                        "id_gasto": "N° Gasto",
                        "valor_total": "Valor Total",
                        "abono": "Abonado",
                        "saldo": "Saldo Pendiente"
                    },
                    hide_index=True,
                    use_container_width=True
                )

    # --- PESTAÑA HORARIOS / ASISTENCIA ---
    tab_horarios = tabs[4] if st.session_state['rol'] == 'admin' else tabs[2]
    with tab_horarios:
        ahora_col = datetime.now() - timedelta(hours=5)
        fecha_hoy_str = ahora_col.strftime("%d/%m/%Y")
        hora_actual_str = ahora_col.strftime("%I:%M:%S %p")
        usuario_actual = st.session_state['usuario']

        df_horarios = leer_datos("horarios")

        st.subheader("⏰ Control de Asistencia y Horarios")
        st.caption(f"Fecha actual: **{fecha_hoy_str}** | Hora del sistema (Colombia): **{hora_actual_str}**")

        # Filtramos los registros de hoy del usuario que tiene la sesión abierta
        if not df_horarios.empty:
            mis_marcaciones_hoy = df_horarios[
                (df_horarios['fecha'].astype(str).str.strip() == fecha_hoy_str) &
                (df_horarios['empleado'].astype(str).str.strip().str.upper() == usuario_actual.upper())
            ]
            eventos_hoy = mis_marcaciones_hoy['evento'].str.upper().tolist()
        else:
            mis_marcaciones_hoy = pd.DataFrame()
            eventos_hoy = []

        # --- BLOQUE 1: RELOJ DE MARCACIÓN PARA EL USUARIO ACTUAL ---
        st.markdown(f"### 👋 Marcación rápida: **{usuario_actual.upper()}**")
        c_b1, c_b2, c_b3, c_b4 = st.columns(4)

        ya_llego = "LLEGADA" in eventos_hoy
        ya_salio_alm = "SALIDA ALMUERZO" in eventos_hoy
        ya_volvio_alm = "REGRESO ALMUERZO" in eventos_hoy
        ya_salio = "SALIDA" in eventos_hoy

        if c_b1.button("🟢 LLEGADA", use_container_width=True, disabled=ya_llego, type="primary" if not ya_llego else "secondary"):
            hora_marca = (datetime.now() - timedelta(hours=5)).strftime("%H:%M:%S")
            if enviar_google({"accion": "guardar_almuerzo", "fecha": fecha_hoy_str, "empleado": usuario_actual, "evento": "LLEGADA", "hora": hora_marca}):
                st.success(f"✅ Llegada registrada a las {hora_marca}")
                st.rerun()

        if c_b2.button("🍽️ SALIDA ALMUERZO", use_container_width=True, disabled=(not ya_llego or ya_salio_alm or ya_salio)):
            hora_marca = (datetime.now() - timedelta(hours=5)).strftime("%H:%M:%S")
            if enviar_google({"accion": "guardar_almuerzo", "fecha": fecha_hoy_str, "empleado": usuario_actual, "evento": "SALIDA ALMUERZO", "hora": hora_marca}):
                st.success(f"✅ Salida a almuerzo registrada a las {hora_marca}")
                st.rerun()

        if c_b3.button("🔙 REGRESO ALMUERZO", use_container_width=True, disabled=(not ya_salio_alm or ya_volvio_alm or ya_salio)):
            hora_marca = (datetime.now() - timedelta(hours=5)).strftime("%H:%M:%S")
            if enviar_google({"accion": "guardar_almuerzo", "fecha": fecha_hoy_str, "empleado": usuario_actual, "evento": "REGRESO ALMUERZO", "hora": hora_marca}):
                st.success(f"✅ Regreso de almuerzo registrado a las {hora_marca}")
                st.rerun()

        if c_b4.button("🔴 SALIDA", use_container_width=True, disabled=(not ya_llego or ya_salio), type="primary" if (ya_llego and not ya_salio) else "secondary"):
            hora_marca = (datetime.now() - timedelta(hours=5)).strftime("%H:%M:%S")
            if enviar_google({"accion": "guardar_almuerzo", "fecha": fecha_hoy_str, "empleado": usuario_actual, "evento": "SALIDA", "hora": hora_marca}):
                st.success(f"✅ Salida registrada a las {hora_marca}")
                st.rerun()

        if not mis_marcaciones_hoy.empty:
            st.markdown("**Tus registros de hoy:**")
            st.dataframe(mis_marcaciones_hoy[['fecha', 'evento', 'hora']], use_container_width=True, hide_index=True)

        # --- BLOQUE 2: AUDITORÍA Y CÁLCULO DE HORAS (SOLO ADMIN) ---
        if st.session_state['rol'] == 'admin':
            st.divider()
            st.markdown("### 📊 Control de Asistencia del Personal (Administrador)")
            
            # Hora límite de entrada para marcar retardos (Formato 24h: "08:05:00" = 5 min de gracia)
            HORA_ENTRADA_LIMITE = "08:05:00"

            cf1, cf2, cf3 = st.columns(3)
            f_h_ini = cf1.date_input("📅 Desde", value=fecha_hoy_col, key="fh_ini")
            f_h_fin = cf2.date_input("📅 Hasta", value=fecha_hoy_col, key="fh_fin")
            emp_h_sel = cf3.selectbox("👤 Empleado", ["TODOS"] + df_users_db['nombre'].tolist(), key="emp_h_sel")

            if not df_horarios.empty:
                df_h_fil = df_horarios.copy()
                df_h_fil['fecha_dt'] = pd.to_datetime(df_h_fil['fecha'], dayfirst=True, errors='coerce').dt.date
                df_h_fil = df_h_fil[(df_h_fil['fecha_dt'] >= f_h_ini) & (df_h_fil['fecha_dt'] <= f_h_fin)]
                if emp_h_sel != "TODOS":
                    df_h_fil = df_h_fil[df_h_fil['empleado'].str.upper() == emp_h_sel.upper()]

                # Resumen cruzado por Empleado y Fecha (Entrada vs Salida y Horas trabajadas)
                resumen_dias = []
                for (fec, emp), grupo in df_h_fil.groupby(['fecha', 'empleado']):
                    ev_dict = dict(zip(grupo['evento'].str.upper(), grupo['hora']))
                    h_llegada = ev_dict.get('LLEGADA', '—')
                    h_sal_alm = ev_dict.get('SALIDA ALMUERZO', '—')
                    h_reg_alm = ev_dict.get('REGRESO ALMUERZO', '—')
                    h_salida = ev_dict.get('SALIDA', '—')

                    # Estado de puntualidad
                    if h_llegada != '—':
                        estado_punt = "⚠️ Tarde" if h_llegada > HORA_ENTRADA_LIMITE else "✅ A tiempo"
                    else:
                        estado_punt = "❓ Sin llegada"

                    # Cálculo de tiempo neto trabajado
                    horas_trab = "En turno"
                    if h_llegada != '—' and h_salida != '—':
                        try:
                            t1 = datetime.strptime(h_llegada, "%H:%M:%S")
                            t2 = datetime.strptime(h_salida, "%H:%M:%S")
                            diff = t2 - t1
                            # Descontar tiempo de almuerzo si registró ambos eventos
                            if h_sal_alm != '—' and h_reg_alm != '—':
                                ta1 = datetime.strptime(h_sal_alm, "%H:%M:%S")
                                ta2 = datetime.strptime(h_reg_alm, "%H:%M:%S")
                                diff -= (ta2 - ta1)
                            total_seg = max(0, int(diff.total_seconds()))
                            hrs, rem = divmod(total_seg, 3600)
                            mins, _ = divmod(rem, 60)
                            horas_trab = f"{hrs}h {mins}m"
                        except:
                            horas_trab = "Error formato"

                    resumen_dias.append({
                        "Fecha": fec,
                        "Empleado": emp,
                        "Llegada": h_llegada,
                        "Puntualidad": estado_punt,
                        "Salida Alm.": h_sal_alm,
                        "Regreso Alm.": h_reg_alm,
                        "Salida": h_salida,
                        "Tiempo Trabajado": horas_trab
                    })

                if resumen_dias:
                    st.markdown("#### 📋 Resumen Consolidado por Jornada")
                    st.dataframe(pd.DataFrame(resumen_dias), use_container_width=True, hide_index=True)

                with st.expander("🔍 Ver registros individuales y eliminar errores"):
                    st.dataframe(df_h_fil[['fecha', 'empleado', 'evento', 'hora']], use_container_width=True, hide_index=True)
                    if not df_h_fil.empty:
                        opciones_del_h = [f"{r['fecha']} | {r['empleado']} | {r['evento']} | {r['hora']}" for _, r in df_h_fil.iterrows()]
                        reg_del = st.selectbox("Seleccionar marcación para eliminar:", ["Seleccionar..."] + opciones_del_h)
                        if reg_del != "Seleccionar...":
                            hora_a_borrar = reg_del.split(" | ")[-1].strip()
                            if st.button("🗑️ Eliminar Marcación Seleccionada", type="primary"):
                                if enviar_google({"accion": "eliminar_horario", "id_busqueda": hora_a_borrar}):
                                    st.success("✅ Registro de horario eliminado.")
                                    st.rerun()
            else:
                st.info("Aún no hay registros de horarios en este año.")
                
    # --- HISTORIAL GENERAL (Visible para todos bajo las pestañas) ---
    st.divider()
    st.subheader("📋 Historial de Órdenes")
    busq = st.text_input("🔍 Buscar Orden o Cliente:")
    df_h = df_v.copy()
    if busq:
        df_h = df_h[df_h['n_orden'].astype(str).str.contains(busq, case=False) | df_h['cliente'].astype(str).str.contains(busq, case=False)]
    st.dataframe(df_h[['fecha','n_orden','descripcion','cliente','total','abono','saldo','estado']].iloc[::-1], use_container_width=True, hide_index=True)

elif opcion == "Gestión de Empleados":
    st.title("👥 Personal")
    df_u = leer_datos("usuarios")
    t1, t2 = st.tabs(["➕ Nuevo Empleado", "✏️ Modificar / Eliminar"])
    
    with t1:
        with st.form("nuevo_emp"):
            n_nom = st.text_input("Nombre Completo")
            n_cla = st.text_input("Contraseña")
            n_rol = st.selectbox("Rol", ["empleado", "admin"])
            if st.form_submit_button("Registrar en el Sistema"):
                if enviar_google({"accion": "insertar", "tipo_registro": "usuarios", "nombre": n_nom, "clave": n_cla, "rol": n_rol}):
                    st.success("Registrado"); st.rerun()
    
    with t2:
        if not df_u.empty:
            u_sel = st.selectbox("Seleccione Usuario:", df_u['nombre'].tolist())
            datos_u = df_u[df_u['nombre'] == u_sel].iloc[0]
            with st.form("edit_emp"):
                e_cla = st.text_input("Nueva Contraseña", value=datos_u['clave'])
                e_rol = st.selectbox("Rol", ["empleado", "admin"], index=0 if datos_u['rol'] == 'empleado' else 1)
                if st.form_submit_button("ACTUALIZAR DATOS"):
                    if enviar_google({"accion": "actualizar", "tipo_registro": "usuarios", "id_busqueda": u_sel, "clave": e_cla, "rol": e_rol}):
                        st.success("Actualizado"); st.rerun()
