# MediCopago 🏥

> **Plataforma Insurtech de estimación agéntica de copago médico.**
> Conoce cuánto cubre tu seguro y cuánto pagarás de tu bolsillo — antes de pisar la clínica.

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.x-red)](https://streamlit.io)
[![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-green)](https://openai.com)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-purple)](https://docs.pydantic.dev)

---

## Elevator Pitch

En Ecuador, el 68 % de los asegurados no sabe cuánto pagará en ventanilla hasta que ya está en la clínica. **MediCopago** resuelve esto en segundos: el paciente describe sus síntomas en lenguaje natural, una pipeline de agentes IA identifica la especialidad médica correcta y cotiza simultáneamente en todos los hospitales disponibles, mostrando precio final, porcentaje de cobertura y copago en tiempo real.

**Regla de oro del sistema:** el LLM solo clasifica. Toda la aritmética de dinero la ejecuta un motor local determinista y auditable — sin alucinaciones de precios, sin dependencia de tokens para calcular.

---

## Características Principales

| Feature | Descripción |
|---|---|
| **Triage inteligente** | Detección automática de Código Rojo (emergencias) antes de cualquier cotización |
| **Pipeline de 4 etapas** | Triage → Router corporal → Extractor de especialidad → Cotización en batch |
| **Motor matemático aislado** | Cero IA en los números: copago calculado con aritmética pura sobre JSON |
| **Cotización en batch** | Todos los hospitales disponibles se cotizan en segundo plano de forma simultánea |
| **Preselección contextual** | En seguimientos, los formularios se autocompletan con la última cita del paciente |
| **Structured Outputs** | Respuestas del LLM 100 % tipadas con Pydantic — sin parseo frágil de strings |
| **UI Glassmorphism** | Tarjetas de hospital con tags de precio y proximidad, animaciones CSS |

---

## Arquitectura

```
┌──────────────────────────────────────────────────────────┐
│                    app.py  (Streamlit)                    │
│   Máquina de estados: Login → Motivo → Flujo → Cita      │
└────────────────────┬─────────────────────────────────────┘
                     │
       ┌─────────────▼──────────────────────────────────┐
       │           Pipeline de Agentes IA               │
       │   (GPT-4o-mini · Pydantic Structured Output)   │
       │                                                │
       │   triage_agent ──► router_agent                │
       │                         │                     │
       │                  specialty_extractor           │
       └─────────────────────────┬──────────────────────┘
                                 │  especialidad validada
       ┌─────────────────────────▼──────────────────────┐
       │            copay_calculator.py                  │
       │   Motor determinista · sin IA · aritmética pura │
       │   Entrada: cédula + especialidad + hospital      │
       │   Salida:  CopayResult (dataclass frozen)        │
       └──────────────────────────────────────────────────┘
```

### Responsabilidades por módulo

| Módulo | Responsabilidad |
|---|---|
| `agents/triage_agent.py` | Clasifica si los síntomas son una emergencia (Código Rojo) |
| `agents/router_agent.py` | Convierte el área corporal en un contexto clínico estructurado |
| `agents/specialty_extractor.py` | Mapea síntomas a exactamente 1 de 15 especialidades del catálogo |
| `calculator/copay_calculator.py` | Calcula copago y cobertura — sin ninguna llamada a IA |
| `data/mock_data.json` | Fuente única de verdad: pacientes, planes, hospitales y precios |

### Flujos de usuario

1. **Nueva molestia** — Pipeline IA completo: triage + router + especialidad + cotización en batch
2. **Chequeo preventivo** — Cotización directa sin análisis IA, ideal para chequeos programados
3. **Seguimiento post-consulta** — Pre-selección automática basada en el historial del paciente

---

## Instalación

```bash
# 1. Clonar el repositorio
git clone https://github.com/TU-USUARIO/medicopago.git
cd medicopago

# 2. Crear entorno virtual
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar variables de entorno
cp .env.template .env
# Editar .env y agregar tu OPENAI_API_KEY real

# 5. Ejecutar la aplicación
streamlit run app.py
```

---

## Casos de Prueba

El script `test_pipeline.py` valida el pipeline completo en modo CLI, sin interfaz gráfica:

```bash
python test_pipeline.py
```

| Caso | Paciente | Plan | Escenario esperado |
|---|---|---|---|
| **A** | Carlos Mendoza | Premium | Síntoma cardíaco → pipeline completo → factura |
| **B** | Ana López | Básico | Síntoma digestivo → pipeline completo → factura |
| **C** | — | — | Póliza incorrecta → acceso denegado en login |
| **D** | Luis Pérez | Básico | Póliza inactiva → error de cobertura |

### Credenciales de demo (UI)

| Paciente | Cédula | Póliza | Plan |
|---|---|---|---|
| Carlos Mendoza | `0998765432` | `POL-2024-00389` | Premium ✨ |
| Ana López | `1712345678` | `POL-2024-00101` | Básico |
| Sofía Herrera | `0501234567` | `POL-2024-00567` | Estándar |

---

## Stack Tecnológico

| Capa | Tecnología |
|---|---|
| Frontend | Streamlit + CSS Glassmorphism inyectado |
| LLM | GPT-4o-mini vía OpenAI API (Structured Outputs) |
| Validación | Pydantic v2 |
| Motor de precios | Python puro — aritmética determinista |
| Datos | `mock_data.json` — listo para migrar a PostgreSQL |

---

## Aviso Legal

Este sistema emplea Inteligencia Artificial para triaje **administrativo** y estimación de copago únicamente. No constituye un diagnóstico médico oficial ni reemplaza la evaluación de un profesional de la salud habilitado. Los resultados son orientativos. En caso de emergencia real, llama al **911** de inmediato.

---

*MediCopago © 2025 — Desarrollado para Hackathon. Entorno de demostración sin valor diagnóstico.*
