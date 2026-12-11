"""Safe document failures never contain client filenames or filesystem details."""


class DocumentFailure(Exception):
    def __init__(self, status: int = 404, *, code: str = "document_unavailable") -> None:
        self.status = status
        self.code = code
        super().__init__("Document request could not be completed")
