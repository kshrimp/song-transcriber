class PipelineError(Exception):
    """A stage failed for a reason worth showing to the user."""

    def __init__(self, stage: str, message: str) -> None:
        super().__init__(f"{stage}: {message}")
        self.stage = stage
        self.message = message
