"""
Prueba de humo del pipeline completo: mock_login → triage → router → extractor → calculadora.
Ejecutar desde la raíz del proyecto: python test_pipeline.py
"""
from __future__ import annotations

import json
import os
import sys

from dotenv import load_dotenv

load_dotenv()

if not os.environ.get("OPENAI_API_KEY") or "REEMPLAZA" in os.environ.get("OPENAI_API_KEY", ""):
    sys.exit(
        "\n[ERROR] Configura tu OPENAI_API_KEY en el archivo .env antes de ejecutar.\n"
        "        Abre .env y reemplaza el placeholder con tu clave real.\n"
    )

from agents.triage_agent import es_emergencia
from agents.router_agent import enrutar_area
from agents.specialty_extractor import extraer_especialidad
from calculator.copay_calculator import calcular_copago

_DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "mock_data.json")


def mock_login(cedula: str, poliza_ingresada: str) -> dict | None:
    """
    Valida que la cédula exista y que el número de póliza coincida.
    Retorna los datos del paciente si es válido, None si falla.
    """
    with open(_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    paciente = data["pacientes"].get(cedula)
    if paciente is None:
        return None
    if paciente.get("numero_poliza") != poliza_ingresada:
        return None
    return paciente


def _imprimir_factura(result) -> None:
    linea = "─" * 50
    print(f"\n{'═' * 50}")
    print(f"  ESTIMACIÓN DE COPAGO Y COBERTURA")
    print(f"{'═' * 50}")
    print(f"  Paciente   : {result.nombre}")
    print(f"  Cédula     : {result.cedula}")
    print(f"  Plan       : {result.plan}")
    print(f"  Especialidad: {result.especialidad}")
    print(linea)
    print(f"  Costo base consulta : {result.moneda} {result.costo_base:.2f}")
    print(f"  Cobertura del seguro: {result.porcentaje_cobertura * 100:.0f}%  →  {result.moneda} {result.seguro_paga:.2f}")
    print(f"  Copago fijo         :           {result.moneda} {result.copago_fijo:.2f}")
    print(linea)
    print(f"  TOTAL QUE PAGA EL PACIENTE: {result.moneda} {result.paciente_paga:.2f}")
    print(f"{'═' * 50}\n")


def correr_prueba_paciente(
    cedula: str,
    poliza_ingresada: str,
    area_cuerpo: str,
    sintomas_texto: str,
    hospital_key: str = "hospital_metropolitano",
) -> None:
    print(f"\n{'#' * 50}")
    print(f"  INICIANDO PRUEBA DE PIPELINE")
    print(f"  Cédula: {cedula}  |  Póliza: {poliza_ingresada}")
    print(f"{'#' * 50}")

    print("\n[PASO 1] Validando credenciales...")
    paciente = mock_login(cedula, poliza_ingresada)
    if paciente is None:
        print(f"  ✗ ACCESO DENEGADO — Cédula o número de póliza incorrectos.")
        return
    print(f"  ✓ Acceso concedido. Bienvenido/a, {paciente['nombre']} ({paciente['plan']})")

    print(f"\n[PASO 2] Analizando síntomas para triage...")
    print(f"  Síntomas: \"{sintomas_texto}\"")
    emergencia = es_emergencia(sintomas_texto)
    if emergencia:
        print("  ⚠  CÓDIGO ROJO — Se detectó una posible emergencia médica.")
        print("     Llame al 911 o diríjase a urgencias de inmediato.")
        print("     El flujo de estimación de copago queda suspendido.")
        return
    print("  ✓ Sin señales de emergencia. Procediendo a consulta normal.")

    print(f"\n[PASO 3] Enrutando área del cuerpo: \"{area_cuerpo}\"...")
    contexto = enrutar_area(area_cuerpo)
    print(f"  Área normalizada     : {contexto.area_normalizada}")
    print(f"  Contexto clínico     : {contexto.contexto_clinico}")
    print(f"  Especialidades candidatas: {', '.join(contexto.especialidades_probables)}")

    print(f"\n[PASO 4] Extrayendo especialidad con gpt-4o-mini (Structured Output)...")
    respuesta = extraer_especialidad(sintomas_texto, contexto.contexto_clinico)
    print(f"  Especialidad detectada: {respuesta.especialidad}")
    print(f"  Confianza             : {respuesta.confianza}")
    print(f"  Razonamiento          : {respuesta.razonamiento}")

    print(f"\n[PASO 5] Calculando copago (sin IA — aritmética pura)...")
    resultado = calcular_copago(cedula, respuesta.especialidad, hospital_key)
    print(f"  Hospital : {resultado.hospital_nombre} (x{resultado.multiplicador})")

    if resultado.error:
        print(f"  ✗ Error en calculadora: {resultado.error}")
        return

    _imprimir_factura(resultado)


if __name__ == "__main__":

    # CASO A — Carlos Mendoza, Plan Premium, síntoma cardíaco (no emergencia)
    correr_prueba_paciente(
        cedula="0998765432",
        poliza_ingresada="POL-2024-00389",
        area_cuerpo="pecho",
        sintomas_texto=(
            "Siento una presión leve en el pecho cuando subo escaleras "
            "y me canso más rápido que antes, desde hace dos semanas."
        ),
    )

    # CASO B — Ana López, Plan Básico, síntoma digestivo
    correr_prueba_paciente(
        cedula="1712345678",
        poliza_ingresada="POL-2024-00101",
        area_cuerpo="abdomen",
        sintomas_texto=(
            "Tengo dolor en la parte superior del abdomen después de comer, "
            "náuseas ocasionales y acidez frecuente."
        ),
    )

    # CASO C — Póliza incorrecta (debe fallar el login)
    correr_prueba_paciente(
        cedula="0998765432",
        poliza_ingresada="POL-0000-FALSA",
        area_cuerpo="cabeza",
        sintomas_texto="Dolor de cabeza.",
    )

    # CASO D — Luis Pérez, póliza inactiva (debe calcular y mostrar error de cobertura)
    correr_prueba_paciente(
        cedula="1122334455",
        poliza_ingresada="POL-2023-00412",
        area_cuerpo="rodilla",
        sintomas_texto="Me duele la rodilla derecha al caminar y noto inflamación.",
    )
