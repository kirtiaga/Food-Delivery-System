# Resolve restaurant operations PR review feedback

**Date:** 2026-12-25

## Changes

- Use SQL Server compatible boolean predicates and the shared restaurant authorization decorator.
- Extract menu input validation and make restaurant order status transitions explicit.
- Keep cancelled order memberships in trip history while excluding them from the active Saver batch capacity.
- Preserve the current restaurant order list when background polling fails, and render menu management beside orders.

## Validation

- Backend operations, ordering, auth, and catalog tests passed.
- Frontend lint and production build passed.
