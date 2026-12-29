from __future__ import annotations

from tests.support import calls_with
from tests.support import text_files

CORPORATE_CA = "-----BEGIN CERTIFICATE-----\nCORPORATE-CA-FOR-TEST\n-----END CERTIFICATE-----\n"


def test_zscaler_bundle_is_staged_into_the_build_context_and_installed_in_both_images(bake, make, tmp_path):
    bundle = tmp_path / "corporate.pem"
    bundle.write_text(CORPORATE_CA)
    project = bake(include_zscaler="yes")

    result = make(project, "up", extra_env={"SSL_CERT_FILE": str(bundle)})

    assert result.returncode == 0, result.stderr
    assert (project / "certs" / "ca-bundle.pem").read_text() == CORPORATE_CA
    assert len(calls_with(result.calls, "build")) == 2
    assert "certs/ca-bundle.pem" in (project / "Containerfile").read_text()
    assert "certs/ca-bundle.pem" in (project / "proxy" / "Containerfile").read_text()
    assert "certs/" in (project / ".gitignore").read_text()


def test_without_zscaler_no_certificate_handling_is_generated(project):
    assert [p.name for p, text in text_files(project).items() if "ca-bundle" in text and p.name != ".gitignore"] == []


def test_zscaler_bundle_is_trusted_inside_the_vm_so_it_can_pull_base_images(bake, make, tmp_path):
    bundle = tmp_path / "corporate.pem"
    bundle.write_text(CORPORATE_CA)
    project = bake(include_zscaler="yes")

    result = make(project, "machine-up", extra_env={"SSL_CERT_FILE": str(bundle)})

    installs = calls_with(result.calls, "machine", "ssh")
    assert result.returncode == 0, result.stderr
    assert len(installs) == 1
    assert installs[0].stdin == CORPORATE_CA
    assert "update-ca-trust" in " ".join(installs[0].args)


def test_without_zscaler_the_vm_is_not_modified_after_creation(project, make):
    result = make(project, "machine-up")

    assert calls_with(result.calls, "machine", "ssh") == ()
