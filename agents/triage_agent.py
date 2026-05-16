"""
Agente de triage: detecta si los síntomas describen una emergencia médica (Código Rojo).
Retorna True si requiere atención inmediata, False si puede ser atendido por cita normal.
"""
from __future__ import annotations

import os
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

_SYSTEM_PROMPT = """Eres un asistente médico de triage de primer nivel.
Tu única tarea es determinar si los síntomas descritos constituyen una EMERGENCIA MÉDICA
que requiere atención inmediata (Código Rojo).

Considera emergencia si hay indicios de:
- Dolor torácico intenso o dificultad respiratoria severa
- Pérdida de conciencia o convulsiones
- Sangrado abundante o incontrolable
- Signos de infarto o ACV (parálisis facial, confusión súbita, pérdida de habla)
- Trauma grave o fractura expuesta
- Reacción alérgica severa (anafilaxia)
- Dolor abdominal agudo e intenso

Responde ÚNICAMENTE con el JSON estructurado solicitado. Sin explicaciones adicionales."""


class _TriageResponse(BaseModel):
    es_emergencia: bool
    señal_detectada: str  # Breve descripción de la señal de alarma, o "ninguna"


def es_emergencia(sintomas: str) -> bool:
    """
    Analiza los síntomas y retorna True si se detecta una emergencia médica (Código Rojo).

    Args:
        sintomas: Descripción libre de síntomas del paciente.

    Returns:
        True si es emergencia, False si es consulta normal.
    """
    completion = _client.chat.completions.parse(
        model="gpt-4o-mini",
        temperature=0,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Síntomas reportados: {sintomas}"},
        ],
        response_format=_TriageResponse,
    )
    result = completion.choices[0].message.parsed
    return result.es_emergencia
