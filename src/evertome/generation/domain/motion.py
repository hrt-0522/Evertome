"""説明ごとに決める「動かし方」。教材の種類を選ぶ前に、読者が頭の中で追う変化から考える。"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]


class Motion(BaseModel, extra="forbid"):
    change: Words = Field(
        description="この説明を読むとき、読者が頭の中で追わなければならない変化。何が、いつ、どう変わるか。なければ「なし」"
    )
    way: Literal["steps", "parameter", "none"] = Field(
        description="steps＝一手ずつ進めて見せる、parameter＝値を変えて結果や形の違いを見せる、none＝動かさなくても分かる"
    )
    reason: Words = Field(
        description="その見せ方で goal の誤解が解ける理由。none なら動かさなくても分かる理由"
    )
