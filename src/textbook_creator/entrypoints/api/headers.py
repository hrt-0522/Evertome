"""操作が受け取るヘッダーの型。"""

from typing import Annotated

from fastapi import Header

# 直す操作は、読んだときの印を必ず受け取る（無ければ 422、今の印と違えば 412。design/api.md 2 節）
IfMatch = Annotated[
    str,
    Header(
        alias="If-Match",
        min_length=1,
        description="読んだときの etag（必ず付ける）。今の印と合わなければ 412",
    ),
]
