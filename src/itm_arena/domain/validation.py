from itm_arena.domain.types import QuizDraft, ValidationError

QUESTION_COUNT = 10
CHOICE_COUNT = 4
MAX_QUESTION_LENGTH = 100
MAX_CHOICE_LENGTH = 50


def validate_quiz(draft: QuizDraft) -> list[ValidationError]:
    # Collect every problem instead of stopping at the first one,
    # so the creation screen can show all of them together
    errors: list[ValidationError] = []

    if len(draft.questions) != QUESTION_COUNT:
        errors.append(
            ValidationError(
                code="QUESTION_COUNT",
                position=None,
                message=(
                    f"A quiz needs exactly {QUESTION_COUNT} questions, "
                    f"got {len(draft.questions)}"
                ),
            )
        )

    # Positions are 1-based to match the question numbers users see
    for position, question in enumerate(draft.questions, start=1):
        # Trim first, so whitespace-only text counts as empty
        text = question.text.strip()
        if not text:
            errors.append(
                ValidationError("EMPTY_QUESTION", position, "Question is empty")
            )
        elif len(text) > MAX_QUESTION_LENGTH:
            errors.append(
                ValidationError(
                    "QUESTION_TOO_LONG",
                    position,
                    f"Question is longer than {MAX_QUESTION_LENGTH} characters",
                )
            )

        seen_choices: set[str] = set()
        duplicate_found = False
        for choice in question.choices:
            choice_text = choice.strip()
            if not choice_text:
                errors.append(
                    ValidationError("EMPTY_CHOICE", position, "A choice is empty")
                )
                # Empty choices are already reported, so skip the duplicate check
                continue
            if len(choice_text) > MAX_CHOICE_LENGTH:
                errors.append(
                    ValidationError(
                        "CHOICE_TOO_LONG",
                        position,
                        f"A choice is longer than {MAX_CHOICE_LENGTH} characters",
                    )
                )
            if choice_text in seen_choices and not duplicate_found:
                # Report duplicates once per question, not once per pair
                errors.append(
                    ValidationError(
                        "DUPLICATE_CHOICE", position, "Two choices are the same"
                    )
                )
                duplicate_found = True
            seen_choices.add(choice_text)

        if not 0 <= question.answer_index < CHOICE_COUNT:
            errors.append(
                ValidationError(
                    "INVALID_ANSWER",
                    position,
                    f"Answer must be between 0 and {CHOICE_COUNT - 1}",
                )
            )

    return errors
