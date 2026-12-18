# Conventions

- Times are local wall-clock: `HH:MM:SS` strings and ISO dates.
- Error text from `ValueError`, `Deny`, `Busy` and `Conflict` is shown to staff; write it plainly.
- Non-GET requests need the `X-Bells: 1` header (blocks other websites from driving the API).
- Frontend text goes through `h()` as text nodes. Never use `innerHTML`.
- Every screen must work with a finger alone. No `alert()` or `confirm()`: use `tell()` and `ask()`. New text
  fields get the on-screen keyboard by default; controls are at least 48 px tall.

- **Templates** live in `bells/templates.py` as plain data. Ids are prefixed per school (`nen-`). They only ever change the Settings draft.
