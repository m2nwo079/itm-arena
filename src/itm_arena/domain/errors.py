class ArenaError(Exception):
    # Base class for rule violations handled by the UI layer
    pass


class AlreadyAttemptedError(ArenaError):
    pass


class OwnQuizError(ArenaError):
    pass


class QuizAlreadyExistsError(ArenaError):
    pass


class AccountLockedError(ArenaError):
    pass


class InvalidPinError(ArenaError):
    pass


class HiddenQuizError(ArenaError):
    pass



class InvalidSubmissionError(ArenaError):
    # Raised when submitted answers are missing, unknown, or out of range
    pass



class AlreadyReportedError(ArenaError):
    # Raised when the same user reports the same quiz a second time
    pass


class NotQuizOwnerError(ArenaError):
    # Raised when someone other than the owner tries to hide or show a quiz
    pass