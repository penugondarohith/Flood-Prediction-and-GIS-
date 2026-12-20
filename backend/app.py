"""Modular Flask application entry point for Environmental Flood Detection & Geospatial Prediction."""

from __future__ import annotations

import logging
import os

from flask import Flask, jsonify, request
from flask_cors import CORS

from api.analytics_routes import bp as analytics_bp
from api.dataset_routes import bp as dataset_bp
from api.gis_routes import bp as gis_bp
from api.health_routes import bp as health_bp
from api.historical_flood_routes import bp as historical_bp
from api.prediction_routes import bp as prediction_bp
from api.response_routes import bp as response_bp
from api.satellite_routes import bp as satellite_bp
from api.training_routes import bp as training_bp
from api.weather_routes import bp as weather_bp
from config import (
    API_DEBUG,
    API_HOST,
    API_PORT,
    FRONTEND_ORIGIN,
    WEATHER_SCHEDULER_ENABLED,
    ensure_project_directories,
)
from database.db import init_db
from models.model_registry import initialize_registry
from services.geo_service import load_model_predictions, load_observed_locations  # re-exported for test patches
from services.weather_service import start_weather_scheduler

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB request limit

_extra_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
_allowed_origins = list(dict.fromkeys([
    FRONTEND_ORIGIN,
    "https://flood-prediction-and-gis.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    *_extra_origins,
]))
CORS(app, resources={r"/api/*": {"origins": _allowed_origins}}, supports_credentials=False)

ensure_project_directories()
init_db()
initialize_registry()
if WEATHER_SCHEDULER_ENABLED:
    start_weather_scheduler()

for blueprint in (
    health_bp,
    dataset_bp,
    training_bp,
    prediction_bp,
    analytics_bp,
    weather_bp,
    historical_bp,
    satellite_bp,
    gis_bp,
    response_bp,
):
    app.register_blueprint(blueprint)


@app.errorhandler(404)
def handle_not_found(_error):
    return jsonify({"error": "Endpoint not found."}), 404


@app.errorhandler(405)
def handle_method_not_allowed(_error):
    return jsonify({"error": "HTTP method not allowed for this endpoint."}), 405


@app.errorhandler(413)
def handle_payload_too_large(_error):
    return jsonify({"error": "Request payload exceeds the 2 MB limit."}), 413


@app.errorhandler(500)
def handle_internal_error(_error):
    return jsonify({"error": "An internal server error occurred."}), 500


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin and (origin in _allowed_origins or origin.endswith(".vercel.app")):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
    elif not origin:
        response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    return response


if __name__ == "__main__":
    app.run(host=API_HOST, port=API_PORT, debug=API_DEBUG)
