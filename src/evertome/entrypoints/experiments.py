"""問題のセットから、モデルの組み合わせごとに実験の本を作る手順（#523、ADR 0096・0098）。

評価の基盤（問題のセット）と生成の基盤（本・要件書・ループ）をつなぐので、組み立ての側に置く。

- 本の ID は x-<セット>-v<バージョン>-<組み合わせ>-<番号>。同じ実験を 2 回作ろうとしたら、
  フォルダを作る前に全部を確かめて断る（半端な実験を残さない）
- 要件書は問題のセットのものをそのまま下書きに置いて確定する（要件定義の会話はしない）
- 実験の本は公開しないので、公開用の名前も控えのリポジトリも作らない（本ごとの git は手元にある）
- start が真なら計画のループを始める。どの本も同じサブスクの利用枠を使う（ADR 0095）
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from evertome.application import books
from evertome.application.app import PLAN_GRAPH
from evertome.application.services import BookServices
from evertome.application.supervisor import Supervisor
from evertome.domain.book import Book, check_book_id
from evertome.domain.models import check_lineup
from evertome.domain.ports import BookCatalog
from evertome.evaluation.domain.problem_sets import ProblemSet

MAX_COPIES = 3


class ExperimentExistsError(FileExistsError):
    """同じ実験の本がもうある。"""


@dataclass(frozen=True)
class Experiment:
    problem_set: ProblemSet
    books: tuple[Book, ...]


def experiment_book_id(problem_set: ProblemSet, lineup: str, copy: int) -> str:
    return check_book_id(f"x-{problem_set.id}-v{problem_set.version}-{lineup}-{copy}")


def plan_book_ids(
    problem_set: ProblemSet, lineups: Sequence[str], copies: int
) -> list[tuple[str, str, int]]:
    """（本の ID, 組み合わせ, 番号）の並び。組み合わせの順に、番号を 1 から。"""
    if not 1 <= copies <= MAX_COPIES:
        raise ValueError(f"1 つの組み合わせで作る冊数は 1〜{MAX_COPIES} にしてください")
    if not lineups or len(set(lineups)) != len(lineups):
        raise ValueError("モデルの組み合わせを、重ならないように 1 つ以上選んでください")
    for lineup in lineups:
        check_lineup(lineup)
    return [
        (experiment_book_id(problem_set, lineup, copy), lineup, copy)
        for lineup in lineups
        for copy in range(1, copies + 1)
    ]


def start_experiment(
    catalog: BookCatalog,
    open_book: Callable[[Path], BookServices],
    supervisor: Supervisor,
    problem_set: ProblemSet,
    lineups: Sequence[str],
    copies: int,
    *,
    simulate: bool = False,
    start: bool = True,
) -> Experiment:
    planned = plan_book_ids(problem_set, lineups, copies)
    taken = [book_id for book_id, _, _ in planned if catalog.get(book_id) is not None]
    if taken:
        raise ExperimentExistsError("同じ実験の本がもうあります：" + "、".join(taken))
    made = []
    for book_id, lineup, copy in planned:
        book = catalog.create(
            f"{problem_set.requirements.get('title') or problem_set.title}（{lineup}・{copy}）",
            simulate,
            book_id=book_id,
            experiment=True,
            model_lineup=lineup,
            problem_set=problem_set.ref,
        )
        services = open_book(book.root)
        books.intake(services, simulate).edit_draft(dict(problem_set.requirements))
        books.commit_requirements(services, simulate)
        if start:
            supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
        made.append(book)
    return Experiment(problem_set, tuple(made))
