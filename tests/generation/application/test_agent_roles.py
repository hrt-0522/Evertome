"""役ごとの「守るファイル」と「人が画面で書き換えるファイル」（#43）。"""

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.agents import screen_edits
from evertome.generation.application.phases.finish.roles import make_roles as finish_roles
from evertome.generation.application.phases.revise.roles import make_roles as revise_roles
from evertome.generation.application.phases.write.roles import make_roles as write_roles
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.models import PRODUCTION
from evertome.workflow import NodeContext


def context(root: Path) -> NodeContext:
    # screen_edits が見るのは、本を開いたときの置き場所（services.paths）だけ
    return cast(NodeContext, SimpleNamespace(project_root=root, services=open_book(root)))


def test_screen_edits_are_the_files_the_screen_writes(tmp_path):
    paths = BookPaths(tmp_path)
    assert set(screen_edits(context(tmp_path))) == {
        paths.meta_path,  # 「採用したら自動で直す」
        paths.revise_dir,  # 修正項目の採用・見送り・足す
        paths.ledger_path,  # 台帳の候補の承認・書き換え・却下
        paths.requirements_dir,  # 要件定義の対話・下書き
        paths.assets_dir,  # 人が置く素材
    }


@pytest.mark.parametrize(
    "role",
    [role for make in (write_roles, finish_roles, revise_roles) for role in make(PRODUCTION)],
    ids=lambda role: role.name,
)
def test_every_guarded_role_does_not_blame_the_agent_for_screen_edits(role):
    if role.protected_paths is None:
        pytest.skip("守るファイルがない役")
    assert role.shared_paths is screen_edits
