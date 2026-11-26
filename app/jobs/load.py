def load_handlers():
    # Imports register implementations; no network, filesystem or model calls at import.
    import app.features.copy.service  # noqa: F401
