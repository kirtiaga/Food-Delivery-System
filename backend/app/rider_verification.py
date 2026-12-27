from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required

from .auth import _admin_user, _json_object, session_user_from_token
from .extensions import db
from .models import ApplicationReview, RiderDocument, RiderProfile, RiderVerification, User
from .time_utils import iso_utc, utc_now
from .validation import utf16_length

verification_blueprint = Blueprint("verification", __name__)
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
DOCUMENT_TYPES = ("AADHAAR", "BIKE_REGISTRATION", "DRIVING_LICENSE", "PHOTO")


def required_documents(vehicle_type: str | None) -> list[str]:
    if vehicle_type == "BICYCLE":
        return ["AADHAAR", "PHOTO"]
    return list(DOCUMENT_TYPES)


def normalize_name(value: str) -> str:
    return " ".join(value.split()).casefold()


def lock_user(user_id: int) -> User | None:
    return db.session.execute(
        db.select(User)
        .where(User.id == user_id)
        .with_for_update()
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def document_metadata(user_id: int) -> list[dict]:
    rows = db.session.execute(
        db.select(
            RiderDocument.document_type, RiderDocument.content_type, RiderDocument.uploaded_at
        )
        .where(RiderDocument.user_id == user_id)
        .order_by(RiderDocument.document_type)
    ).all()
    return [
        {
            "type": row.document_type,
            "contentType": row.content_type,
            "uploadedAt": iso_utc(row.uploaded_at),
        }
        for row in rows
    ]


def latest_review(user_id: int) -> dict | None:
    review = db.session.execute(
        db.select(ApplicationReview)
        .where(ApplicationReview.user_id == user_id)
        .order_by(ApplicationReview.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if review is None:
        return None
    admin = db.session.get(User, review.admin_user_id)
    return {
        "decision": review.decision,
        "reason": review.reason,
        "reviewedAt": iso_utc(review.reviewed_at),
        "reviewedBy": admin.full_name if admin else None,
        "aadhaarName": review.aadhaar_name,
    }


def verification_details(user: User) -> dict:
    rider = db.session.get(RiderProfile, user.id)
    verification = db.session.get(RiderVerification, user.id)
    documents = document_metadata(user.id)
    required = required_documents(rider.vehicle_type if rider else None)
    uploaded = {document["type"] for document in documents}
    aadhaar_name = verification.aadhaar_name if verification else None
    return {
        "status": user.approval_status,
        "vehicleType": rider.vehicle_type if rider else None,
        "aadhaarName": aadhaar_name,
        "nameMatches": (
            normalize_name(aadhaar_name) == normalize_name(user.full_name) if aadhaar_name else None
        ),
        "submittedAt": iso_utc(verification.submitted_at) if verification else None,
        "revision": verification.revision if verification else 0,
        "documents": documents,
        "requiredDocuments": required,
        "complete": bool(
            verification and verification.submitted_at and set(required).issubset(uploaded)
        ),
    }


def _error(message: str, status: int):
    db.session.rollback()
    return jsonify(error=message), status


def _locked_rider() -> User | None:
    user = session_user_from_token()
    if user is None or user.role != "RIDER":
        return None
    return lock_user(user.id)


def _document_type(content: bytes) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    return None


@verification_blueprint.after_request
def prevent_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@verification_blueprint.get("")
@jwt_required()
def get_verification():
    user = session_user_from_token()
    if user is None:
        return jsonify(error="The account is unavailable."), 401
    if user.role != "RIDER":
        return jsonify(error="Rider access is required."), 403
    details = verification_details(user)
    review = latest_review(user.id)
    details["rejectionReason"] = (
        review["reason"] if review and user.approval_status == "REJECTED" else None
    )
    return jsonify(details)


@verification_blueprint.put("/documents/<document_type>")
@jwt_required()
def upload_document(document_type: str):
    user = _locked_rider()
    if user is None:
        return _error("Rider access is required.", 403)
    if document_type not in DOCUMENT_TYPES:
        return _error("Choose a valid verification document.", 400)
    verification = db.session.get(RiderVerification, user.id, populate_existing=True)
    if user.approval_status != "PENDING" or (verification and verification.submitted_at):
        return _error("Documents cannot be changed after submission or review.", 409)

    content = request.get_data(cache=False)
    if not content:
        return _error("Choose a file to upload.", 400)
    if len(content) > MAX_DOCUMENT_BYTES:
        return _error("Each document must be 5 MB or smaller.", 413)
    content_type = _document_type(content)
    allowed = {"image/jpeg", "image/png"}
    if document_type != "PHOTO":
        allowed.add("application/pdf")
    if content_type not in allowed or request.mimetype != content_type:
        if document_type == "PHOTO":
            return _error("Upload your photo as a JPG or PNG image.", 400)
        return _error("Upload this document as a JPG, PNG, or PDF file.", 400)

    document = db.session.get(RiderDocument, (user.id, document_type))
    if document is None:
        document = RiderDocument(user_id=user.id, document_type=document_type)
        db.session.add(document)
    document.content = content
    document.content_type = content_type
    document.uploaded_at = utc_now()
    db.session.commit()
    return jsonify(verification_details(user))


@verification_blueprint.post("/submit")
@jwt_required()
def submit_verification():
    user = _locked_rider()
    if user is None:
        return _error("Rider access is required.", 403)
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    verification = db.session.get(RiderVerification, user.id, populate_existing=True)
    if user.approval_status != "PENDING" or (verification and verification.submitted_at):
        return _error("Documents cannot be changed after submission or review.", 409)

    name = payload.get("aadhaarName")
    if not isinstance(name, str):
        return _error("Enter your name as shown on your Aadhaar card.", 400)
    name = " ".join(name.split())
    length = utf16_length(name)
    if not name or length is None or length > 120:
        return _error("Enter your name as shown on your Aadhaar card, up to 120 characters.", 400)
    if payload.get("consent") is not True:
        return _error("Confirm that your documents can be used to verify your application.", 400)

    rider = db.session.get(RiderProfile, user.id)
    if rider is None:
        return _error("Rider application details are unavailable.", 409)
    uploaded = {document["type"] for document in document_metadata(user.id)}
    if not set(required_documents(rider.vehicle_type)).issubset(uploaded):
        return _error("Upload all required documents before submitting.", 400)

    if verification is None:
        verification = RiderVerification(user_id=user.id, revision=0)
        db.session.add(verification)
    now = utc_now()
    verification.aadhaar_name = name
    verification.submitted_at = now
    verification.consent_at = now
    verification.revision = (verification.revision or 0) + 1
    db.session.commit()
    return jsonify(verification_details(user))


@verification_blueprint.post("/reopen")
@jwt_required()
def reopen_verification():
    user = _locked_rider()
    if user is None:
        return _error("Rider access is required.", 403)
    if user.approval_status != "REJECTED":
        return _error("Only a rejected application can be reopened.", 409)
    user.approval_status = "PENDING"
    user.is_active = False
    verification = db.session.get(RiderVerification, user.id, populate_existing=True)
    if verification is not None:
        verification.submitted_at = None
        verification.revision += 1
    db.session.commit()
    return jsonify(verification_details(user))


@verification_blueprint.get("/<int:user_id>/documents/<document_type>")
@jwt_required()
def view_document(user_id: int, document_type: str):
    user = session_user_from_token()
    if user is None:
        return jsonify(error="The account is unavailable."), 401
    is_owner = user.role == "RIDER" and user.id == user_id
    if not is_owner and _admin_user() is None:
        return jsonify(error="You do not have permission to view this document."), 403
    document = db.session.get(RiderDocument, (user_id, document_type))
    if document is None:
        return jsonify(error="Document not found."), 404
    extensions = {"image/jpeg": "jpg", "image/png": "png", "application/pdf": "pdf"}
    extension = extensions[document.content_type]
    response = Response(bytes(document.content), content_type=document.content_type)
    response.headers["Content-Disposition"] = (
        f'inline; filename="{document_type.lower()}.{extension}"'
    )
    response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
