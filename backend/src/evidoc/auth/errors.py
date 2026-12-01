"""No credential/user existence details enter public failure responses."""


class AuthFailure(Exception):
    def __init__(self, status: int = 401) -> None:
        super().__init__("Authentication request rejected")
        self.status = status
