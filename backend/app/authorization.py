from collections.abc import Callable
from functools import wraps
from typing import Any, TypeVar, cast

from flask import jsonify
from flask_jwt_extended import jwt_required

from .auth import current_user_from_token

View = TypeVar("View", bound=Callable[..., Any])


def _role_required(role: str, message: str, user_argument: str) -> Callable[[View], View]:
    def decorate(view: View) -> View:
        @wraps(view)
        @jwt_required()
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            user = current_user_from_token()
            if user is None:
                return jsonify(error="The account is unavailable."), 401
            if user.role != role:
                return jsonify(error=message), 403
            return view(*args, **{**kwargs, user_argument: user})

        return cast(View, wrapped)

    return decorate


def customer_required[View: Callable[..., Any]](view: View) -> View:
    return _role_required("CUSTOMER", "Customer access is required.", "customer")(view)


def restaurant_required[View: Callable[..., Any]](view: View) -> View:
    return _role_required("RESTAURANT", "Approved restaurant access is required.", "user")(view)
