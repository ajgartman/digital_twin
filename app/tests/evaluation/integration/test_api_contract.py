from app.models.validation.exceptions import MeasurementNotFoundError


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_validation_endpoint_maps_missing_run(client, monkeypatch):
    def missing(run_id):
        raise MeasurementNotFoundError("missing")
    monkeypatch.setattr("app.api.routes.main_functions.validate_run_func", missing)
    response = client.get("/api/measurements/M2_50_absent_0/validation")
    assert response.status_code == 404


def test_validation_endpoint_rejects_malformed_run(client, monkeypatch):
    from app.models.validation.exceptions import InvalidRunIdError
    monkeypatch.setattr("app.api.routes.main_functions.validate_run_func",
                        lambda run_id: (_ for _ in ()).throw(InvalidRunIdError("invalid")))
    response = client.get("/api/measurements/M2_abc/validation")
    assert response.status_code == 422
