import ast
from pathlib import Path

from itm_arena.domain.types import VALIDATION_ERROR_CODES

SOURCE_DIR = Path(__file__).resolve().parents[2] / "src" / "itm_arena"


def codes_used_in_sources() -> set[str]:
    # Collect the code of every ValidationError(...) call, positional or keyword,
    # in every module so a service that builds one is checked too (#52)
    codes = set()
    for path in SOURCE_DIR.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "ValidationError"):
                continue
            arguments = list(node.args[:1]) + [kw.value for kw in node.keywords if kw.arg == "code"]
            for argument in arguments:
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    codes.add(argument.value)
    return codes


def test_every_code_used_in_the_sources_is_listed():
    assert codes_used_in_sources() <= VALIDATION_ERROR_CODES


def test_every_listed_code_is_used_somewhere():
    assert VALIDATION_ERROR_CODES <= codes_used_in_sources()