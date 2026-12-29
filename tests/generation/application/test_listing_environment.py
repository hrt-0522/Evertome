"""掲載プログラムを、どの環境で誰が確かめるかを、書く側と検査する側に同じ言葉で伝える。"""

from evertome.generation.application.prompts import LISTING_GUIDE, LISTING_REVIEW


def test_writers_and_reviewers_know_who_runs_the_listings():
    for guide in (LISTING_GUIDE, LISTING_REVIEW):
        assert "道具が Python 3.12 の環境で実際に動かし" in guide
    # 動かせないバージョンの約束をさせず、記録がないことだけで章を止めない
    assert "要件書にないバージョンで動かすことを、合格の条件や本文の約束にしない" in LISTING_GUIDE
    assert "記録がないことだけでは誤りにしない" in LISTING_REVIEW
    assert "結果が変わる具体的な箇所" in LISTING_REVIEW
