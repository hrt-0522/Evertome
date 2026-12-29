"""参考文献の表で、列の区切りが消えた行を見つける。"""

from evertome.generation.application.site.pages import REFERENCES_HEADER, read_references

HEADER = "\t".join(REFERENCES_HEADER)


def problems(*fields):
    return read_references(HEADER + "\n" + "\t".join(fields) + "\n")[1]


def test_merged_columns_are_found():
    assert (
        problems("doc", "題", "発行元", "https://a.example https://b.example", "2026-12-28") == []
    )
    assert problems("doc", "題", "発行元", "https://a.example", "2026-12-28", "3.2 節を見た") == []
    merged = problems("doc", "題", "発行元", "https://a.example", "2026-12-28 3.2 節を見た")
    assert merged == [
        "references.tsv の doc の確認日が日付だけでない（補足との間のタブを確かめる）"
    ]
    # 前の列でタブが消えると、補足が確認日の列に来る
    shifted = problems("doc", "題 発行元", "https://a.example", "2026-12-28", "補足")
    assert "確認日が日付だけでない" in shifted[0]
    # 手元の資料を使う本では、URL の列に資料の場所が入る
    assert problems("doc", "題", "手元", "資料/flow.md#L3", "2026-12-28") == []
