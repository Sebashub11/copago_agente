"""
Calculador determinista de copago y cobertura médica.
Regla estricta: sin lógica de IA, sin llamadas externas, solo aritmética pura.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import json
import os


DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "mock_data.json")


@dataclass(frozen=True)
class CopayResult:
    cedula: str
    nombre: str
    plan: str
    especialidad: str
    hospital_nombre: str
    multiplicador: float
    costo_base: float
    copago_fijo: float
    seguro_paga: float
    paciente_paga: float
    porcentaje_cobertura: float
    moneda: str
    estado_poliza: str
    error: Optional[str] = None


def _load_data() -> dict:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _error_result(
    cedula: str,
    especialidad: str,
    hospital_nombre: str,
    multiplicador: float,
    moneda: str,
    mensaje: str,
    nombre: str = "Desconocido",
    plan: str = "",
    estado_poliza: str = "",
) -> CopayResult:
    """Construye un CopayResult de error para evitar repetición."""
    return CopayResult(
        cedula=cedula,
        nombre=nombre,
        plan=plan,
        especialidad=especialidad,
        hospital_nombre=hospital_nombre,
        multiplicador=multiplicador,
        costo_base=0,
        copago_fijo=0,
        seguro_paga=0,
        paciente_paga=0,
        porcentaje_cobertura=0,
        moneda=moneda,
        estado_poliza=estado_poliza,
        error=mensaje,
    )


def calcular_copago(cedula: str, especialidad: str, hospital_key: str) -> CopayResult:
    """
    Calcula copago y cobertura para un paciente, especialidad y hospital dados.

    El costo base de la consulta se ajusta multiplicando el precio de catálogo
    por el multiplicador_precio del hospital seleccionado.

    Args:
        cedula: Número de cédula del paciente.
        especialidad: Nombre exacto de la especialidad (debe estar en el catálogo).
        hospital_key: Clave del hospital en mock_data.json (ej. 'hospital_metropolitano').

    Returns:
        CopayResult con todos los campos calculados, o error != None si hay problema.
    """
    data = _load_data()
    moneda = data.get("moneda", "USD")

    hospital = data["hospitales"].get(hospital_key)
    if hospital is None:
        return _error_result(
            cedula=cedula, especialidad=especialidad,
            hospital_nombre="Desconocido", multiplicador=1.0, moneda=moneda,
            mensaje=f"Hospital '{hospital_key}' no encontrado en el sistema.",
        )

    hospital_nombre: str = hospital["nombre"]
    multiplicador: float = float(hospital["multiplicador_precio"])

    paciente = data["pacientes"].get(cedula)
    if paciente is None:
        return _error_result(
            cedula=cedula, especialidad=especialidad,
            hospital_nombre=hospital_nombre, multiplicador=multiplicador, moneda=moneda,
            mensaje=f"Cédula '{cedula}' no encontrada en el sistema.",
        )

    if paciente["estado_poliza"] == "Inactiva":
        return _error_result(
            cedula=cedula, especialidad=especialidad,
            hospital_nombre=hospital_nombre, multiplicador=multiplicador, moneda=moneda,
            nombre=paciente["nombre"], plan=paciente["plan"], estado_poliza="Inactiva",
            mensaje="La póliza del paciente está inactiva. No hay cobertura disponible.",
        )

    plan_nombre = paciente["plan"]
    plan = data["seguros"].get(plan_nombre)
    if plan is None:
        return _error_result(
            cedula=cedula, especialidad=especialidad,
            hospital_nombre=hospital_nombre, multiplicador=multiplicador, moneda=moneda,
            nombre=paciente["nombre"], plan=plan_nombre,
            estado_poliza=paciente["estado_poliza"],
            mensaje=f"Plan '{plan_nombre}' no configurado en el sistema.",
        )

    cobertura = plan["coberturas"].get(especialidad)
    if cobertura is None:
        return _error_result(
            cedula=cedula, especialidad=especialidad,
            hospital_nombre=hospital_nombre, multiplicador=multiplicador, moneda=moneda,
            nombre=paciente["nombre"], plan=plan_nombre,
            estado_poliza=paciente["estado_poliza"],
            mensaje=f"La especialidad '{especialidad}' no está cubierta en {plan_nombre}.",
        )

    # ── Aritmética pura con precio ajustado por hospital ────────────────────
    costo_base_catalogo: float = data["costos_consulta_base"].get(especialidad, 0.0)
    costo_base: float = round(costo_base_catalogo * multiplicador, 2)
    copago_fijo: float = float(cobertura["copago_fijo"])
    porcentaje: float = float(cobertura["porcentaje_cobertura"])

    seguro_paga = round(costo_base * porcentaje, 2)
    paciente_paga = round(copago_fijo + (costo_base - seguro_paga), 2)

    return CopayResult(
        cedula=cedula,
        nombre=paciente["nombre"],
        plan=plan_nombre,
        especialidad=especialidad,
        hospital_nombre=hospital_nombre,
        multiplicador=multiplicador,
        costo_base=costo_base,
        copago_fijo=copago_fijo,
        seguro_paga=seguro_paga,
        paciente_paga=paciente_paga,
        porcentaje_cobertura=porcentaje,
        moneda=moneda,
        estado_poliza=paciente["estado_poliza"],
        error=None,
    )
