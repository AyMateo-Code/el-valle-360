"""Synthetic, local-only Intelligence 360 utilities.

These helpers deliberately have no database writes.  The synthetic scenario is
for demonstrations only and its records are never mixed with operational data.
Forecasts and anomaly detections are advisory: they explain their evidence and
never adjust stock, prices, or employee records.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
import random
from statistics import mean, median
from typing import Any, Iterable


_DEFAULT_PRODUCTS = (
    ("Silpancho", "cocina", 38.0),
    ("Pique macho", "cocina", 45.0),
    ("Hamburguesa", "cocina", 30.0),
    ("Coca-Cola", "barra", 12.0),
    ("Fanta", "barra", 12.0),
)


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _daily_series(history: Iterable[dict[str, Any]]) -> list[tuple[date, float]]:
    """Aggregate dated observations and include zero-sales days between them."""
    totals: dict[date, float] = defaultdict(float)
    for row in history:
        if row.get("date") is None:
            continue
        try:
            totals[_as_date(row["date"])] += float(row.get("quantity", 0))
        except (TypeError, ValueError):
            continue
    if not totals:
        return []
    first, last = min(totals), max(totals)
    cursor = first
    series = []
    while cursor <= last:
        series.append((cursor, totals[cursor]))
        cursor += timedelta(days=1)
    return series


def synthetic_scenario(days: int = 90, seed: int = 360, end_date: date | None = None) -> dict[str, Any]:
    """Return reproducible, clearly labelled demo data without persisting it.

    It includes seasonal sales, a cost rise, two inventory variances and a waste
    event so that the analytical views can demonstrate evidence-based alerts.
    """
    if days < 30:
        raise ValueError("El escenario sintético requiere al menos 30 días.")
    rng = random.Random(seed)
    end = end_date or date.today()
    start = end - timedelta(days=days - 1)
    sales: list[dict[str, Any]] = []
    inventory_events: list[dict[str, Any]] = []
    cost_changes: list[dict[str, Any]] = []
    waste: list[dict[str, Any]] = []
    for offset in range(days):
        current = start + timedelta(days=offset)
        weekend = 1.34 if current.weekday() in (4, 5, 6) else 1.0
        trend = 1 + (offset / max(days, 1)) * 0.18
        for product_id, (name, station, price) in enumerate(_DEFAULT_PRODUCTS, start=1):
            base = 13 if station == "cocina" else 21
            product_factor = (1.15 if name == "Silpancho" else 0.82 if name == "Pique macho" else 1.0)
            quantity = max(0, round(base * product_factor * weekend * trend + rng.gauss(0, 2.0)))
            sales.append({
                "date": current.isoformat(), "product_id": product_id, "product": name,
                "station": station, "quantity": quantity, "unit_price": price,
                "synthetic": True,
            })
        # A normal small count variation gives the detector a realistic baseline.
        inventory_events.append({
            "date": current.isoformat(), "ingredient": "Carne", "expected_quantity": 26.0,
            "physical_quantity": round(26.0 + rng.gauss(0, 0.28), 2), "unit_cost": 46.0,
            "synthetic": True,
        })
    for offset, difference, reason in ((days // 2, -3.2, "diferencia de conteo"), (days - 9, -4.7, "consumo no explicado")):
        row = inventory_events[offset]
        row["physical_quantity"] = round(row["expected_quantity"] + difference, 2)
        row["note"] = reason
    cost_day = start + timedelta(days=max(7, days - 22))
    cost_changes.append({"date": cost_day.isoformat(), "ingredient": "Carne", "old_unit_cost": 46.0, "new_unit_cost": 55.0, "synthetic": True})
    waste_day = start + timedelta(days=max(5, days - 14))
    waste.append({"date": waste_day.isoformat(), "ingredient": "Papa", "quantity": 8.0, "unit_cost": 5.5, "reason": "daño de almacenamiento", "synthetic": True})
    return {
        "synthetic": True,
        "label": "Escenario sintético reproducible; nunca se mezcla con datos operativos.",
        "seed": seed, "start_date": start.isoformat(), "end_date": end.isoformat(), "days": days,
        "sales": sales, "inventory_events": inventory_events,
        "cost_changes": cost_changes, "waste": waste,
    }


def isolation_forest_anomalies(observations: Iterable[dict[str, Any]], min_samples: int = 24) -> dict[str, Any]:
    """Flag unusual numeric observations with Isolation Forest when justified.

    The source rows are retained as evidence.  A detection is an invitation to
    review counts/movements, never a conclusion about a person or a theft.
    """
    rows = list(observations)
    preferred = ("expected_quantity", "physical_quantity", "quantity", "unit_cost", "old_unit_cost", "new_unit_cost")
    keys = [key for key in preferred if any(isinstance(row.get(key), (int, float)) for row in rows)]
    vectors, original = [], []
    for index, row in enumerate(rows):
        try:
            vector = [float(row[key]) for key in keys]
        except (KeyError, TypeError, ValueError):
            continue
        vectors.append(vector)
        original.append((index, row))
    if len(vectors) < min_samples or not keys:
        return {
            "method": "reglas explicables", "sufficient_history": False, "anomalies": [],
            "reason": f"Se requieren al menos {min_samples} observaciones numéricas completas; hay {len(vectors)}.",
            "limitation": "No se ejecutó machine learning por historial insuficiente.",
        }
    try:
        from sklearn.ensemble import IsolationForest
        from sklearn.preprocessing import StandardScaler
        matrix = StandardScaler().fit_transform(vectors)
        model = IsolationForest(contamination="auto", random_state=360, n_estimators=150)
        labels = model.fit_predict(matrix)
        scores = model.decision_function(matrix)
    except ImportError:
        return {"method": "reglas explicables", "sufficient_history": False, "anomalies": [], "reason": "scikit-learn no está disponible.", "limitation": "Instalar la dependencia declarada para habilitar Isolation Forest."}
    anomalies = []
    for (index, row), label, score in zip(original, labels, scores):
        if label == -1:
            difference = None
            if "expected_quantity" in row and "physical_quantity" in row:
                difference = round(float(row["physical_quantity"]) - float(row["expected_quantity"]), 2)
            anomalies.append({"index": index, "evidence": row, "difference": difference, "anomaly_score": round(float(score), 4), "recommendation": "Revisar conteo físico, receta, merma y movimientos antes de conciliar."})
    return {"method": "Isolation Forest local", "sufficient_history": True, "features": keys, "observations": len(vectors), "anomalies": anomalies, "limitation": "Detecta valores inusuales; no determina causa ni responsabilidad."}


def temporal_demand_forecast(history: Iterable[dict[str, Any]], horizon_days: int = 7, min_samples: int = 28) -> dict[str, Any]:
    """Forecast daily demand with a leakage-safe baseline/model comparison."""
    if horizon_days < 1:
        raise ValueError("El horizonte debe ser al menos un día.")
    series = _daily_series(history)
    if not series:
        return {"method": "sin pronóstico", "sufficient_history": False, "predictions": [], "reason": "No hay ventas fechadas."}
    values = [quantity for _, quantity in series]
    last_day = series[-1][0]
    baseline = max(0.0, mean(values[-min(7, len(values)):]))
    method = "promedio móvil de 7 días"
    mae = baseline_mae = None
    model = None
    if len(series) >= min_samples:
        try:
            from sklearn.linear_model import LinearRegression
            validation_size = min(7, max(1, len(series) // 4))
            train_size = len(series) - validation_size
            def features(rows: list[tuple[date, float]]) -> list[list[float]]:
                return [[float(index), float(day.weekday())] for index, (day, _) in enumerate(rows)]
            training, validation = series[:train_size], series[train_size:]
            model = LinearRegression().fit(features(training), [quantity for _, quantity in training])
            predicted = model.predict([[float(index), float(day.weekday())] for index, (day, _) in enumerate(series[train_size:], start=train_size)])
            mae = mean(abs(actual - max(0.0, estimate)) for (_, actual), estimate in zip(validation, predicted))
            baseline_value = mean([value for _, value in training[-min(7, len(training)):]])
            baseline_mae = mean(abs(actual - baseline_value) for _, actual in validation)
            if mae <= baseline_mae:
                method = "regresión lineal local (tendencia + día de semana)"
            else:
                model = None
        except ImportError:
            pass
    predictions = []
    for step in range(1, horizon_days + 1):
        future = last_day + timedelta(days=step)
        if model is not None:
            estimate = float(model.predict([[float(len(series) + step - 1), float(future.weekday())]])[0])
        else:
            estimate = baseline
        predictions.append({"date": future.isoformat(), "quantity": max(0, int(round(estimate)))})
    response = {"method": method, "sufficient_history": len(series) >= min_samples, "history_days": len(series), "horizon_days": horizon_days, "predictions": predictions, "limitation": "Pronóstico local orientativo; no incorpora feriados, clima ni reservas si no están registrados."}
    if mae is not None:
        response.update({"validation_mae": round(float(mae), 3), "baseline_mae": round(float(baseline_mae), 3), "validation": "separación temporal sin usar días futuros para entrenar"})
    elif len(series) < min_samples:
        response["reason"] = f"Se requieren {min_samples} días para comparar regresión contra baseline; se usa promedio móvil."
    return response


def synthetic_intelligence_demo(days: int = 90, seed: int = 360) -> dict[str, Any]:
    """Build a self-contained, reproducible demo payload for the AI interface."""
    scenario = synthetic_scenario(days=days, seed=seed)
    silpancho = [row for row in scenario["sales"] if row["product"] == "Silpancho"]
    return {
        "scenario": scenario,
        "demand_forecast": temporal_demand_forecast(silpancho, horizon_days=7),
        "inventory_anomalies": isolation_forest_anomalies(scenario["inventory_events"]),
        "label": "Resultados generados exclusivamente sobre datos sintéticos reproducibles.",
    }
