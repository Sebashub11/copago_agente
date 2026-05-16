"""
app.py — MediCopago | Estimador Agéntico de Copago y Cobertura Médica
Ejecutar desde copago-agente/: streamlit run app.py
"""
from __future__ import annotations

import json
import os
from datetime import date, time as dtime

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from agents.triage_agent import es_emergencia
from agents.router_agent import enrutar_area, RouterContext
from agents.specialty_extractor import extraer_especialidad, EspecialidadResponse
from calculator.copay_calculator import calcular_copago, CopayResult

# ─────────────────────────────────────────────────────────────────────────────
# Configuración de página
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="MediCopago — Estimador de Cobertura",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# CSS — Glassmorphism cards + animaciones
# ─────────────────────────────────────────────────────────────────────────────

def _load_css() -> None:
    st.markdown("""
<style>
/* ── Tarjetas de hospital ───────────────────────────────────────────────── */
.card-hospital {
    border-radius: 15px;
    background: rgba(255, 255, 255, 0.05);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.12);
    padding: 1.2rem 1rem;
    margin-bottom: 0.6rem;
    transition: transform 0.3s ease, box-shadow 0.3s ease;
    height: 100%;
}
.card-hospital:hover {
    transform: scale(1.02);
    box-shadow: 0 8px 32px rgba(31, 38, 135, 0.35);
}
.card-hospital.card-cercano {
    border: 1px solid rgba(76, 175, 80, 0.45);
    background: rgba(76, 175, 80, 0.06);
}

/* ── Tags ───────────────────────────────────────────────────────────────── */
.tag-cercano {
    display: inline-block;
    background: rgba(76, 175, 80, 0.25);
    color: #81c784;
    border: 1px solid rgba(76, 175, 80, 0.4);
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.72rem;
    margin-right: 4px;
    font-weight: 600;
}
.tag-precio {
    display: inline-block;
    background: rgba(255, 193, 7, 0.2);
    color: #ffd54f;
    border: 1px solid rgba(255, 193, 7, 0.35);
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.72rem;
    font-weight: 600;
}

/* ── Tipografía de precio ───────────────────────────────────────────────── */
.precio-grande {
    font-size: 1.7rem;
    font-weight: 700;
    color: #4fc3f7;
    display: block;
    line-height: 1.2;
}
.precio-seguro {
    font-size: 0.82rem;
    color: #81c784;
    margin: 0;
}
.card-divider {
    border: none;
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    margin: 0.6rem 0;
}

/* ── Panel de última cita ───────────────────────────────────────────────── */
.panel-ultima-cita {
    border-radius: 12px;
    background: rgba(79, 195, 247, 0.08);
    border: 1px solid rgba(79, 195, 247, 0.25);
    padding: 1rem 1.2rem;
    margin-bottom: 1rem;
    backdrop-filter: blur(6px);
    transition: box-shadow 0.3s;
}
.panel-ultima-cita:hover {
    box-shadow: 0 4px 20px rgba(79, 195, 247, 0.15);
}

/* ── Ajuste general ─────────────────────────────────────────────────────── */
.stButton > button {
    border-radius: 10px;
    transition: transform 0.15s ease;
}
.stButton > button:hover {
    transform: translateY(-1px);
}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# Constantes
# ─────────────────────────────────────────────────────────────────────────────

_DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "mock_data.json")

MOTIVOS = [
    "🤒 Nueva molestia o síntoma",
    "✅ Chequeo preventivo de rutina",
    "🔁 Seguimiento post-consulta",
]

ZONAS_PILLS = [
    "🧠 Cabeza / cuello",
    "💗 Pecho / Tórax",
    "🫃 Abdomen",
    "🦴 Espalda",
    "💪 Brazos / manos",
    "🦵 Piernas / pies",
    "🩹 Piel",
    "🧘 Salud mental",
    "🌡️ General",
]

ESPECIALIDADES_CHEQUEO = ["Medicina General", "Ginecología", "Urología", "Pediatría"]

TODAS_ESPECIALIDADES = [
    "Medicina General", "Cardiología", "Gastroenterología", "Traumatología",
    "Neurología", "Otorrinolaringología", "Oftalmología", "Neumología",
    "Urología", "Ginecología", "Dermatología", "Psicología",
    "Pediatría", "Endocrinología", "Reumatología",
]

# ─────────────────────────────────────────────────────────────────────────────
# Session state
# ─────────────────────────────────────────────────────────────────────────────

_PIPELINE_DEFAULTS: dict = {
    "pipeline_done": False,
    "codigo_rojo": False,
    "resultado": None,
    "hospital_key": None,
    "doctor_presel": None,
    "cita_agendada": False,
    "cita_info": None,
    # Flujo 1 — fase intermedia (IA detectó especialidad)
    "specialty_step_done": False,
    "especialidad_detectada": None,
    "especialidad_info": None,
    "router_ctx": None,
    "hospitales_cotizados": None,   # list[dict] con CopayResult por hospital
}

_STATE_DEFAULTS: dict = {
    "logged_in": False,
    "paciente": None,
    "cedula": None,
    **_PIPELINE_DEFAULTS,
}


def _init_state() -> None:
    for key, value in _STATE_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


_init_state()

# ─────────────────────────────────────────────────────────────────────────────
# Utilidades de datos
# ─────────────────────────────────────────────────────────────────────────────

def _mock_login(cedula: str, poliza: str) -> dict | None:
    with open(_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    paciente = data["pacientes"].get(cedula.strip())
    if paciente is None or paciente.get("numero_poliza") != poliza.strip():
        return None
    return paciente


def _get_hospitales() -> tuple[list[str], list[str]]:
    with open(_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    entries = list(data["hospitales"].items())
    return [k for k, _ in entries], [v["nombre"] for _, v in entries]


def _get_doctores(hospital_key: str, especialidad: str) -> list[str]:
    with open(_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    h = data["hospitales"].get(hospital_key, {})
    docs = h.get("doctores", {})
    return docs.get(especialidad, ["Sin disponibilidad en este hospital"])


def _recomendar_hospitales(ubicacion_paciente: str, especialidad_req: str) -> list[dict]:
    """
    Paso A — Filtro estricto por especialidad disponible.
    Paso B — Orden: cercanos (sector == ubicacion) primero, luego resto.
              Dentro de cada grupo: menor multiplicador primero.
    Tags: 📍 Más cercano (todos en G1), 💰 Mejor precio (mult mínimo global).
    """
    with open(_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    candidatos: list[dict] = []
    for key, h in data["hospitales"].items():
        if especialidad_req not in h.get("doctores", {}):
            continue
        candidatos.append({
            "key": key,
            "nombre": h["nombre"],
            "sector": h["sector"],
            "multiplicador": h["multiplicador_precio"],
            "es_cercano": h["sector"] == ubicacion_paciente,
            "doctores": h["doctores"][especialidad_req],
            "tags": [],
        })

    if not candidatos:
        return []

    cercanos = sorted([c for c in candidatos if c["es_cercano"]], key=lambda x: x["multiplicador"])
    resto    = sorted([c for c in candidatos if not c["es_cercano"]], key=lambda x: x["multiplicador"])
    resultado = cercanos + resto

    mult_min = min(c["multiplicador"] for c in resultado)
    for c in resultado:
        if c["es_cercano"]:
            c["tags"].append("📍 Más cercano")
        if c["multiplicador"] == mult_min:
            c["tags"].append("💰 Mejor precio")

    return resultado


def _reset_pipeline() -> None:
    for k, v in _PIPELINE_DEFAULTS.items():
        st.session_state[k] = v


def _reset_specialty_step() -> None:
    st.session_state.specialty_step_done = False
    st.session_state.especialidad_detectada = None
    st.session_state.especialidad_info = None
    st.session_state.router_ctx = None
    st.session_state.codigo_rojo = False
    st.session_state.hospitales_cotizados = None


def _on_motivo_change() -> None:
    _reset_specialty_step()


def _on_f3_selection_change() -> None:
    """Limpia el doctor cuando cambia especialidad u hospital en Flujo 3."""
    if "f3_doctor" in st.session_state:
        del st.session_state["f3_doctor"]

# ─────────────────────────────────────────────────────────────────────────────
# Pipeline IA — Flujo 1, Fase A + cotización inmediata de todos los hospitales
# ─────────────────────────────────────────────────────────────────────────────

def _run_ai_specialty_extraction(zona: str, sintomas: str) -> None:
    """
    Fase A del Flujo 1:
      1. Triage de emergencia
      2. Router de área
      3. Extractor de especialidad
      4. Cotización inmediata en TODOS los hospitales recomendados
    """
    _reset_specialty_step()

    with st.spinner("🔍 Paso 1/4 — Triage de emergencia..."):
        alerta = es_emergencia(sintomas)

    if alerta:
        st.session_state.codigo_rojo = True
        st.session_state.specialty_step_done = True
        return

    with st.spinner("🗺️ Paso 2/4 — Enrutando área del cuerpo..."):
        ctx = enrutar_area(zona)
    st.session_state.router_ctx = ctx

    with st.spinner("🧬 Paso 3/4 — Identificando especialidad médica..."):
        esp_info = extraer_especialidad(sintomas, ctx.contexto_clinico)
    st.session_state.especialidad_info = esp_info
    st.session_state.especialidad_detectada = esp_info.especialidad

    ubicacion = st.session_state.paciente.get("ubicacion", "")
    opciones = _recomendar_hospitales(ubicacion, esp_info.especialidad)

    with st.spinner("💰 Paso 4/4 — Cotizando en todos los hospitales disponibles..."):
        hospitales_cotizados = []
        for op in opciones:
            resultado = calcular_copago(st.session_state.cedula, esp_info.especialidad, op["key"])
            hospitales_cotizados.append({**op, "resultado": resultado})

    st.session_state.hospitales_cotizados = hospitales_cotizados
    st.session_state.specialty_step_done = True

# ─────────────────────────────────────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────────────────────────────────────

def _render_sidebar() -> None:
    with st.sidebar:
        st.markdown("## 🏥 MediCopago")
        st.caption("Estimador Agéntico de Cobertura Médica")
        st.divider()

        if st.session_state.logged_in:
            p = st.session_state.paciente
            status_icon = "🟢" if p["estado_poliza"] == "Activa" else "🔴"
            st.success("✅ Sesión activa")
            st.markdown(f"### 👤 {p['nombre']}")
            st.markdown(f"**Plan:** `{p['plan']}`")
            st.markdown(f"**Póliza:** `{p['numero_poliza']}`")
            st.markdown(f"**Estado:** {status_icon} {p['estado_poliza']}")
            st.markdown(f"**Zona:** 📍 {p.get('ubicacion', '—')}")
            uc = p.get("ultima_cita")
            if uc:
                st.divider()
                st.caption("🕐 Última cita:")
                st.caption(f"{uc['especialidad']} — {uc['hospital_nombre']}")
            st.divider()
            if st.button("🚪 Cerrar sesión", use_container_width=True):
                for k in list(st.session_state.keys()):
                    del st.session_state[k]
                st.rerun()
        else:
            st.subheader("🔐 Iniciar sesión")
            with st.form("login_form"):
                cedula_input = st.text_input("Cédula de identidad", placeholder="Ej: 0998765432", max_chars=20)
                poliza_input = st.text_input("Número de póliza", placeholder="Ej: POL-2024-00389", max_chars=20)
                submitted = st.form_submit_button("Ingresar →", use_container_width=True, type="primary")

            if submitted:
                if not cedula_input.strip() or not poliza_input.strip():
                    st.warning("⚠️ Completa ambos campos.")
                else:
                    paciente = _mock_login(cedula_input, poliza_input)
                    if paciente:
                        st.session_state.logged_in = True
                        st.session_state.paciente = paciente
                        st.session_state.cedula = cedula_input.strip()
                        st.rerun()
                    else:
                        st.error("❌ Cédula o número de póliza incorrectos.")

            st.divider()
            with st.expander("🧪 Credenciales de demo"):
                st.markdown("**Carlos Mendoza** — Plan Premium ✨")
                _c1, _c2 = st.columns(2)
                with _c1:
                    st.caption("Cédula")
                    st.code("0998765432", language=None)
                with _c2:
                    st.caption("Póliza")
                    st.code("POL-2024-00389", language=None)

                st.markdown("**Ana López** — Plan Básico")
                _c1, _c2 = st.columns(2)
                with _c1:
                    st.caption("Cédula")
                    st.code("1712345678", language=None)
                with _c2:
                    st.caption("Póliza")
                    st.code("POL-2024-00101", language=None)

                st.markdown("**Sofía Herrera** — Plan Estándar")
                _c1, _c2 = st.columns(2)
                with _c1:
                    st.caption("Cédula")
                    st.code("0501234567", language=None)
                with _c2:
                    st.caption("Póliza")
                    st.code("POL-2024-00567", language=None)

# ─────────────────────────────────────────────────────────────────────────────
# Hero
# ─────────────────────────────────────────────────────────────────────────────

def _render_hero() -> None:
    st.markdown("# 🏥 Estimador de Copago y Cobertura Médica")
    st.markdown(
        "> Describe tus síntomas y descubre **cuánto cubre tu seguro** "
        "y **cuánto pagarás de tu bolsillo** — antes de pisar la clínica."
    )
    st.divider()


def _render_not_logged() -> None:
    col1, col2, col3 = st.columns(3)
    col1.info("👈 **Inicia sesión** con tu cédula y número de póliza.")
    col2.success("⚡ **Precios en tiempo real** calculados en todos los hospitales.")
    col3.warning("🔒 **Entorno de prueba** — sin datos reales procesados.")

    st.markdown("### ¿Cómo funciona?")
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown("**1️⃣ Login**\nVerifica tu póliza activa.")
    c2.markdown("**2️⃣ Síntomas**\nDescribe tu malestar en lenguaje natural.")
    c3.markdown("**3️⃣ IA + Precios**\nDetecta especialidad y cotiza en todos los hospitales.")
    c4.markdown("**4️⃣ Elige y agenda**\nSelecciona hospital por precio y ubica tu cita.")

# ─────────────────────────────────────────────────────────────────────────────
# Helper: renderizar tarjeta HTML de hospital
# ─────────────────────────────────────────────────────────────────────────────

def _hospital_card_html(h: dict) -> str:
    """Genera el HTML de una tarjeta de hospital con precio calculado."""
    r: CopayResult = h["resultado"]
    tags_html = ""
    for tag in h["tags"]:
        if "cercano" in tag.lower():
            tags_html += f'<span class="tag-cercano">{tag}</span>'
        elif "precio" in tag.lower():
            tags_html += f'<span class="tag-precio">{tag}</span>'

    card_class = "card-hospital card-cercano" if h["es_cercano"] else "card-hospital"

    return f"""
<div class="{card_class}">
  <h4 style="margin:0 0 0.2rem 0;font-size:1rem;">🏥 {h["nombre"]}</h4>
  <p style="margin:0;font-size:0.8rem;opacity:0.65;">📍 {h["sector"]}</p>
  <div style="margin:0.45rem 0 0 0;">{tags_html}</div>
  <hr class="card-divider">
  <p class="precio-seguro">🛡️ Seguro cubre {r.porcentaje_cobertura*100:.0f}%
     &nbsp;→&nbsp; {r.moneda} {r.seguro_paga:.2f}</p>
  <p style="margin:0;font-size:0.75rem;opacity:0.55;">Tarifa ×{r.multiplicador}</p>
  <div style="text-align:center;margin-top:0.6rem;">
    <span style="font-size:0.72rem;opacity:0.65;display:block;">💳 Total que pagas</span>
    <span class="precio-grande">{r.moneda} {r.paciente_paga:.2f}</span>
  </div>
</div>
"""

# ─────────────────────────────────────────────────────────────────────────────
# Flujo 1 — Paso B: tarjetas de hospitales con precios ya calculados
# ─────────────────────────────────────────────────────────────────────────────

def _render_hospital_recommendations() -> None:
    if st.session_state.codigo_rojo:
        st.error(
            "## 🚨 CÓDIGO ROJO — EMERGENCIA MÉDICA DETECTADA\n\n"
            "Los síntomas que describes podrían indicar una **emergencia grave**.\n\n"
            "### ⛑️ Acción inmediata:\n"
            "- 📞 **Llama al 911** ahora mismo\n"
            "- 🏃 Dirígete a **urgencias** de inmediato\n\n"
            "_Estimación de copago suspendida en emergencias._"
        )
        st.button("🔄 Describir nuevos síntomas", on_click=_reset_specialty_step, use_container_width=True)
        return

    especialidad: str = st.session_state.especialidad_detectada
    esp_info: EspecialidadResponse = st.session_state.especialidad_info
    ctx: RouterContext = st.session_state.router_ctx
    hospitales_cotizados: list[dict] = st.session_state.hospitales_cotizados or []

    with st.container(border=True):
        col_res, col_back = st.columns([4, 1])
        with col_res:
            st.success(f"🧬 Especialidad detectada: **{especialidad}**")
            st.caption(f"🎯 Confianza: **{esp_info.confianza}** — _{esp_info.razonamiento}_")
        with col_back:
            st.button("← Síntomas", on_click=_reset_specialty_step, use_container_width=True)

        with st.expander("🗺️ Ver razonamiento del pipeline"):
            st.markdown(f"- **Área:** {ctx.area_normalizada}")
            st.markdown(f"- **Contexto:** {ctx.contexto_clinico}")
            st.markdown("- **Evaluadas:** " + ", ".join(f"`{e}`" for e in ctx.especialidades_probables))

    if not hospitales_cotizados:
        st.error(f"⚠️ No hay hospitales con **{especialidad}** disponible.")
        st.button("← Cambiar síntomas", on_click=_reset_specialty_step, use_container_width=True)
        return

    ubicacion = st.session_state.paciente.get("ubicacion", "")
    st.markdown(f"### 🏥 Opciones disponibles para **{especialidad}**")
    if ubicacion:
        st.caption(
            f"Ordenadas por proximidad a **{ubicacion}** y menor precio. "
            "Selecciona la opción que prefieras."
        )

    n_cols = min(3, len(hospitales_cotizados))
    rows = [hospitales_cotizados[i:i+n_cols] for i in range(0, len(hospitales_cotizados), n_cols)]

    for row in rows:
        cols = st.columns(n_cols)
        for col_idx, h in enumerate(row):
            with cols[col_idx]:
                st.markdown(_hospital_card_html(h), unsafe_allow_html=True)
                if st.button(
                    f"Elegir →",
                    key=f"btn_h_{h['key']}",
                    use_container_width=True,
                    type="secondary",
                ):
                    r: CopayResult = h["resultado"]
                    st.session_state.resultado = r
                    st.session_state.hospital_key = h["key"]
                    st.session_state.pipeline_done = True
                    st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# Flujo 1 — Nueva molestia (IA, dos fases)
# ─────────────────────────────────────────────────────────────────────────────

def _render_flow_nueva_molestia() -> None:
    if st.session_state.specialty_step_done:
        _render_hospital_recommendations()
        return

    st.info("🤖 La IA detecta tu especialidad y cotiza en **todos los hospitales** de inmediato.")

    with st.form("form_molestia"):
        st.markdown("**🗺️ Zona del cuerpo afectada**")
        zona = st.pills(
            "Zona",
            options=ZONAS_PILLS,
            key="f1_zona_pills",
            label_visibility="collapsed",
        )
        sintomas = st.text_area(
            "💬 Describe tus síntomas",
            placeholder=(
                "Ejemplo: Siento presión en el pecho al subir escaleras, "
                "me falta el aire y tengo palpitaciones desde hace 3 días..."
            ),
            height=110,
            key="f1_sintomas",
        )
        submitted = st.form_submit_button(
            "🔬 Analizar con IA y Ver Precios",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        if zona is None:
            st.warning("🗺️ Selecciona una zona del cuerpo.")
        elif not sintomas.strip():
            st.warning("✏️ Escribe al menos un síntoma para continuar.")
        else:
            _run_ai_specialty_extraction(zona, sintomas)
            st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# Flujo 2 — Chequeo preventivo (sin IA)
# ─────────────────────────────────────────────────────────────────────────────

def _render_flow_chequeo() -> None:
    st.info("📋 Cotización instantánea sin análisis de IA. Ideal para chequeos programados.")

    hospital_keys, hospital_nombres = _get_hospitales()

    with st.form("form_chequeo"):
        especialidad = st.selectbox("Especialidad del chequeo", ESPECIALIDADES_CHEQUEO, key="f2_especialidad")
        hospital_sel = st.selectbox("Hospital de preferencia", hospital_nombres, key="f2_hospital")
        submitted = st.form_submit_button("📋 Cotizar Chequeo", type="primary", use_container_width=True)

    if submitted:
        h_key = hospital_keys[hospital_nombres.index(hospital_sel)]
        resultado = calcular_copago(st.session_state.cedula, especialidad, h_key)
        st.session_state.resultado = resultado
        st.session_state.hospital_key = h_key
        st.session_state.pipeline_done = True
        st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# Flujo 3 — Seguimiento post-consulta (sin IA, doctor dinámico, pre-selección)
# ─────────────────────────────────────────────────────────────────────────────

def _render_flow_seguimiento() -> None:
    hospital_keys, hospital_nombres = _get_hospitales()
    uc = st.session_state.paciente.get("ultima_cita")

    # ── Panel de última cita ─────────────────────────────────────────────────
    if uc:
        st.markdown(f"""
<div class="panel-ultima-cita">
  <p style="margin:0;font-size:0.82rem;opacity:0.7;font-weight:600;letter-spacing:0.05em;">
    💡 TU ÚLTIMA ATENCIÓN REGISTRADA
  </p>
  <p style="margin:0.3rem 0 0 0;font-size:1rem;">
    <strong>{uc['especialidad']}</strong> con <strong>{uc['doctor']}</strong>
    &nbsp;·&nbsp; {uc['hospital_nombre']}
  </p>
  <p style="margin:0.2rem 0 0 0;font-size:0.78rem;opacity:0.6;">
    Los campos han sido pre-seleccionados para facilitar tu reagendamiento.
  </p>
</div>
""", unsafe_allow_html=True)

    st.info("🔁 El listado de doctores se actualiza automáticamente según hospital y especialidad.")

    # ── Especialidad (pre-seleccionada si hay ultima_cita) ───────────────────
    esp_default = 0
    if uc and "f3_especialidad" not in st.session_state:
        if uc["especialidad"] in TODAS_ESPECIALIDADES:
            esp_default = TODAS_ESPECIALIDADES.index(uc["especialidad"])

    col_esp, col_hosp = st.columns(2)
    with col_esp:
        especialidad = st.selectbox(
            "Especialidad",
            TODAS_ESPECIALIDADES,
            index=esp_default,
            key="f3_especialidad",
            on_change=_on_f3_selection_change,
        )

    # ── Hospital (pre-seleccionado si hay ultima_cita) ───────────────────────
    hosp_default = 0
    if uc and "f3_hospital_idx" not in st.session_state:
        if uc["hospital"] in hospital_keys:
            hosp_default = hospital_keys.index(uc["hospital"])

    with col_hosp:
        hospital_idx = st.selectbox(
            "Hospital",
            options=range(len(hospital_nombres)),
            format_func=lambda i: hospital_nombres[i],
            index=hosp_default,
            key="f3_hospital_idx",
            on_change=_on_f3_selection_change,
        )

    h_key = hospital_keys[hospital_idx]
    doctores = _get_doctores(h_key, especialidad)

    if doctores == ["Sin disponibilidad en este hospital"]:
        st.warning(
            f"⚠️ **{hospital_nombres[hospital_idx]}** no tiene **{especialidad}** disponible. "
            "Elige otro hospital o especialidad."
        )
        return

    # ── Doctor (pre-seleccionado si hay ultima_cita y coincide) ─────────────
    doc_default = 0
    if uc and "f3_doctor" not in st.session_state:
        uc_doctor = uc.get("doctor")
        # Solo pre-seleccionar si el hospital Y especialidad coinciden
        if (
            uc.get("hospital") == h_key
            and uc.get("especialidad") == especialidad
            and uc_doctor in doctores
        ):
            doc_default = doctores.index(uc_doctor)

    doctor = st.selectbox("👨‍⚕️ Doctor disponible", doctores, index=doc_default, key="f3_doctor")

    st.divider()
    if st.button("🔁 Cotizar Seguimiento", type="primary", use_container_width=True):
        resultado = calcular_copago(st.session_state.cedula, especialidad, h_key)
        st.session_state.resultado = resultado
        st.session_state.hospital_key = h_key
        st.session_state.doctor_presel = doctor
        st.session_state.pipeline_done = True
        st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# Selector de motivo + despacho al flujo
# ─────────────────────────────────────────────────────────────────────────────

def _render_motivo_y_flujo() -> None:
    st.subheader("¿Cuál es el motivo de tu consulta?")
    motivo = st.selectbox(
        "Motivo",
        MOTIVOS,
        key="motivo_sel",
        label_visibility="collapsed",
        on_change=_on_motivo_change,
    )
    st.divider()

    if motivo == MOTIVOS[0]:
        _render_flow_nueva_molestia()
    elif motivo == MOTIVOS[1]:
        _render_flow_chequeo()
    else:
        _render_flow_seguimiento()

# ─────────────────────────────────────────────────────────────────────────────
# Métricas financieras (compartido)
# ─────────────────────────────────────────────────────────────────────────────

def _render_financial_metrics(resultado: CopayResult) -> None:
    if resultado.multiplicador != 1.0:
        st.caption(
            f"💡 Tarifa ajustada por **{resultado.hospital_nombre}** "
            f"(×{resultado.multiplicador} sobre precio de catálogo)."
        )
    col1, col2, col3 = st.columns(3)
    col1.metric(
        "📊 Tarifa base de consulta",
        f"{resultado.moneda} {resultado.costo_base:.2f}",
    )
    col2.metric(
        f"🛡️ Tu seguro cubre ({resultado.porcentaje_cobertura * 100:.0f}%)",
        f"{resultado.moneda} {resultado.seguro_paga:.2f}",
        delta=f"−{resultado.moneda} {resultado.seguro_paga:.2f}",
        delta_color="inverse",
    )
    col3.metric(
        "💳 Tú pagas de tu bolsillo",
        f"{resultado.moneda} {resultado.paciente_paga:.2f}",
        delta=f"Copago fijo: {resultado.moneda} {resultado.copago_fijo:.2f}",
        delta_color="off",
    )
    st.progress(resultado.porcentaje_cobertura)

# ─────────────────────────────────────────────────────────────────────────────
# Resultados (post-cotización)
# ─────────────────────────────────────────────────────────────────────────────

def _render_results() -> bool:
    resultado: CopayResult | None = st.session_state.resultado
    if resultado is None:
        return False

    if resultado.error and resultado.estado_poliza == "Inactiva":
        st.warning(
            f"## ⚠️ Póliza Inactiva\n\n"
            f"La póliza de **{resultado.nombre}** no está vigente. "
            "Contacta a tu aseguradora para reactivarla."
        )
        st.button("🔄 Nueva consulta", on_click=_reset_pipeline, use_container_width=True)
        return False

    if resultado.error:
        st.error(f"❌ {resultado.error}")
        st.button("🔄 Nueva consulta", on_click=_reset_pipeline, use_container_width=True)
        return False

    st.subheader("✅ Cotización seleccionada")
    with st.container(border=True):
        col_esp, col_plan, col_hosp = st.columns(3)
        col_esp.metric("🩺 Especialidad", resultado.especialidad)
        col_plan.metric("📄 Plan activo", resultado.plan)
        col_hosp.metric("🏥 Hospital", resultado.hospital_nombre)

    st.markdown("---")
    st.markdown("### 💵 Desglose de Costos")
    _render_financial_metrics(resultado)
    return True

# ─────────────────────────────────────────────────────────────────────────────
# Agendamiento
# ─────────────────────────────────────────────────────────────────────────────

def _render_scheduling(resultado: CopayResult) -> None:
    st.markdown("---")
    st.subheader("📅 Finalizar Agendamiento")

    doctores = _get_doctores(st.session_state.hospital_key, resultado.especialidad)
    presel = st.session_state.doctor_presel
    default_idx = doctores.index(presel) if presel and presel in doctores else 0
    doctor = st.selectbox("👨‍⚕️ Doctor", doctores, index=default_idx, key="sched_doctor")

    col_d, col_h = st.columns(2)
    with col_d:
        fecha = st.date_input("📆 Fecha de consulta", min_value=date.today(), key="sched_fecha")
    with col_h:
        hora = st.time_input("⏰ Hora de consulta", value=dtime(9, 0), step=1800, key="sched_hora")

    st.divider()
    col_btn, col_back = st.columns([3, 1])
    with col_btn:
        if st.button("✅ Confirmar y Agendar Cita", type="primary", use_container_width=True):
            st.session_state.cita_info = {
                "paciente": resultado.nombre,
                "doctor": doctor,
                "hospital": resultado.hospital_nombre,
                "especialidad": resultado.especialidad,
                "plan": resultado.plan,
                "fecha": fecha,
                "hora": hora,
                "total": resultado.paciente_paga,
                "moneda": resultado.moneda,
            }
            st.session_state.cita_agendada = True
            st.rerun()
    with col_back:
        st.button("← Nueva cotización", on_click=_reset_pipeline, use_container_width=True)

# ─────────────────────────────────────────────────────────────────────────────
# Confirmación final
# ─────────────────────────────────────────────────────────────────────────────

def _render_cita_agendada() -> None:
    info = st.session_state.cita_info
    st.success(
        f"## ✅ ¡Consulta agendada exitosamente!\n\n"
        f"Gracias por su confianza, **{info['paciente']}**. "
        "Recibirá una confirmación en los próximos minutos."
    )
    st.markdown("### 📋 Resumen de su cita")
    with st.container(border=True):
        col_izq, col_der = st.columns(2)
        with col_izq:
            st.markdown(f"**👤 Paciente:** {info['paciente']}")
            st.markdown(f"**🏥 Hospital:** {info['hospital']}")
            st.markdown(f"**🩺 Especialidad:** {info['especialidad']}")
            st.markdown(f"**👨‍⚕️ Doctor:** {info['doctor']}")
            st.markdown(f"**📄 Plan:** {info['plan']}")
        with col_der:
            st.markdown(f"**📅 Fecha:** {info['fecha'].strftime('%d/%m/%Y')}")
            st.markdown(f"**⏰ Hora:** {info['hora'].strftime('%H:%M')}")
            st.metric("💳 Total a pagar en ventanilla", f"{info['moneda']} {info['total']:.2f}")

    st.divider()
    st.button("🔄 Realizar nueva consulta", on_click=_reset_pipeline, use_container_width=True)

# ─────────────────────────────────────────────────────────────────────────────
# Entry point — máquina de estados
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    _load_css()
    _render_sidebar()
    _render_hero()

    if not st.session_state.logged_in:
        _render_not_logged()
        return

    if st.session_state.cita_agendada:
        _render_cita_agendada()
        return

    if st.session_state.pipeline_done:
        show_scheduling = _render_results()
        if show_scheduling:
            _render_scheduling(st.session_state.resultado)
        return

    _render_motivo_y_flujo()


main()

# ─────────────────────────────────────────────────────────────────────────────
# Footer
# ─────────────────────────────────────────────────────────────────────────────

st.divider()
st.caption(
    "⚕️ **Aviso legal:** Este sistema emplea Inteligencia Artificial para triaje "
    "**administrativo** y estimación de copago únicamente. "
    "**No constituye un diagnóstico médico oficial** ni reemplaza la evaluación "
    "de un profesional de la salud habilitado. Los resultados son orientativos. "
    "En caso de emergencia real, llama al **911** de inmediato. "
    "| MediCopago © 2025 — Entorno de demostración. Sin valor diagnóstico."
)
