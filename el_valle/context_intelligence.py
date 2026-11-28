"""Local contextual intelligence contracts for calendar and supply risks.

External information is stored only after a human import or a future adapter
retrieves it.  Analysis never fetches the network, never blocks operations and
never changes inventory or purchase records.  A matching event is evidence to
review, not proof that it will change demand or supply.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Iterable
from uuid import uuid4
from zoneinfo import ZoneInfo

from el_valle.intelligence import demand_baseline, purchase_recommendations


LA_PAZ = ZoneInfo("America/La_Paz")
RISK_TYPES = {"riesgo_abastecimiento", "clima", "extraordinario"}
EVENT_TYPES = {"feriado_nacional", "feriado_regional", "festividad", "evento_local", "deportivo", "vacaciones", "fin_semana_largo", "riesgo_abastecimiento", "clima", "extraordinario"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _date(value, label: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise ValueError(f"{label} debe usar formato AAAA-MM-DD.") from exc


def _period(start=None, end=None):
    start_date = _date(start, "La fecha inicial") if start else None
    end_date = _date(end, "La fecha final") if end else None
    if start_date and end_date and end_date < start_date:
        raise ValueError("La fecha final no puede ser anterior a la inicial.")
    return start_date, end_date


def restaurant_configuration(connection) -> dict:
    values = {row["setting_key"]: row["setting_value"] for row in connection.execute("SELECT setting_key, setting_value FROM restaurant_settings")}
    return {
        "name": values.get("restaurant_name", ""),
        "city": values.get("city", ""),
        "department": values.get("department", ""),
        "country": values.get("country", ""),
        "timezone": values.get("timezone", "America/La_Paz"),
    }


def configure_restaurant(connection, values: dict, actor: str) -> dict:
    allowed = {"restaurant_name", "city", "department", "country", "timezone"}
    unknown = set(values) - allowed
    if unknown:
        raise ValueError("Configuración desconocida.")
    zone = values.get("timezone")
    if zone:
        try:
            ZoneInfo(str(zone))
        except Exception as exc:
            raise ValueError("Zona horaria inválida.") from exc
    stamp = _now()
    with connection:
        for key, value in values.items():
            if value is None:
                continue
            connection.execute(
                """INSERT INTO restaurant_settings(setting_key, setting_value, updated_at, updated_by)
                   VALUES (?, ?, ?, ?) ON CONFLICT(setting_key) DO UPDATE SET
                   setting_value=excluded.setting_value, updated_at=excluded.updated_at, updated_by=excluded.updated_by""",
                (key, str(value).strip(), stamp, actor),
            )
    return restaurant_configuration(connection)


def create_source(connection, name: str, source_type: str = "manual", base_url: str | None = None) -> dict:
    if source_type not in {"manual", "rss", "api", "csv", "json"}:
        raise ValueError("Tipo de fuente inválido.")
    if not str(name).strip():
        raise ValueError("La fuente necesita un nombre.")
    source_id, stamp = str(uuid4()), _now()
    with connection:
        connection.execute("INSERT INTO external_sources(id,name,source_type,base_url,created_at,updated_at) VALUES (?,?,?,?,?,?)", (source_id, str(name).strip(), source_type, base_url or None, stamp, stamp))
    return {"id": source_id, "name": str(name).strip(), "source_type": source_type, "base_url": base_url or None}


def create_event(connection, payload: dict, actor: str) -> dict:
    required = ("title", "event_type", "starts_at", "ends_at")
    if any(not str(payload.get(key, "")).strip() for key in required):
        raise ValueError("El acontecimiento necesita título, tipo y fechas.")
    event_type = str(payload["event_type"])
    if event_type not in EVENT_TYPES:
        raise ValueError("Tipo de acontecimiento inválido.")
    start, end = _period(payload["starts_at"], payload["ends_at"])
    source_id = payload.get("source_id") or None
    if source_id and connection.execute("SELECT 1 FROM external_sources WHERE id=?", (source_id,)).fetchone() is None:
        raise ValueError("Fuente inexistente.")
    ingredient_ids = tuple(dict.fromkeys(payload.get("ingredient_ids") or ()))
    for ingredient_id in ingredient_ids:
        if connection.execute("SELECT 1 FROM ingredients WHERE id=?", (ingredient_id,)).fetchone() is None:
            raise ValueError("Insumo relacionado inexistente.")
    if payload.get("timezone"):
        try:
            ZoneInfo(str(payload["timezone"]))
        except Exception as exc:
            raise ValueError("Zona horaria inválida.") from exc
    event_id, stamp = str(uuid4()), _now()
    with connection:
        connection.execute(
            """INSERT INTO external_events(id,title,event_type,starts_at,ends_at,city,department,country,timezone,description,source_id,source_url,published_at,fetched_at,review_status,uncertainty,synthetic,created_by,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (event_id, str(payload["title"]).strip(), event_type, start.isoformat(), end.isoformat(), payload.get("city") or None,
             payload.get("department") or None, payload.get("country") or None, payload.get("timezone") or "America/La_Paz",
             payload.get("description") or None, source_id, payload.get("source_url") or None, payload.get("published_at") or None,
             payload.get("fetched_at") or stamp, payload.get("review_status") or "pendiente_revision", payload.get("uncertainty") or "media",
             1 if payload.get("synthetic") else 0, actor, stamp, stamp),
        )
        for ingredient_id in ingredient_ids:
            connection.execute("INSERT INTO external_event_ingredients(event_id,ingredient_id,relation_note) VALUES (?,?,?)", (event_id, ingredient_id, str((payload.get("ingredient_notes") or {}).get(ingredient_id, "Relación declarada por administración."))))
    return event_detail(connection, event_id)


