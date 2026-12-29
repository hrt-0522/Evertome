"""書く役・直す役・仕上げ役が、許された形で検査を動かし、参考文献の表を崩さない（#756）。"""

from evertome.generation.application import agents, prompts
from evertome.generation.application.phases.finish.prompts import finisher_prompt
from evertome.generation.application.phases.revise.prompts import FIXER_STEPS
from evertome.generation.application.phases.write.prompts import WRITER_STEPS


def test_the_command_is_shown_with_the_only_accepted_form():
    command = agents.check_command()
    assert f"Bash({command}:*)" in agents.writer_tools()
    finisher = finisher_prompt({}, {"outline": {"title": "本", "parts": []}}, [], "", command)
    steps = [text.format(check_command=command) for text in (WRITER_STEPS, FIXER_STEPS)]
    for text in [*steps, finisher]:
        assert command in text and prompts.CHECK_FORM in text
    assert "--book ." in prompts.CHECK_FORM and "cd" in prompts.CHECK_FORM


def test_a_single_field_is_edited_without_losing_the_tabs():
    assert "前後のタブを残す" in prompts.PAGE_RULES
