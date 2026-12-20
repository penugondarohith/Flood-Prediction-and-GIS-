"""Flask API for the Flood Prediction and GIS prototype."""

from pathlib import Path
from typing import Any
import json
import os

from flask import Flask, Response, jsonify, request
from flask_cors import CORS

from config import (
    API_DEBUG,
    API_HOST,
    API_PORT,
    FRONTEND_ORIGIN,
    RAW_DATA_DIR,
    ensure_project_directories,
    PROCESSED_DATA_DIR,
    MODELS_DIR,
)
from database.db import (
    acknowledge_alert,
    add_resource,
    add_shelter,
    create_alert_if_new,
    get_alert_preferences,
    get_alerts,
    get_notifications,
    get_prediction_history,
    init_db,
    list_resources,
    list_shelters,
    save_alert_preferences,
    save_prediction,
)
from services.geo_service import (
    generate_model_predictions,
    get_analytics_data,
    get_dashboard_stats,
    get_prediction_model_status,
    load_flood_locations,
    load_model_predictions,
    load_observed_locations,
)
from flood_prediction.service import get_prediction_status, validate_india_location
from services.model_service import (
    get_model_metadata,
    initialize_model_service,
    read_json_safe,
    run_prediction,
    validate_prediction_input,
)
from services.phase6_service import (
    explain_prediction,
    export_predictions_csv,
    fetch_weather,
    get_historical_floods,
    search_locations,
)
from services.phase7_service import (
    check_satellite_availability,
    generate_decision_support_report,
    get_advanced_analytics,
    get_environmental_fusion_status,
    get_flood_extent,
    get_impact_assessment,
    get_pipeline_status,
    run_manual_pipeline,
)
from services.phase8_service import (
    get_response_dashboard,
    get_situation_summary,
    plan_evacuation_route,
)
from services.weather_service import start_weather_scheduler

PROJECT_NAME = "Flood Prediction and GIS Using Machine Learning"
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1 MB request size limit

_extra_origins = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()
]
_allowed_origins = list(dict.fromkeys([
    FRONTEND_ORIGIN,
    "https://flood-prediction-and-1xp2xy3mx-penugondarohith2004-6464.vercel.app",
    "https://flood-prediction-and-gis.vercel.app",
    "http://localhost:5173",
    *_extra_origins,
]))
CORS(app, resources={r"/api/*": {"origins": "*"}}, supports_credentials=False)
ensure_project_directories()
init_db()
initialize_model_service()
start_weather_scheduler()


def dataset_info(file_path: Path) -> dict[str, Any]:
    return {
        "filename": file_path.name,
        "relative_path": str(file_path.relative_to(RAW_DATA_DIR.parent.parent)),
        "size_bytes": file_path.stat().st_size,
        "inspection_status": "not_inspected",
    }


@app.get("/")
def index():
    return jsonify({"project": PROJECT_NAME, "status": "API running", "phase": "Phase 3"})


@app.get("/api/health")
def health():
    return jsonify({"status": "healthy", "service": "flask-backend"})


@app.get("/api/datasets")
def datasets():
    files = sorted(
        path for path in RAW_DATA_DIR.rglob("*")
        if path.is_file()
        and path.name != ".gitkeep"
        and not any(part.startswith(".") for part in path.relative_to(RAW_DATA_DIR).parts)
    )
    return jsonify(
        {
            "raw_data_directory": str(RAW_DATA_DIR),
            "count": len(files),
            "datasets": [dataset_info(path) for path in files],
        }
    )


def _read_json(filename: str) -> dict[str, Any]:
    path = PROCESSED_DATA_DIR / filename
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


@app.get("/api/data/summary")
def data_summary():
    metadata = _read_json("dataset_metadata.json")
    return jsonify({
        "raw_record_count": metadata.get("raw_record_count", 0),
        "processed_record_count": metadata.get("number_of_records", 0),
        "available_features": metadata.get("feature_names", []),
        "missing_value_summary": metadata.get("missing_value_summary", {}),
        "target_available": bool(metadata.get("target_column")),
        "verified_binary_target": bool(metadata.get("verified_binary_target", False)),
        "preparation_status": metadata.get("data_preparation_status", "not_run"),
        "model_dataset_ready": (
            metadata.get("data_preparation_status") == "ready_for_modeling"
            and (PROCESSED_DATA_DIR / "flood_model_dataset.csv").is_file()
        ),
    })


