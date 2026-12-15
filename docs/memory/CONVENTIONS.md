# Conventions

- Times are local wall-clock: `HH:MM:SS` strings and ISO dates.
- Error text from `ValueError`, `Deny`, `Busy` and `Conflict` is shown to staff; write it plainly.
- Non-GET requests need the `X-Bells: 1` header (blocks other websites from driving the API).
- Frontend text goes through `h()` as text nodes. Never use `innerHTML`.
