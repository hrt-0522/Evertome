"""動く図（stage）：題材を知らない共通の部品。

計画役が書くのは、つまみと、制限した Python の短い手順だけ。ここで手順を実際に動かして
コマを作り、読者の画面はできたコマを描く（ADR 0117）。
"""

from evertome.generation.domain.stage.checks import stage_errors
from evertome.generation.domain.stage.frames import StageRuns, frames_of
from evertome.generation.domain.stage.program import ProgramError
from evertome.generation.domain.stage.spec import Control, LegendItem, Stage, StageAnswer

__all__ = [
    "Control",
    "LegendItem",
    "ProgramError",
    "Stage",
    "StageAnswer",
    "StageRuns",
    "frames_of",
    "stage_errors",
]
