class DomainError(Exception):
    """A business-rule failure. REST and MCP both surface `code` and `message`."""

    def __init__(self, code: str, message: str, status: int = 400, **details):
        super().__init__(message)
        self.code, self.message, self.status, self.details = code, message, status, details

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, **self.details}
