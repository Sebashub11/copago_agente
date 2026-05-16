"""
Agente extractor de especialidad: usa gpt-4o-mini con Structured Outputs para mapear
síntomas a UNA de las 15 especialidades exactas del catálogo mock_data.json.
El LLM NUNCA calcula dinero; solo clasifica la especialidad.
"""
from __future__ import annotations

import os
from typing import Literal
from pydantic import BaseModel, field_validator
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

# Catálogo de especialidades — debe coincidir 1:1 con mock_data.json
EspecialidadLiteral = Literal[
    "Medicina General",
    "Cardiología",
    "Gastroenterología",
    "Traumatología",
    "Neurología",
    "Otorrinolaringología",
    "Oftalmología",
    "Neumología",
    "Urología",
    "Ginecología",
    "Dermatología",
    "Psicología",
    "Pediatría",
    "Endocrinología",
    "Reumatología",
]

_SYSTEM_PROMPT = """Eres un clasificador médico experto. Tu tarea es leer los síntomas
del paciente y el contexto del área del cuerpo afectada, y determinar cuál especialidad
médica es la MÁS adecuada para su atención.

REGLA CRÍTICA: Debes elegir EXACTAMENTE una especialidad de esta lista (copia el texto
tal cual, sin variaciones ortográficas ni abreviaciones):

Medicina General | Cardiología | Gastroenterología | Traumatología | Neurología |
Otorrinolaringología | Oftalmología | Neumología | Urología | Ginecología |
Dermatología | Psicología | Pediatría | Endocrinología | Reumatología

Si los síntomas son ambiguos o no encajan claramente, elige Medicina General.
Responde con el JSON estructurado solicitado."""


class EspecialidadResponse(BaseModel):
    especialidad: EspecialidadLiteral
    confianza: Literal["alta", "media", "baja"]
    razonamiento: str  # Máximo 1 oración explicando la elección

    @field_validator("especialidad")
    @classmethod
    def validar_especialidad(cls, v: str) -> str:
        """Garantiza que el valor sea parte del catálogo (doble seguro)."""
        catalogo = {
            "Medicina General", "Cardiología", "Gastroenterología", "Traumatología",
            "Neurología", "Otorrinolaringología", "Oftalmología", "Neumología",
            "Urología", "Ginecología", "Dermatología", "Psicología",
            "Pediatría", "Endocrinología", "Reumatología",
        }
        if v not in catalogo:
            raise ValueError(f"Especialidad '{v}' no existe en el catálogo del sistema.")
        return v


def extraer_especialidad(sintomas: str, contexto_area: str = "") -> EspecialidadResponse:
    """
    Extrae la especialidad médica apropiada a partir de síntomas y contexto de área.

    Args:
        sintomas: Descripción libre de síntomas del paciente.
        contexto_area: Contexto clínico generado por router_agent (opcional).

    Returns:
        EspecialidadResponse con la especialidad validada del catálogo.

    Raises:
        ValueError: Si OpenAI devuelve una especialidad fuera del catálogo (nunca debería ocurrir).
    """
    user_content = f"Síntomas: {sintomas}"
    if contexto_area:
        user_content += f"\nContexto del área: {contexto_area}"

    completion = _client.chat.completions.parse(
        model="gpt-4o-mini",
        temperature=0,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        response_format=EspecialidadResponse,
    )

    result = completion.choices[0].message.parsed
    if result is None:
        raise ValueError("El modelo no pudo generar una respuesta estructurada válida.")
    return result
