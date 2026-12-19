"""
Quote providers. Each provider lives in its own module and turns a
QuoteRequest into a list of Quote rows. api/quotes/service.py runs every
configured provider side by side and falls back to clearly labelled
estimates when none is set up.

To add a provider: write a class with `name`, `configured()` and
`async quote(req) -> list[Quote]`, then add it to PROVIDERS in service.py.
"""
