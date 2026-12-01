from itm_arena.domain.errors import HiddenQuizError

REPORTS_TO_HIDE = 3


def is_quiz_visible(hidden_by_owner: bool, hidden_by_reports: bool) -> bool:
    # A quiz is shown only when neither the owner nor the reports have hidden it
    return not hidden_by_owner and not hidden_by_reports


def ensure_quiz_visible(hidden_by_owner: bool, hidden_by_reports: bool) -> None:
    # Called before solving a quiz or showing its ranking (#7, #13)
    if not is_quiz_visible(hidden_by_owner, hidden_by_reports):
        raise HiddenQuizError("This quiz is not available.")


def should_hide_by_reports(report_count: int) -> bool:
    return report_count >= REPORTS_TO_HIDE