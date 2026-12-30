# type: ignore
import os
import shlex
from pathlib import Path

from invoke import task

# One org-agnostic image; each org is a service in the deployment repo (own data dir
# and host). GitHub Actions builds the image on a version tag (.github/workflows/image.yml);
# this repo only restarts the services. Services, secrets and routing live in the deployment repo.
IMAGE = "odas"  # local builds only; deployments pull REGISTRY_IMAGE
REGISTRY_IMAGE = "ghcr.io/sjev/odas"


@task
def venv(c):
    """Sync dependencies."""
    c.run("uv sync --group dev")


@task
def format(c):
    """Format code."""
    c.run("uv run ruff format src tests tools")


@task
def lint(c):
    """Run linters."""
    c.run("uv run ruff check src tests tools")
    c.run("uv run ruff format --check src tests tools")
    c.run("uv run mypy src tools tests")  # tests are the spec: they get the same rigour


@task
def test(c):
    """Run tests with coverage."""
    c.run("uv run pytest --cov=src --cov-report=term-missing -n auto")
    c.run("node --test 'tests/js/*.test.cjs'")


@task
def surface(c):
    """Regenerate docs/surface.md (structure, exports, routes, CLI) and docs/spec.md (specs)."""
    c.run("uv run python -m tools.surface")
    c.run("uv run python -m tools.spec_doc")


@task
def ci(c):
    """Run lint and tests."""
    lint(c)
    test(c)
    print("All checks passed!")


def _load_env() -> None:
    """Put .env in the environment, the way start_dev.sh and get_data.sh do.

    Without this a bare `inv check` falls back to the repo root and reports a
    missing schema instead of checking the dir the developer configured.
    """
    path = Path(".env")
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        os.environ.setdefault(key.strip(), os.path.expanduser(value.strip().strip("\"'")))


@task
def check(c):
    """Validate the zaken database; fail if any zaak has problems."""
    _load_env()  # only here: pytest picks its own ODAS_DATA_DIR per test.
    c.run("uv run odas check")


def _latest_tag(c) -> str:
    result = c.run("git describe --tags --abbrev=0", hide=True, warn=True)
    return result.stdout.strip() if result.ok else "v0.0.0"


@task(help={"part": "patch, minor, or major"})
def bump(c, part):
    """Tag a new semver release (git tag is the source of truth)."""
    if part not in ("patch", "minor", "major"):
        raise SystemExit("Usage: inv bump <patch|minor|major>")

    if c.run("git status --porcelain", hide=True).stdout.strip():
        raise SystemExit("Working tree is dirty. Commit or stash changes first.")

    c.run("git fetch --tags", hide=True)
    major, minor, patch = (int(x) for x in _latest_tag(c).lstrip("v").split("."))
    if part == "major":
        major, minor, patch = major + 1, 0, 0
    elif part == "minor":
        minor, patch = minor + 1, 0
    else:
        patch += 1

    tag = f"v{major}.{minor}.{patch}"
    c.run(f"git tag {tag}")
    c.run(f"git push origin {tag}")
    print(f"Tagged and pushed {tag}.")


def _version(c) -> str:
    return _latest_tag(c).lstrip("v")


@task
def version(c):
    """Print the current version (latest git tag)."""
    print(_version(c))


def _image_tag(c) -> str:
    """The exact commit that is built: `2.3.0`, or `2.3.0-103-gb1b7c65-dirty`.

    One host runs several orgs off one image. A tag that names the commit lets a
    stack move on its own: `latest` moved them all at once, and the second stack
    only found out at its next restart.
    """
    result = c.run("git describe --tags --dirty", hide=True, warn=True)
    return result.stdout.strip().lstrip("v") if result.ok else "0.0.0"


@task(pre=[ci])
def build_image(c):
    """Build the runtime image, tagged with the commit it was built from."""
    tag = _image_tag(c)
    c.run(f"docker build --network=host -t {IMAGE}:{tag} .")
    print(f"Built {IMAGE}:{tag}")


def _release_version(c) -> str:
    """The version of a clean, tagged commit. Exits when HEAD is not a release."""
    if c.run("git status --porcelain", hide=True).stdout.strip():
        raise SystemExit("Working tree is dirty. Commit or stash changes first.")
    result = c.run("git describe --tags --exact-match --match 'v*'", hide=True, warn=True)
    if not result.ok:
        raise SystemExit("This commit has no version tag. Run `inv bump` first.")
    return result.stdout.strip().lstrip("v")


def _push_image(c) -> None:
    """Build and push the release image from this machine."""
    release = _release_version(c)
    ci(c)
    tags = [f"{REGISTRY_IMAGE}:{release}", f"{REGISTRY_IMAGE}:latest"]
    c.run(f"docker build --network=host -t {tags[0]} -t {tags[1]} .")
    for tag in tags:
        c.run(f"docker push {tag}")


def _wait_for_build(c, tag: str) -> None:
    run = c.run(
        f"gh run list --workflow=image.yml --branch={tag} -L1 --json databaseId -q '.[0].databaseId'",
        hide=True,
    ).stdout.strip()
    if not run:
        raise SystemExit(f"No Image workflow run for {tag}. Did `inv bump` push the tag?")
    c.run(f"gh run watch {run} --exit-status", pty=True)


@task(
    help={
        "service": "Cycle one service only, e.g. odas-demo",
        "local": "Build and push the image here, for when GitHub Actions is down",
    }
)
def deploy(c, service="", local=False):
    """Wait for the image build of the latest tag, then cycle the odas services.

    `inv bump` pushes the tag, and the tag starts the Image workflow. The VPS pulls
    the image the compose files name. `up -d` recreates a service when the pulled
    image differs, so the services are cycled, not restarted.
    """
    _load_env()
    vps = os.getenv("ODAS_DEPLOY_VPS", "")  # ssh alias from your ~/.ssh/config
    stack = os.getenv("ODAS_DEPLOY_STACK", "/srv/stack")  # the compose dir on the VPS
    if not vps:
        raise SystemExit("Set ODAS_DEPLOY_VPS in .env first.")
    tag = _latest_tag(c)
    if local:
        _push_image(c)
    else:
        _wait_for_build(c, tag)

    # Every odas service in the deployment repo is named `odas-*`, so a new org needs no edit here.
    all_odas = "$(docker compose config --services | grep '^odas-')"
    pick = shlex.quote(service) if service else all_odas
    remote = f"cd {stack} && S={pick} && docker compose pull $S && docker compose up -d $S"
    c.run(f"ssh -t {vps} {shlex.quote(remote)}", pty=True)
    print(f"Deployed {tag}.")


@task
def clean(c):
    """Preview files to delete (safe mode)."""
    c.run("git clean -nfdx")
    if input("Delete? [y/N] ").lower() == "y":
        c.run("git clean -fdx")
