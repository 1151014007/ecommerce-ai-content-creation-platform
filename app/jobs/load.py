def load_handlers():
    # Imports register implementations; no network, filesystem or model calls at import.
    import app.features.copy.service  # noqa: F401
    import app.features.images.service  # noqa: F401
    import app.features.layouts.service  # noqa: F401
    import app.features.audio.service  # noqa: F401
    import app.features.video.service  # noqa: F401
    import app.features.video.composition  # noqa: F401
    import app.features.adapt.service  # noqa: F401
    import app.features.vision.service  # noqa: F401
