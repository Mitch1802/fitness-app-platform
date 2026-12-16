"""Manual main-only TEST publisher. No deploy credentials or server access."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REPO = "Mitch1802/fitness-app-platform"
REPO_ID = 1265543306
REGISTRY = "ghcr.io/mitch1802/fitness-app"
CI_PATH = ".github/workflows/01_ci.yml"
FILES = ("docker-compose.yml", "docker/django/Dockerfile", "docker/django/entrypoint",
         "docker/django/start", "docker/nginx/Dockerfile", "default.conf", ".env.example", ".dockerignore")
LIMIT = 65536


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def command(*args, **kwargs):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=600, **kwargs).stdout


def api(path):
    return json.loads(command("gh", "api", "--method", "GET", "repos/" + REPO + "/" + path))


def identity():
    env = os.environ
    require(env.get("GITHUB_REPOSITORY") == REPO and env.get("GITHUB_REF") == "refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and env.get("GITHUB_RUN_ATTEMPT") == "1"
            and env.get("CONFIRMATION") == "PUBLISH FITNESS TEST", "Exact first-attempt main TEST dispatch required")
    commit = env.get("GITHUB_SHA", "")
    require(re.fullmatch(r"[0-9a-f]{40}", commit) is not None, "Invalid source commit")
    require(command("git", "rev-parse", "HEAD").decode().strip() == commit, "Checkout mismatch")
    ids = [env.get(key, "") for key in ("GITHUB_RUN_ID", "SOURCE_CI_RUN_ID")]
    require(all(re.fullmatch(r"[1-9][0-9]{0,15}", x) and int(x) <= 9007199254740991 for x in ids), "Invalid run IDs")
    run, ci = map(int, ids)
    require(ci < run, "CI must precede publication")
    require(api("branches/main")["commit"]["sha"] == commit, "Source main changed")
    workflow = api("actions/workflows/01_ci.yml")
    evidence = api(f"actions/runs/{ci}")
    require(evidence["id"] == ci and evidence["workflow_id"] == workflow["id"]
            and workflow["path"] == evidence["path"] == CI_PATH
            and evidence["repository"]["id"] == evidence["head_repository"]["id"] == REPO_ID
            and evidence["head_branch"] == "main" and evidence["head_sha"] == commit
            and evidence["event"] in ("push", "workflow_dispatch")
            and evidence["run_attempt"] == 1 and evidence["status"] == "completed"
            and evidence["conclusion"] == "success", "Unsuccessful or mismatched main CI")
    return commit, run, ci


def inspected(ref, commit):
    image = json.loads(command("docker", "image", "inspect", ref))[0]
    labels = image["Config"]["Labels"]
    require(image["Os"] == "linux" and image["Architecture"] == "amd64"
            and labels["org.opencontainers.image.source"] == "https://github.com/" + REPO
            and labels["org.opencontainers.image.revision"] == commit
            and labels["org.imr.channel"] == "test"
            and re.fullmatch(r"sha256:[0-9a-f]{64}", image["Id"]), "Image identity mismatch")
    return image["Id"]


def publish_role(role, commit, run):
    local = f"fitness-ci-{role}:local"
    image_id = inspected(local, commit)
    # First-attempt run ID tags are retention handles, never deployment references.
    tag = f"{REGISTRY}:{role}-test-run-{run}"
    command("docker", "tag", local, tag)
    require(inspected(tag, commit) == image_id, "Local tag changed")
    output = command("docker", "push", tag).decode()
    digests = re.findall(r"(?m)^.*digest: (sha256:[0-9a-f]{64}) size: [0-9]+\s*$", output)
    require(len(digests) == 1, "Missing or ambiguous pushed digest")
    ref = REGISTRY + "@" + digests[0]
    manifest = json.loads(command("docker", "manifest", "inspect", ref))
    require(manifest.get("schemaVersion") == 2 and manifest.get("config", {}).get("digest") == image_id,
            "Remote manifest does not describe the tested image")
    command("docker", "pull", "--platform", "linux/amd64", ref)
    require(inspected(ref, commit) == image_id, "Remote image readback mismatch")
    print(f"{role}: {ref} ({image_id})", flush=True)
    return {"ref": ref, "image_id": image_id}


def main():
    require(len(sys.argv) == 2 and sys.argv[1] in ("preflight", "publish"), "Unknown publisher action")
    commit, run, ci = identity()
    if sys.argv[1] == "preflight":
        print(f"Verified main CI {ci} for {commit}")
        return
    token = os.environ.get("GH_TOKEN", "")
    require(bool(token), "Missing GitHub package token")
    command("docker", "login", "ghcr.io", "-u", os.environ["GITHUB_ACTOR"], "--password-stdin", input=token.encode())
    images = {role: publish_role(role, commit, run) for role in ("api", "nginx")}
    require(images["api"]["ref"] != images["nginx"]["ref"]
            and images["api"]["image_id"] != images["nginx"]["image_id"], "Distinct role images required")
    require(identity() == (commit, run, ci), "Source provenance changed")
    files = {path: hashlib.sha256(command("git", "show", f"{commit}:{path}")).hexdigest() for path in FILES}
    value = {"schema_version": 1, "kind": "fitness-test-release-v1", "project": "fitness",
             "source_repository": REPO, "source_commit": commit, "source_run_id": run,
             "source_ci_run_id": ci, "channel": "test", "version": "test",
             "platform": "linux/amd64", "images": images, "config_sha256": files}
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    require(0 < len(raw) <= LIMIT, "Manifest too large")
    path = Path(os.environ["RUNNER_TEMP"]) / "fitness-test-release.json"
    with path.open("xb") as file:
        file.write(raw)
    print("fitness-test-release-v1 SHA256:", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.SubprocessError, KeyError, ValueError, OSError):
        # No subprocess output or environment dump (may contain credentials).
        print("Fitness TEST publication rejected; inspect the failed stage and use a new dispatch", file=sys.stderr)
        raise SystemExit(1)
