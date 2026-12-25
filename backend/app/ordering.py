from flask import Blueprint

from .customer_addresses import customer_addresses_blueprint
from .customer_cart import customer_cart_blueprint
from .customer_checkout import orders_blueprint

ordering_blueprint = Blueprint("ordering", __name__)
ordering_blueprint.register_blueprint(customer_addresses_blueprint)
ordering_blueprint.register_blueprint(customer_cart_blueprint)
