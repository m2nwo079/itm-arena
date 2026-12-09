# ITM Arena

A social quiz app where ITM students write quizzes about themselves
and find out who knows their classmates best.

## Purpose

Students in the same program often see each other in class but have few
light, low-pressure ways to get to know each other. ITM Arena gives them
one shared place to do that: each student writes a short quiz about
themselves, classmates solve it, and each quiz's ranking shows who knows
its author best.

Link-based quiz sites such as QuizForFriend focus on a single quiz shared
through a link. ITM Arena is built for one group instead:

- All quizzes in the group appear in one list.
- Players use one account (nickname and PIN) for every quiz, and each quiz
  has its own ranking.
- Answers are graded on the server, so they are not exposed to players.
- Each quiz can be solved only once, and users cannot solve their own quiz.
- Quizzes that break the rules can be reported and hidden.

## Intended users

ITM students.

## Features

- Sign up and log in with a nickname (2 to 12 Korean letters, English
  letters, or digits) and a 4-digit PIN. After five wrong PINs in a row,
  the account is locked for 10 minutes.
- Make one quiz per user: 10 questions about yourself, each with four
  choices and one correct answer. You review the questions before saving.
- Browse every visible quiz in one list, newest first. Quizzes you made or
  already solved are marked.
- Solve each quiz once. After submitting, you see your score and, for each
  question, your answer and the correct one.
- See the ranking of each quiz. Tied scores share a rank (for example,
  10, 10, 8 are ranked 1, 1, 3), and only nicknames and scores are shown.
- Report a quiz that breaks the privacy rules. A quiz is hidden after
  three reports from different users.
- Manage your own quiz in My quiz: see how many people solved and reported
  it, and hide or show it yourself.

## Getting started

You need Git and Python 3.12, the version this project targets.

Clone the repository:

    git clone https://github.com/m2nwo079/itm-arena.git
    cd itm-arena

Create a virtual environment and install the dependencies.

On macOS or Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

On Windows (PowerShell):

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

Run the tests:

    pytest

Create the sample data. This is optional, but it gives you something to
look at on an empty database:

    python seed.py

It adds four fictional users, three quizzes, and six solved attempts,
including one quiz where two scores tie. Every sample user signs in with
the PIN 1234. Running it again changes nothing. The nicknames, questions,
and answers are all invented.

Run the app:

    streamlit run app.py

The app opens in your browser. Activate the virtual environment again
each time you open a new terminal.

The data is stored in `itm_arena.db` in the project folder, which Git
ignores. To start over, stop the app and delete that file.

## Example usage

This walk-through assumes you created the sample data first.

1. On the entry screen, type a new nickname and a 4-digit PIN, then press
   Enter. A nickname that does not exist yet creates a new account.
2. Quizzes lists the three sample quizzes. Press Solve on 민유's quiz.
3. Choose one answer for each of the 10 questions and press Submit. You
   see your score and, for each question, whether your answer was correct.
4. Press See ranking. Your score appears together with the sample players,
   two of whom share first place with 7 points.
5. Open Make my quiz in the sidebar, write 10 questions about yourself,
   press Review, check the answers, and press Confirm and save.
6. Open My quiz to see how many people solved or reported your quiz, and
   press Hide or Show to take it out of the list or bring it back.

## Current limitations

- There is no online version. Deployment was dropped from the scope (#14),
  so the app runs locally only.
- Demo mode was dropped from the scope (#2). The sample data comes from
  the seed script instead, which writes to the same local database.
- A saved quiz cannot be edited or deleted, and each user can make only
  one quiz.
- A forgotten PIN cannot be reset.
- A quiz hidden by three reports cannot be shown again.
- If two people sign up with the same nickname at the same moment, one of
  them sees an error instead of a message (UNIQUE constraint race, #32).

## Tech stack

Python, Streamlit, SQLAlchemy, SQLite, pytest, GitHub Actions (CI)

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

We chose MIT for three reasons:

- It is short and easy for a small student team to read and apply.
- It lets anyone reuse, modify, and learn from our code, which fits a
  course project meant to be shared, as long as the copyright notice is kept.
- It is a permissive license that works with the libraries we depend on:
  Streamlit (Apache-2.0), and SQLAlchemy and pytest (MIT). We only import
  these libraries and do not copy or modify their code, so our own code
  can stay MIT.

Copyright (c) 2026 Lee Min Woo, Lee Suk Hyun, Yu Byeong Hwa, Shin Min Gyu