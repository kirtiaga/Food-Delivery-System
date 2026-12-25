# Resolve customer ordering PR review feedback

**Date:** 2026-12-25

## Changes

- Split customer addresses, cart routes, checkout, trip matching, and shared ordering helpers into focused backend modules.
- Split checkout address/cart loading, pricing, record creation, and response assembly into helpers.
- Applied shared customer and restaurant role decorators, city creation, and UTC timestamp helpers.
- Load a customer's cart once with the menu, prevent overlapping quantity writes, and use API-provided quantity and delivery-fee configuration.
- Close expired Saver batches before matching new orders and exclude cancelled orders from batch capacity.
- Renumber the customer cart migration to 006 because migration 005 is used by authentication throttling.

## Validation

- Ordering, authentication, and catalog backend tests passed.
- Frontend ESLint passed.
- Scoped Prettier formatting applied to the touched frontend files.
