"""Auth0 の中の札も Evertome にそろえる（ADR 0086・#479）。"""

import re
from pathlib import Path

AUTH0 = Path(__file__).resolve().parents[2] / "infra" / "auth0"


def terraform_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(AUTH0.glob("*.tf")))


def test_api_identifier_is_evertome():
    variables = (AUTH0 / "variables.tf").read_text(encoding="utf-8")
    block = re.search(r'variable "api_identifier" \{(.*?)\n\}', variables, re.DOTALL)
    assert block is not None
    assert 'default     = "https://evertome/api/v1"' in block.group(1)


def test_google_connection_is_named_evertome():
    assert 'name     = "evertome-google"' in (AUTH0 / "login.tf").read_text(encoding="utf-8")


def test_no_old_names_left_in_the_auth0_settings():
    assert "textbook" not in terraform_text().lower()
