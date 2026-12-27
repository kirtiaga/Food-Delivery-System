import base64

import pytest
from werkzeug.security import generate_password_hash

from backend.app.extensions import db
from backend.app.models import ApplicationReview, RiderProfile, RiderVerification, User

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"
PASSWORD = "verification-test-password"


def csrf(client, cookie="csrf_access_token"):
    return {"X-CSRF-TOKEN": client.get_cookie(cookie).value}


def login(app, email):
    client = app.test_client()
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.json
    return client


def create_user(app, email, role="RIDER", status="PENDING", vehicle="MOTORCYCLE"):
    with app.app_context():
        user = User(
            full_name="Asha Rider",
            email=email,
            password_hash=generate_password_hash(PASSWORD),
            role=role,
            is_active=status == "APPROVED",
            approval_status=status,
        )
        db.session.add(user)
        db.session.flush()
        if role == "RIDER":
            db.session.add(RiderProfile(user_id=user.id, vehicle_type=vehicle, is_available=False))
        db.session.commit()
        return user.id


def upload(client, kind, content=PNG, content_type="image/png"):
    return client.put(
        f"/api/verification/documents/{kind}",
        data=content,
        content_type=content_type,
        headers=csrf(client),
    )


def submit_all(client, name="Asha Rider"):
    details = client.get("/api/verification").json
    for kind in details["requiredDocuments"]:
        response = upload(client, kind)
        assert response.status_code == 200, response.json
    response = client.post(
        "/api/verification/submit",
        json={"aadhaarName": name, "consent": True},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.json
    return response.json


def decide(admin, user_id, decision="APPROVE", **details):
    return admin.post(
        f"/api/auth/applications/{user_id}/decision",
        json={"decision": decision, **details},
        headers=csrf(admin),
    )


@pytest.fixture
def setup(app):
    app.config["AUTH_RATE_LIMITS"] = {"login": (100, 900), "register": (100, 900)}
    rider_id = create_user(app, "rider@example.com")
    create_user(app, "admin@example.com", role="ADMIN", status="APPROVED")
    return rider_id, login(app, "rider@example.com"), login(app, "admin@example.com")


def test_pending_rider_is_restricted_until_documents_are_verified(app, setup):
    rider_id, rider, admin = setup
    me = rider.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json["user"]["approvalStatus"] == "PENDING"
    assert rider.get("/api/rider/availability").status_code == 403
    assert rider.get("/api/trips/available").status_code == 403
    assert rider.get("/api/notifications").status_code in (401, 403)
    assert rider.get("/api/auth/applications?status=APPROVED").status_code == 403
    assert rider.get(f"/api/auth/applications/{rider_id}").status_code == 403
    assert admin.get(f"/api/auth/applications/{rider_id}").status_code == 200
    assert admin.get("/api/auth/applications/99999").status_code == 404

    refreshed = rider.post("/api/auth/refresh", headers=csrf(rider, "csrf_refresh_token"))
    assert refreshed.status_code == 200
    assert refreshed.json["user"]["approvalStatus"] == "PENDING"

    assert decide(admin, rider_id, identityVerified=True, revision=0).status_code == 409
    incomplete = rider.post(
        "/api/verification/submit",
        json={"aadhaarName": "Asha Rider", "consent": True},
        headers=csrf(rider),
    )
    assert incomplete.status_code == 400

    assert upload(rider, "AADHAAR", PDF, "application/pdf").status_code == 200
    for kind in ("BIKE_REGISTRATION", "DRIVING_LICENSE", "PHOTO"):
        assert upload(rider, kind).status_code == 200
    no_consent = rider.post(
        "/api/verification/submit",
        json={"aadhaarName": "Asha Rider", "consent": False},
        headers=csrf(rider),
    )
    assert no_consent.status_code == 400
    submitted = rider.post(
        "/api/verification/submit",
        json={"aadhaarName": "  Asha   Rider ", "consent": True},
        headers=csrf(rider),
    )
    assert submitted.status_code == 200
    assert submitted.json["complete"] is True
    assert submitted.json["nameMatches"] is True
    assert upload(rider, "PHOTO").status_code == 409

    revision = submitted.json["revision"]
    assert decide(admin, rider_id, revision=revision).status_code == 400
    assert decide(admin, rider_id, identityVerified=True, revision=revision - 1).status_code == 409
    approved = decide(admin, rider_id, identityVerified=True, revision=revision)
    assert approved.status_code == 200
    assert rider.get("/api/rider/availability").status_code == 200
    assert "approvalStatus" not in rider.get("/api/auth/me").json["user"]

    history = admin.get("/api/auth/applications?role=RIDER&status=APPROVED").json["applications"]
    assert [item["user"]["id"] for item in history] == [rider_id]
    assert history[0]["review"]["reviewedBy"] == "Asha Rider"
    assert history[0]["review"]["aadhaarName"] == "Asha Rider"
    assert (
        admin.get("/api/auth/applications?role=RESTAURANT&status=APPROVED").json["applications"]
        == []
    )
    assert admin.get("/api/auth/applications").json["applications"] == []
    assert decide(admin, rider_id, "REJECT").status_code == 409
    with app.app_context():
        assert db.session.get(RiderVerification, rider_id).consent_at is not None
        assert db.session.query(ApplicationReview).count() == 1


def test_documents_are_private_and_uploads_are_validated(app, setup):
    rider_id, rider, admin = setup
    create_user(app, "other@example.com")
    create_user(app, "customer@example.com", role="CUSTOMER", status="APPROVED")
    other = login(app, "other@example.com")
    customer = login(app, "customer@example.com")

    assert rider.put(
        "/api/verification/documents/AADHAAR", data=PNG, content_type="image/png"
    ).status_code in (401, 403)
    assert upload(rider, "UNKNOWN").status_code == 400
    assert upload(rider, "AADHAAR", b"<script>alert(1)</script>", "image/png").status_code == 400
    assert upload(rider, "PHOTO", PDF, "application/pdf").status_code == 400
    assert upload(rider, "AADHAAR", b"", "image/png").status_code == 400
    assert upload(rider, "AADHAAR", PNG + b"0" * (5 * 1024 * 1024)).status_code == 413

    large_document = PNG + b"0" * 20000
    assert upload(rider, "AADHAAR", large_document).status_code == 200
    path = f"/api/verification/{rider_id}/documents/AADHAAR"
    for allowed in (rider, admin):
        response = allowed.get(path)
        assert response.status_code == 200
        assert response.data == large_document
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
    for denied in (other, customer):
        assert denied.get(path).status_code == 403
    assert app.test_client().get(path).status_code == 401
    assert customer.get("/api/verification").status_code == 403


@pytest.mark.parametrize("reapply", [False, True])
def test_rejected_bicycle_rider_can_resubmit_and_history_is_retained(app, setup, reapply):
    _, _, admin = setup
    rider_id = create_user(app, "cycle@example.com", vehicle="BICYCLE")
    rider = login(app, "cycle@example.com")
    details = rider.get("/api/verification").json
    assert details["requiredDocuments"] == ["AADHAAR", "PHOTO"]
    first = submit_all(rider, "Different Name")
    assert first["nameMatches"] is False

    rejected = decide(
        admin,
        rider_id,
        "REJECT",
        reason="Please upload a clearer photo.",
        revision=first["revision"],
    )
    assert rejected.status_code == 200
    current = rider.get("/api/verification").json
    assert current["status"] == "REJECTED"
    assert current["rejectionReason"] == "Please upload a clearer photo."
    assert upload(rider, "PHOTO").status_code == 409

    if reapply:
        response = app.test_client().post(
            "/api/auth/register",
            json={
                "fullName": "Asha Rider",
                "email": "cycle@example.com",
                "password": PASSWORD,
                "phone": "+919876543210",
                "role": "RIDER",
                "vehicleType": "BICYCLE",
            },
        )
        assert response.status_code == 202
    else:
        assert rider.post("/api/verification/reopen", headers=csrf(rider)).status_code == 200

    assert (
        decide(admin, rider_id, identityVerified=True, revision=first["revision"]).status_code
        == 409
    )
    second = submit_all(rider)
    assert second["revision"] > first["revision"]
    assert (
        decide(admin, rider_id, identityVerified=True, revision=first["revision"]).status_code
        == 409
    )
    assert (
        decide(admin, rider_id, identityVerified=True, revision=second["revision"]).status_code
        == 200
    )
    history = admin.get("/api/auth/applications?role=RIDER&status=APPROVED").json["applications"]
    assert [review["decision"] for review in history[0]["reviews"]] == ["APPROVED", "REJECTED"]


def test_admin_history_includes_legacy_accounts_and_filters_roles(app, setup):
    rider_id, _, admin = setup
    legacy_rider = create_user(app, "legacy@example.com", status="APPROVED")
    legacy_restaurant = create_user(
        app, "restaurant@example.com", role="RESTAURANT", status="APPROVED"
    )
    rejected = create_user(app, "rejected@example.com", status="REJECTED")

    def ids(role, status):
        response = admin.get(f"/api/auth/applications?role={role}&status={status}")
        assert response.status_code == 200
        return [item["user"]["id"] for item in response.json["applications"]]

    assert ids("RIDER", "PENDING") == [rider_id]
    assert ids("RIDER", "APPROVED") == [legacy_rider]
    assert ids("RESTAURANT", "APPROVED") == [legacy_restaurant]
    assert ids("RIDER", "REJECTED") == [rejected]
    legacy = admin.get("/api/auth/applications?role=RIDER&status=APPROVED").json["applications"][0]
    assert legacy["review"] is None
    assert admin.get("/api/auth/applications?status=UNKNOWN").status_code == 400
    assert admin.get("/api/auth/applications?role=ADMIN").status_code == 400


def test_disabled_approved_rider_cannot_sign_in(app):
    rider_id = create_user(app, "disabled@example.com", status="APPROVED")
    with app.app_context():
        db.session.get(User, rider_id).is_active = False
        db.session.commit()
    response = app.test_client().post(
        "/api/auth/login", json={"email": "disabled@example.com", "password": PASSWORD}
    )
    assert response.status_code == 401
