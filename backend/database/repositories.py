"""Repository wrappers decoupling route/service logic from low-level DB calls."""

from __future__ import annotations

from typing import Any

from database import db


class PredictionRepository:
    @staticmethod
    def save(record: dict[str, Any]) -> int:
        return db.save_prediction(record)

    @staticmethod
    def list_recent(limit: int = 100) -> list[dict[str, Any]]:
        return db.get_prediction_history(limit=limit)


class TrainingRunRepository:
    @staticmethod
    def record(
        status: str,
        selected_model: str | None = None,
        model_version: str | None = None,
        dataset_version: str | None = None,
        sample_count: int | None = None,
        metrics: dict[str, Any] | None = None,
        notes: str | None = None,
    ) -> int:
        return db.record_training_run(
            status=status,
            selected_model=selected_model,
            model_version=model_version,
            dataset_version=dataset_version,
            sample_count=sample_count,
            metrics=metrics,
            notes=notes,
        )

    @staticmethod
    def list_recent(limit: int = 50) -> list[dict[str, Any]]:
        return db.get_training_history(limit=limit)


class DatasetAcquisitionRepository:
    @staticmethod
    def record(
        source_name: str,
        status: str,
        records_fetched: int = 0,
        coverage: dict[str, Any] | None = None,
        message: str | None = None,
    ) -> int:
        return db.record_dataset_acquisition(
            source_name=source_name,
            status=status,
            records_fetched=records_fetched,
            coverage=coverage,
            message=message,
        )

    @staticmethod
    def list_recent(limit: int = 50) -> list[dict[str, Any]]:
        return db.get_dataset_acquisitions(limit=limit)


class AlertRepository:
    @staticmethod
    def create_if_new(alert: dict[str, Any]) -> int | None:
        return db.create_alert_if_new(alert)

    @staticmethod
    def list_recent(limit: int = 50) -> list[dict[str, Any]]:
        return db.get_alerts(limit=limit)

    @staticmethod
    def acknowledge(alert_id: int) -> bool:
        return db.acknowledge_alert(alert_id)

    @staticmethod
    def notifications(limit: int = 50) -> list[dict[str, Any]]:
        return db.get_notifications(limit=limit)

    @staticmethod
    def preferences() -> dict[str, Any]:
        return db.get_alert_preferences()

    @staticmethod
    def save_preferences(prefs: dict[str, Any]) -> dict[str, Any]:
        return db.save_alert_preferences(prefs)


class EmergencyRepository:
    @staticmethod
    def shelters() -> list[dict[str, Any]]:
        return db.list_shelters()

    @staticmethod
    def add_shelter(data: dict[str, Any]) -> int:
        return db.add_shelter(data)

    @staticmethod
    def resources() -> list[dict[str, Any]]:
        return db.list_resources()

    @staticmethod
    def add_resource(data: dict[str, Any]) -> int:
        return db.add_resource(data)
