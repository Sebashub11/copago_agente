"""
Agente de enrutamiento: convierte el área del cuerpo seleccionada por el usuario
en un contexto médico enriquecido que guía al specialty_extractor.
"""
from __future__ import annotations

import os
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

_SYSTEM_PROMPT = """Eres un router médico experto. Recibirás el área del cuerpo que
seleccionó el usuario y debes generar un contexto clínico conciso (máximo 2 oraciones)
que ayude a identificar la especialidad médica correcta.

El contexto debe mencionar las especialidades médicas más probables para esa área,
usando EXACTAMENTE estos nombres de especialidades disponibles:
Medicina General, Cardiología, Gastroenterología, Traumatología, Neurología,
Otorrinolaringología, Oftalmología, Neumología, Urología, Ginecología,
Dermatología, Psicología, Pediatría, Endocrinología, Reumatología.

Responde con el JSON estructurado solicitado."""


class RouterContext(BaseModel):
    area_normalizada: str
    contexto_clinico: str
    especialidades_probables: list[str]


def enrutar_area(area_cuerpo: str) -> RouterContext:
    """
    Enruta el área del cuerpo hacia un contexto clínico estructurado.

    Args:
        area_cuerpo: Área seleccionada por el usuario (ej: "pecho", "abdomen", "cabeza").

    Returns:
        RouterContext con contexto clínico y especialidades candidatas.
    """
    completion = _client.chat.completions.parse(
        model="gpt-4o-mini",
        temperature=0,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Área del cuerpo seleccionada: {area_cuerpo}"},
        ],
        response_format=RouterContext,
    )
    return completion.choices[0].message.parsed