@app.get("/api/data/eda")
def data_eda():
    return jsonify(_read_json("eda_summary.json") or {
        "status": "not_run",
        "flood_distribution": {},
        "feature_statistics": {},
        "correlation": {},
        "insights": ["Run python -m src.run_preprocessing first."],
        "charts": [],
    })


@app.get("/api/data/status")
def data_status():
    metadata = _read_json("dataset_metadata.json")
    existing_processed = [
        filename for filename in ("flood_cleaned.csv", "flood_features.csv", "flood_target.csv", "flood_model_dataset.csv", "processed_features.csv", "district_flood_area.geojson", "flood_locations.geojson")
        if (PROCESSED_DATA_DIR / filename).exists()
    ]
    model_ready = (
        metadata.get("data_preparation_status") == "ready_for_modeling"
        and (PROCESSED_DATA_DIR / "flood_model_dataset.csv").is_file()
    )
    stale_outputs = []
    if not metadata.get("target_column") and "flood_target.csv" in existing_processed:
        stale_outputs.append("flood_target.csv")
    if not model_ready and "flood_model_dataset.csv" in existing_processed:
        stale_outputs.append("flood_model_dataset.csv")
    processed = [filename for filename in existing_processed if filename not in stale_outputs]
    return jsonify({
        "preprocessing_complete": bool(metadata),
        "processed_dataset_availability": processed,
        "stale_outputs_not_used_for_training": stale_outputs,
        "model_dataset_ready": model_ready,
        "data_quality_warnings": metadata.get("warnings", []),
        "status": metadata.get("data_preparation_status", "not_run"),
    })


def _model_metadata() -> dict[str, Any]:
    return get_model_metadata()


@app.get("/api/models/status")
def models_status():
    metadata = _model_metadata()
    trained = metadata.get("training_status") == "trained"
    missing_requirements = metadata.get("missing_requirements", [])
    if not isinstance(missing_requirements, list):
        missing_requirements = []
    return jsonify({
        "models_trained": trained,
        "available_models": metadata.get("available_models", []) if trained else [],
        "best_model": metadata.get("selected_model"),
        "training_status": metadata.get("training_status", "not_run"),
        "reason": metadata.get("reason"),
        "missing_requirements": missing_requirements,
        "metrics_available": bool(metadata.get("metrics")) if trained else False,
    })


@app.get("/api/models/metrics")
def model_metrics():
    metadata = _model_metadata()
    return jsonify({
        "training_status": metadata.get("training_status", "not_run"),
        "logistic_regression": metadata.get("metrics", {}).get("Logistic Regression"),
        "decision_tree": metadata.get("metrics", {}).get("Decision Tree"),
        "random_forest": metadata.get("metrics", {}).get("Random Forest"),
        "gradient_boosting": metadata.get("metrics", {}).get("Gradient Boosting"),
        "xgboost": metadata.get("metrics", {}).get("XGBoost"),
        "best_model": metadata.get("selected_model"),
    })


@app.get("/api/models/feature-importance")
def model_feature_importance():
    metadata = _model_metadata()
    return jsonify({
        "training_status": metadata.get("training_status", "not_run"),
        "features": list(metadata.get("feature_importance", {}).keys()),
        "importance": metadata.get("feature_importance", {}),
    })


@app.get("/api/dashboard")
def dashboard():
    return jsonify(get_dashboard_stats())


@app.get("/api/dashboard/overview")
def dashboard_overview():
    return jsonify(get_dashboard_stats())


@app.get("/api/flood-locations")
def flood_locations():
    return jsonify(load_flood_locations())


@app.get("/api/flood/model-status")
def flood_model_status():
    return jsonify(get_prediction_model_status())


@app.get("/api/flood/observations")
def flood_observations():
    return jsonify(load_observed_locations())


@app.get("/api/flood/predictions")
def flood_predictions():
    return jsonify(load_model_predictions())


@app.post("/api/flood/predictions/generate")
def generate_flood_predictions():
    result, status_code = generate_model_predictions()
    return jsonify(result), status_code


@app.post("/api/predict")
def predict():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    cleaned, validation_error = validate_prediction_input(payload)
    if validation_error or cleaned is None:
        return jsonify({"error": validation_error}), 400

    result, err, status_code = run_prediction(cleaned)
    if err or result is None:
        return jsonify({"error": err, "training_status": get_model_metadata().get("training_status", "blocked")}), status_code

    record_id = save_prediction({
        "latitude": cleaned.get("latitude"),
        "longitude": cleaned.get("longitude"),
        "rainfall": cleaned["rainfall"],
        "elevation": cleaned["elevation"],
        "slope": cleaned["slope"],
        "river_distance": cleaned["river_distance"],
        "land_cover": cleaned.get("land_cover"),
        "predicted_class": result["predicted_class"],
        "predicted_label": result["predicted_label"],
        "flood_probability": result["flood_probability"],
        "risk_category": result["risk_category"],
    })
    result["prediction_id"] = record_id
    return jsonify(result), 200


