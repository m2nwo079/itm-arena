"""Sample users, quizzes and attempts for a local demo (#54).

Create the sample users, quizzes and attempts through the services.

Nothing here writes to the database directly, so every seeded row passed
the same rules as a row typed into the app. Anything already there is
left as it is, so running this twice changes nothing.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from itm_arena.domain.types import (
    QuestionDraft,
    QuestionView,
    QuizDraft,
    SubmittedAnswer,
)
from itm_arena.domain.validation import CHOICE_COUNT, normalize_quiz, validate_quiz
from itm_arena.services.auth import EntryStatus, enter
from itm_arena.domain.errors import HiddenQuizError
from itm_arena.services.quizzes import (
    attempt_result,
    create_quiz,
    start_attempt,
    submit_attempt,
)
from itm_arena.services.ranking import my_quiz

SAMPLE_PIN = "1234"

# The one sample user without a quiz, so the demo also shows a plain solver
SAMPLE_SOLVER = "빙화"


def _draft(questions: list[tuple[str, list[str], int]]) -> QuizDraft:
    # (question text, four choices, zero-based index of the correct choice)
    return QuizDraft(
        questions=[
            QuestionDraft(text=text, choices=choices, answer_index=answer_index)
            for text, choices, answer_index in questions
        ]
    )


SAMPLE_QUIZZES: list[tuple[str, QuizDraft]] = [
    (
        "민유",
        _draft(
            [
                ("내가 가장 좋아하는 계절은?", ["봄", "여름", "가을", "겨울"], 1),
                ("주말에 내가 가장 자주 가는 곳은?", ["서점", "영화관", "바닷가", "헬스장"], 2),
                ("내가 아침에 꼭 챙기는 것은?", ["아이스 아메리카노", "따뜻한 녹차", "두유", "탄산수"], 0),
                ("내가 끝까지 못 먹는 음식은?", ["오이", "가지", "당근", "깻잎"], 1),
                ("내 휴대폰 배경화면은?", ["기본 배경", "바다 사진", "좋아하는 가수", "강아지 사진"], 1),
                ("내가 요즘 배우고 싶은 것은?", ["서핑", "피아노", "중국어", "목공"], 0),
                ("내가 가장 늦게 자는 요일은?", ["월요일", "수요일", "금요일", "일요일"], 2),
                ("내가 여행 가면 꼭 하는 일은?", ["시장 구경", "박물관 가기", "사진 정리", "숙소에서 쉬기"], 0),
                ("내가 즐겨 듣는 음악은?", ["발라드", "힙합", "시티팝", "클래식"], 2),
                ("내가 가장 아끼는 물건은?", ["손목시계", "텀블러", "만년필", "헤드폰"], 3),
            ]
        ),
    ),
    (
        "섭현",
        _draft(
            [
                ("내가 하루 중 가장 좋아하는 시간은?", ["아침", "점심", "저녁", "새벽"], 3),
                ("내가 가장 많이 읽는 책은?", ["소설", "역사책", "에세이", "만화"], 1),
                ("내가 키우고 싶은 동물은?", ["고양이", "강아지", "앵무새", "거북이"], 0),
                ("내가 카페에서 시키는 것은?", ["라떼", "자몽에이드", "핫초코", "캐모마일차"], 3),
                ("내가 가장 싫어하는 날씨는?", ["눈 오는 날", "비 오는 날", "아주 더운 날", "흐린 날"], 2),
                ("내 방에 가장 많은 것은?", ["책", "옷", "인형", "화분"], 0),
                ("내가 시험 전날에 꼭 하는 일은?", ["방 청소", "산책", "음악 듣기", "단 거 먹기"], 1),
                ("내가 가장 잘하는 요리는?", ["김치찌개", "파스타", "계란말이", "볶음밥"], 2),
                ("내가 받고 싶은 선물은?", ["책 상품권", "운동화", "무선 이어폰", "향초"], 0),
                ("내가 가장 오래 해 본 취미는?", ["드로잉", "기타", "수영", "보드게임"], 3),
            ]
        ),
    ),
    (
        "민구",
        _draft(
            [
                ("내가 가장 좋아하는 운동은?", ["축구", "농구", "배드민턴", "탁구"], 1),
                ("내가 게임에서 고르는 역할은?", ["공격", "수비", "지원", "아무거나"], 2),
                ("내가 편의점에서 꼭 사는 것은?", ["삼각김밥", "초코우유", "컵라면", "젤리"], 3),
                ("내 운동화 색은 주로?", ["검정", "흰색", "남색", "빨강"], 1),
                ("내가 주말 아침에 하는 일은?", ["늦잠", "조깅", "청소", "영상 보기"], 1),
                ("내가 못 참는 것은?", ["줄 서기", "늦는 사람", "더운 날씨", "시끄러운 소리"], 0),
                ("내가 가장 많이 쓰는 앱은?", ["지도", "메모", "음악", "사진"], 2),
                ("내가 가 보고 싶은 나라는?", ["일본", "스페인", "아이슬란드", "호주"], 3),
                ("내가 좋아하는 간식은?", ["감자칩", "약과", "마카롱", "호두과자"], 1),
                ("내가 하루에 꼭 하는 것은?", ["스트레칭", "일기 쓰기", "영어 단어", "낮잠"], 0),
            ]
        ),
    ),
]

SAMPLE_NICKNAMES = [nickname for nickname, _ in SAMPLE_QUIZZES] + [SAMPLE_SOLVER]

# (quiz owner, solver, the score the solver should end with)
SAMPLE_ATTEMPTS: list[tuple[str, str, int]] = [
    # 민유's quiz ends 7, 7, 5, which the ranking screen shows as ranks 1, 1, 3
    ("민유", "섭현", 7),
    ("민유", "민구", 7),
    ("민유", "빙화", 5),
    ("섭현", "민유", 9),
    ("섭현", "빙화", 4),
    ("민구", "민유", 6),
]

@dataclass(frozen=True)
class SeedReport:
    # How many rows this run created, not how many exist
    users: int
    quizzes: int
    attempts: int


def seed_sample_data(factory: sessionmaker[Session], now: datetime) -> SeedReport:
    """Create the sample users, quizzes and attempts through the services.

    Nothing here writes to the database directly, so every seeded row passed
    the same rules as a row typed into the app. This expects a database that
    does not hold the sample data yet; skipping what is there comes next.
    """
    user_ids: dict[str, int] = {}
    created_users = 0
    for nickname in SAMPLE_NICKNAMES:
        result = enter(factory, nickname, SAMPLE_PIN, now)
        if result.status is EntryStatus.CREATED:
            created_users += 1
        elif result.status is not EntryStatus.LOGGED_IN:
            # Never try again: a second wrong PIN brings the account closer to
            # the lockout in #5, and the nickname may belong to a real person
            raise RuntimeError(
                f'The nickname "{nickname}" belongs to someone with another PIN, '
                "so no sample data was created. Change that name in sample_data.py."
            )
        user_ids[nickname] = result.user_id

    quiz_ids: dict[str, int] = {}
    drafts: dict[str, QuizDraft] = {}
    created_quizzes = 0
    for nickname, draft in SAMPLE_QUIZZES:
        # The draft is needed either way, because the answers come from it
        drafts[nickname] = _checked(nickname, draft)
        existing = my_quiz(factory, user_ids[nickname])
        if existing is not None:
            quiz_ids[nickname] = existing.quiz_id
            continue
        quiz_ids[nickname] = create_quiz(
            factory, user_ids[nickname], nickname, drafts[nickname]
        )
        created_quizzes += 1

    created_attempts = 0
    for owner, solver, score in SAMPLE_ATTEMPTS:
        quiz_id = quiz_ids[owner]
        solver_id = user_ids[solver]
        try:
            if attempt_result(factory, quiz_id, solver_id) is not None:
                continue
            views = start_attempt(factory, quiz_id, solver_id)
            submit_attempt(
                factory, quiz_id, solver_id, _pick(views, drafts[owner], score)
            )
        except HiddenQuizError:
            # Someone hid this quiz while using the app, and its attempts are
            # already saved, so leave it alone instead of failing the run
            continue
        created_attempts += 1

    return SeedReport(
        users=created_users, quizzes=created_quizzes, attempts=created_attempts
    )


def _checked(nickname: str, draft: QuizDraft) -> QuizDraft:
    # The two calls the creation screen makes (#11), because create_quiz checks
    # the one-quiz-per-user rule only and never looks at the questions
    cleaned = normalize_quiz(draft)
    errors = validate_quiz(cleaned)
    if errors:
        raise RuntimeError(
            f'The sample quiz of "{nickname}" is not valid: {errors[0].message}'
        )
    return cleaned


def _pick(
    views: list[QuestionView], draft: QuizDraft, score: int
) -> list[SubmittedAnswer]:
    # The first `score` questions right and the rest wrong, so the scores in
    # SAMPLE_ATTEMPTS are what the ranking screen ends up showing. A view
    # never carries the answer, so it comes from the draft by position.
    answers = []
    for view in views:
        correct = draft.questions[view.position - 1].answer_index
        picked = correct if view.position <= score else (correct + 1) % CHOICE_COUNT
        answers.append(
            SubmittedAnswer(question_id=view.question_id, selected_index=picked)
        )
    return answers
