"""CI が infra/ の Terraform を検査し、そのバージョンが versions.tf と合っているか（#399）。"""

import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
CI = (REPOSITORY / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
VERSIONS = (REPOSITORY / "infra" / "auth0" / "versions.tf").read_text(encoding="utf-8")
LOCK = (REPOSITORY / "infra" / "auth0" / ".terraform.lock.hcl").read_text(encoding="utf-8")


def required_terraform_version():
    match = re.search(r'required_version\s*=\s*"=\s*([\d.]+)"', VERSIONS)
    assert match, "versions.tf の required_version が「= x.y.z」で固定されていない"
    return match.group(1)


def test_ci_installs_the_same_terraform_version_as_versions_tf():
    assert f'terraform_version: "{required_terraform_version()}"' in CI


def test_ci_checks_format_and_validates_without_a_backend_or_credentials():
    assert "terraform fmt -check -recursive" in CI
    assert "terraform init -backend=false -input=false -lockfile=readonly" in CI
    assert "terraform validate" in CI
    # 状態と資格情報は Mac にだけある（ADR 0045）。CI では plan・apply をしない
    assert "terraform plan" not in CI and "terraform apply" not in CI


def test_the_lock_file_has_hashes_for_the_mac_and_for_linux_ci():
    # h1 はその OS の展開した中身の印。Mac で当て、Linux の CI で検査するので、両方が要る
    assert len(re.findall(r'"h1:[^"]+"', LOCK)) >= 2