@app.get("/api/prediction-history")
def prediction_history():
    history = get_prediction_history(limit=100)
    return jsonify({"count": len(history), "history": history})


@app.get("/api/model-info")
def model_info():
    model_meta = get_model_metadata()
    dataset_meta = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
    dataset_source = dataset_meta.get("dataset_source")
    available_features = dataset_meta.get("feature_names", [])
    datasets = []
    if dataset_source:
        datasets.append(str(dataset_source))
    if available_features:
        datasets.append("Available environmental features: " + ", ".join(available_features))
    return jsonify({
        "model_name": model_meta.get("selected_model"),
        "training_status": model_meta.get("training_status", "not_run"),
        "reason": model_meta.get("reason"),
        "metrics": model_meta.get("metrics", {}),
        "feature_columns": model_meta.get("input_features") or model_meta.get("feature_columns", []),
        "last_updated": model_meta.get("training_date_utc") or model_meta.get("last_updated"),
        "limitations": model_meta.get("limitations", [
            "Model predictions depend on the availability and quality of Phase 2/3 environmental datasets.",
            "Predicted probability is not a calibrated risk score unless explicitly validated.",
        ]),
        "datasets": datasets,
        "training_records": model_meta.get("training_record_count", 0),
        "missing_requirements": model_meta.get("missing_requirements", []),
    })


@app.get("/api/analytics")
def analytics():
    return jsonify(get_analytics_data())


# --- India-only Flood Prediction ---

@app.get("/api/india-prediction/status")
def india_prediction_status():
    return jsonify(get_prediction_status())


@app.post("/api/india-prediction/validate-location")
def india_prediction_validate_location():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"valid": False, "error": "Request body must be valid JSON."}), 400
    data, status = validate_india_location(payload)
    return jsonify(data), status


# --- Phase 6 Endpoints ---

@app.get("/api/weather")
def weather():
    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    if lat is None or lon is None:
        return jsonify({"error": "Query parameters 'lat' and 'lon' are required."}), 400
    force_refresh = request.args.get("refresh", default="false").lower() in ("1", "true", "yes")
    data, status = fetch_weather(lat, lon, force_refresh=force_refresh)
    return jsonify(data), status


@app.get("/api/location-search")
def location_search():
    q = request.args.get("q", "")
    data, status = search_locations(q)
    return jsonify(data), status


@app.post("/api/location-predict")
def location_predict():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    cleaned, validation_error = validate_prediction_input(payload)
    if validation_error or cleaned is None:
        return jsonify({"error": validation_error}), 400

    result, err, status_code = run_prediction(cleaned)
    if err or result is None:
        return jsonify({"error": err, "training_status": get_model_metadata().get("training_status", "blocked")}), status_code

    record_id = save_prediction({
        "latitude": cleaned.get("latitude"),
        "longitude": cleaned.get("longitude"),
        "rainfall": cleaned["rainfall"],
        "elevation": cleaned["elevation"],
        "slope": cleaned["slope"],
        "river_distance": cleaned["river_distance"],
        "land_cover": cleaned.get("land_cover"),
        "predicted_class": result["predicted_class"],
        "predicted_label": result["predicted_label"],
        "flood_probability": result["flood_probability"],
        "risk_category": result["risk_category"],
    })
    result["prediction_id"] = record_id
    result["location_name"] = payload.get("location_name")

    model_metadata = get_model_metadata()
    actual_model_available = model_metadata.get("training_status") == "trained" and "Fallback" not in str(result.get("model_used", ""))

    if actual_model_available and (result.get("risk_category") in ("Moderate", "High", "Very High", "Critical") or result.get("predicted_class") == 1):
        create_alert_if_new({
            "location_name": payload.get("location_name") or "Custom Coordinates",
            "latitude": cleaned.get("latitude"),
            "longitude": cleaned.get("longitude"),
            "risk_level": result.get("risk_category") or "High",
            "flood_probability": result.get("flood_probability"),
            "explanation": f"Model-generated assessment: {result['predicted_label']} (not an official government warning).",
        })

    return jsonify(result), 200


