"""今のコードと本の設定から、設定のバージョンを作る（約束 1。#512、ADR 0097）。

指示の文面は、役への指示を組み立てるモジュール（prompts・roles・agents）のソースの指紋にする。
指示は章ごとに中身が変わるので、出来上がった文ではなく、組み立て方の文面を指紋にする
（関門の検査役のバージョンを関数のソースの指紋にしているのと同じ考え。gate_records.py）。
"""

import functools
import importlib
import inspect
import pkgutil
from dataclasses import asdict
from typing import Any

import evertome.generation.application as application_package
from evertome.generation.application import agents
from evertome.generation.application.phases.finish import nodes as finish_nodes
from evertome.generation.application.phases.finish.roles import make_roles as make_finish_roles
from evertome.generation.application.phases.plan import nodes as plan_nodes
from evertome.generation.application.phases.plan.roles import make_roles as make_plan_roles
from evertome.generation.application.phases.revise import nodes as revise_nodes
from evertome.generation.application.phases.revise.roles import make_roles as make_revise_roles
from evertome.generation.application.phases.write.roles import make_roles as make_write_roles
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.domain.book import BookMeta
from evertome.generation.domain.config_version import ConfigSnapshot, fingerprint_text
from evertome.generation.domain.models import RoleModels, resolve_models

# 役への指示を組み立てるモジュールの名前（application の下の、この名前で終わるもの全部）
INSTRUCTION_MODULES = frozenset({"prompts", "roles", "agents"})


@functools.cache
def instruction_fingerprint() -> str:
    """役への指示を組み立てるモジュールのソースの指紋（プロセスの中で変わらないので 1 回だけ）。"""
    names = sorted(
        module.name
        for module in pkgutil.walk_packages(
            application_package.__path__, prefix=f"{application_package.__name__}."
        )
        if module.name.rsplit(".", 1)[-1] in INSTRUCTION_MODULES
    )
    sources = []
    for name in names:
        sources += [name, inspect.getsource(importlib.import_module(name))]
    return fingerprint_text(*sources)


LIMITS: dict[str, Any] = {
    "max_attempts": agents.MAX_ATTEMPTS,
    "rounds_per_attempt": agents.ROUNDS_PER_ATTEMPT,
    "plan_review_rounds": plan_nodes.MAX_ROUNDS,
    "finish_batch_size": finish_nodes.BATCH_SIZE,
    "revision_judge_batch_size": revise_nodes.JUDGE_BATCH_SIZE,
}


@functools.cache
def role_descriptions(models: RoleModels) -> tuple[dict[str, Any], ...]:
    roles = [
        *make_plan_roles(models),
        *make_write_roles(models),
        *make_finish_roles(models),
        *make_revise_roles(models),
    ]
    return tuple(role.describe() for role in roles)


def book_settings(meta: BookMeta) -> dict[str, Any]:
    """本ごとの設定のうち、本づくりの結果を左右するもの（名前や公開の名前は入れない）。"""
    return {
        **({"sources": meta.sources.model_dump(mode="json")} if meta.sources is not None else {}),
        **(
            {
                "role_models": {
                    role: asdict(value) for role, value in meta.model_snapshot.overrides
                },
                "problem_set": meta.problem_set,
            }
            if meta.experiment and meta.model_snapshot
            else {}
        ),
        "verify_code": meta.verify_code,
        "verify_domains": sorted(meta.verify_domains),
        "auto_revise": meta.auto_revise,
        "simulate": meta.simulate,
    }


def current_config(services: BookServices) -> ConfigSnapshot:
    """この本を今のコードで動かすときの設定（作るだけで、残さない）。"""
    meta = settings_of(services)
    models = resolve_models(meta)
    return ConfigSnapshot(
        models=models.as_dict(),
        instructions=instruction_fingerprint(),
        limits=dict(LIMITS),
        roles=[dict(role) for role in role_descriptions(models)],
        book=book_settings(meta),
    )


def record_config(services: BookServices) -> ConfigSnapshot:
    """今の設定を作り、元の JSON をまだなければ残す（実行を始めるときに呼ぶ）。"""
    snapshot = current_config(services)
    services.config_versions.keep(snapshot)
    return snapshot
