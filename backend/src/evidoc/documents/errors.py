"""Safe document failures never contain client filenames or filesystem details."""


class DocumentFailure(Exception):
    def __init__(self, status: int = 404) -> None:
        self.status = status
        super().__init__("Document request could not be completed")