@app.get("/api/alerts")
def alerts():
    return jsonify({"alerts": get_alerts(limit=50)})


@app.post("/api/alerts/acknowledge")
def alerts_acknowledge():
    payload = request.get_json(silent=True) or {}
    alert_id = payload.get("alert_id")
    if not isinstance(alert_id, int):
        return jsonify({"error": "Integer 'alert_id' is required."}), 400
    updated = acknowledge_alert(alert_id)
    if not updated:
        return jsonify({"error": "Alert not found."}), 404
    return jsonify({"acknowledged": True, "alert_id": alert_id})


@app.get("/api/notifications")
def notifications():
    return jsonify({"notifications": get_notifications(limit=50)})


@app.route("/api/alert-preferences", methods=["GET", "POST"])
def alert_preferences():
    if request.method == "GET":
        return jsonify(get_alert_preferences())
    payload = request.get_json(silent=True) or {}
    return jsonify(save_alert_preferences(payload))


@app.post("/api/explain-prediction")
def explain_prediction_endpoint():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    cleaned, validation_error = validate_prediction_input(payload)
    if validation_error or cleaned is None:
        return jsonify({"error": validation_error}), 400
    data, status = explain_prediction(cleaned)
    return jsonify(data), status


@app.get("/api/historical-floods")
def historical_floods():
    return jsonify(get_historical_floods(limit=200))


@app.get("/api/reports/csv")
def reports_csv():
    csv_text = export_predictions_csv()
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=flood_predictions_report.csv"},
    )


# --- Phase 7 Endpoints ---

@app.get("/api/satellite/availability")
def satellite_availability():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    data, status = check_satellite_availability(lat, lon)
    return jsonify(data), status


@app.get("/api/flood-extent")
def flood_extent():
    return jsonify(get_flood_extent())


@app.get("/api/environmental-data")
def environmental_data():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    return jsonify(get_environmental_fusion_status(lat, lon))


@app.get("/api/impact-assessment")
def impact_assessment():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    data, status = get_impact_assessment(lat, lon)
    return jsonify(data), status


@app.post("/api/decision-support")
def decision_support():
    payload = request.get_json(silent=True) or {}
    lat = float(payload.get("latitude", 26.1445))
    lon = float(payload.get("longitude", 91.7362))
    return jsonify(generate_decision_support_report(lat, lon))


@app.get("/api/advanced-analytics")
def advanced_analytics():
    return jsonify(get_advanced_analytics())


@app.get("/api/pipeline/status")
def pipeline_status():
    return jsonify(get_pipeline_status())


@app.post("/api/pipeline/run")
def pipeline_run():
    return jsonify(run_manual_pipeline())


# --- Phase 8 Endpoints ---

@app.get("/api/response/dashboard")
def response_dashboard():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    return jsonify(get_response_dashboard(lat, lon))


@app.get("/api/response/situation-summary")
def response_situation_summary():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    return jsonify(get_situation_summary(lat, lon))


@app.route("/api/emergency/shelters", methods=["GET", "POST"])
def emergency_shelters():
    if request.method == "GET":
        return jsonify({"shelters": list_shelters()})
    payload = request.get_json(silent=True) or {}
    if not payload.get("name") or payload.get("latitude") is None or payload.get("longitude") is None:
        return jsonify({"error": "Fields 'name', 'latitude', and 'longitude' are required."}), 400
    shelter_id = add_shelter(payload)
    return jsonify({"id": shelter_id, "created": True}), 201


@app.route("/api/emergency/resources", methods=["GET", "POST"])
def emergency_resources():
    if request.method == "GET":
        return jsonify({"resources": list_resources()})
    payload = request.get_json(silent=True) or {}
    if not payload.get("resource_name"):
        return jsonify({"error": "Field 'resource_name' is required."}), 400
    res_id = add_resource(payload)
    return jsonify({"id": res_id, "created": True}), 201


@app.post("/api/routes/plan")
def routes_plan():
    payload = request.get_json(silent=True) or {}
    try:
        slat = float(payload["start_lat"])
        slon = float(payload["start_lon"])
        elat = float(payload["end_lat"])
        elon = float(payload["end_lon"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Valid 'start_lat', 'start_lon', 'end_lat', 'end_lon' are required."}), 400
    data, status = plan_evacuation_route(slat, slon, elat, elon)
    return jsonify(data), status


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
    else:
        response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Vary"] = "Origin"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    return response


if __name__ == "__main__":
    app.run(host=API_HOST, port=API_PORT, debug=API_DEBUG)
