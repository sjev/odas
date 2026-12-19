# Backlog

## B1: a form post clears every field it omits

Deferred by the owner on 2026-12-19. Browsers post every field, so nobody hits it today.

- Where: `web/zaken/edit_handlers.py` (case editor), `web/public/routes_inzien.py` (indiener editor), `web/core/web_helpers.py` (log-entry editor).
- Risk: a partial post (API call, custom form, old template) wipes the fields it leaves out.
- Choice for the owner: omitted = unchanged (needs a hidden empty field for checkboxes), or omitted = cleared (today).
- Source: `bhv-spec` branch, `wip/spec-proposal/README.md`, which also lists B2–B14 unchecked against the new layout.