def event_detail(connection, event_id: str) -> dict:
    row = connection.execute("SELECT * FROM external_events WHERE id=?", (event_id,)).fetchone()
    if row is None:
        raise ValueError("Acontecimiento inexistente.")
    event = dict(row)
    event["ingredients"] = [dict(item) for item in connection.execute("""SELECT i.id, i.name, i.unit, link.relation_note
        FROM external_event_ingredients link JOIN ingredients i ON i.id=link.ingredient_id WHERE link.event_id=? ORDER BY i.name""", (event_id,))]
    return event


def list_events(connection, start=None, end=None, risks_only: bool = False) -> list[dict]:
    start_date, end_date = _period(start, end)
    clauses, params = ["review_status != 'archivado'"], []
    if risks_only:
        clauses.append("event_type IN ('riesgo_abastecimiento','clima','extraordinario')")
    if start_date:
        clauses.append("ends_at >= ?"); params.append(start_date.isoformat())
    if end_date:
        clauses.append("starts_at <= ?"); params.append(end_date.isoformat())
    ids = connection.execute(f"SELECT id FROM external_events WHERE {' AND '.join(clauses)} ORDER BY starts_at, title", tuple(params)).fetchall()
    return [event_detail(connection, row["id"]) for row in ids]


def contextual_demand(connection, horizon_days: int = 7, as_of=None) -> dict:
    if horizon_days not in {1, 7, 30}:
        raise ValueError("El horizonte debe ser 1, 7 o 30 días.")
    current = _date(as_of, "La fecha de referencia") if as_of else datetime.now(LA_PAZ).date()
    events = list_events(connection, current, current + timedelta(days=horizon_days - 1))
    return {
        "as_of": current.isoformat(), "horizon_days": horizon_days,
        "forecasts": demand_baseline(connection, horizon_days),
        "context_events": events,
        "context_method": "calendario registrado; sin ajuste automático hasta contar con evidencia histórica suficiente",
        "limitation": "Los acontecimientos se muestran como contexto e hipótesis. No prueban causalidad ni cambian el pronóstico base automáticamente.",
        "writes_data": False,
    }


def contextual_purchase_recommendations(connection, horizon_days: int = 7, as_of=None) -> dict:
    current = _date(as_of, "La fecha de referencia") if as_of else datetime.now(LA_PAZ).date()
    recommendations = purchase_recommendations(connection, horizon_days)
    risks = list_events(connection, current, current + timedelta(days=horizon_days - 1), risks_only=True)
    affected = {item["id"] for risk in risks for item in risk["ingredients"]}
    for recommendation in recommendations:
        matches = [risk for risk in risks if any(item["id"] == recommendation["ingredient_id"] for item in risk["ingredients"])]
        recommendation["external_evidence"] = matches
        recommendation["external_risk_flag"] = recommendation["ingredient_id"] in affected
        recommendation["reason"] = "Demanda base, receta, stock mínimo y existencias actuales."
        if matches:
            recommendation["reason"] += " Existe evidencia externa relacionada que requiere revisión humana; la cantidad no fue aumentada automáticamente."
    return {"as_of": current.isoformat(), "horizon_days": horizon_days, "recommendations": recommendations, "risks": risks,
            "method": "regla determinista: receta × demanda base + stock mínimo; riesgos solo como evidencia contextual", "writes_data": False}


def synthetic_contextual_demo(days: int = 90, seed: int = 360) -> dict:
    """Return local synthetic context metadata; never persists it or impersonates news."""
    _ = seed
    today = datetime.now(LA_PAZ).date()
    return {"synthetic": True, "label": "DEMO — DATOS SINTÉTICOS: acontecimientos hipotéticos, no noticias reales.",
            "days": days, "events": [{"title": "Festival gastronómico hipotético", "event_type": "evento_local", "starts_at": (today + timedelta(days=3)).isoformat(), "ends_at": (today + timedelta(days=4)).isoformat(), "synthetic": True, "uncertainty": "alta"}, {"title": "Riesgo de transporte hipotético", "event_type": "riesgo_abastecimiento", "starts_at": (today + timedelta(days=5)).isoformat(), "ends_at": (today + timedelta(days=6)).isoformat(), "synthetic": True, "uncertainty": "alta"}], "writes_data": False}
