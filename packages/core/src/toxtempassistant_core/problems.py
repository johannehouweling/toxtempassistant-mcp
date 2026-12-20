"""Expected failures safe to show to researchers and their assistants."""


class Problem(ValueError):
    def __init__(self, code: str, message: str, next_step: str, *, user: bool = False):
        super().__init__(f"{message} {next_step}")
        self.code = code
        self.message = message
        self.next_step = next_step
        self.user = user
