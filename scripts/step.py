"""Deploy one lesson step at a time, and remember which one is deployed.

Run these from the project folder:

    python scripts/step.py status        Show the AWS account and the deployed step.
    python scripts/step.py deploy 001    Show the plan for step 001, ask, then create it.
    python scripts/step.py destroy       Find the deployed step, ask, then delete it.

deploy runs:   terraform init, plan, apply
destroy runs:  terraform init, plan -destroy, apply

Each Terraform command is printed before it runs, so you can learn it.

Safety rules:
    * Only one step can be deployed at a time.
    * Nothing changes in AWS until you type the step number.
    * A step can only be changed from the AWS account it was created in.
    * Only steps/ is used. foundation/ and production are never touched.

Needs Python, Terraform and the AWS CLI. The exit code is 0 if it worked and
1 if it stopped.
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

##################################################################################
# SETTINGS
##################################################################################

STEPS = Path(__file__).resolve().parent.parent / "steps"

# Must match the region and the Project tag in each step's main.tf.
REGION = "us-east-2"
PROJECT = "HomeTaxPilot"

# "terraform plan -detailed-exitcode" returns 0 for no changes and 2 for changes.
NO_CHANGES, HAS_CHANGES = 0, 2


class StepError(Exception):
    """A problem to explain in plain words, without a Python traceback."""


##################################################################################
# STEP FOLDERS AND STATE
##################################################################################


def step_number(step):
    """Return "001" for the folder 001-create-s3-bucket."""
    return step.name[:3]


def find_step(number, steps=STEPS):
    """Return the folder for a step number, or explain why it can't be used."""
    if not re.fullmatch(r"[0-9]{3}", number):
        raise StepError("Use the three digit step number, such as 001.")
    matches = [folder for folder in steps.glob(f"{number}-*") if folder.is_dir()]
    if len(matches) != 1:
        raise StepError(f"Expected one folder for step {number}, found {len(matches)}.")
    if not list((matches[0] / "infra").glob("*.tf")):
        raise StepError(f"Step {number} has no Terraform code to deploy.")
    return matches[0]


def read_state(step):
    """Return the resources in the step's state file, Terraform's record of what it made.

    A damaged file must stop us. Treating it as empty would hide real resources.
    """
    infra = step / "infra"

    # Terraform writes this file when it changed AWS but couldn't save its state.
    if (infra / "errored.tfstate").exists():
        raise StepError(
            f"Terraform couldn't save its record of {step.name}. In its infra folder, run "
            "terraform state push errored.tfstate, then delete errored.tfstate."
        )

    state = infra / "terraform.tfstate"
    if not state.exists():
        return []
    try:
        return json.loads(state.read_text(encoding="utf-8")).get("resources", [])
    except (ValueError, AttributeError) as error:
        raise StepError(f"Can't read {state}. Don't delete it. Fix it first.") from error


def created_resources(step):
    """Return names such as aws_s3_bucket.site for everything the step created."""
    # "managed" means Terraform created it. "data" means it only looked something up.
    return [f"{r['type']}.{r['name']}" for r in read_state(step) if r.get("mode") == "managed"]


def recorded_account(step):
    """Return the AWS account the step was created in, or None if it isn't recorded."""
    for resource in read_state(step):
        if resource.get("type") == "aws_caller_identity":
            for instance in resource.get("instances", []):
                return instance.get("attributes", {}).get("account_id")
    return None


def deployed_steps(steps=STEPS):
    """Return every step folder whose state file lists something it created."""
    folders = sorted(steps.glob("[0-9][0-9][0-9]-*"))
    return [folder for folder in folders if created_resources(folder)]


##################################################################################
# AWS (these only read, they never change anything)
##################################################################################


def ask_aws(*arguments):
    """Run an AWS CLI command and return its answer, or None if it failed."""
    program = shutil.which("aws")
    if program is None:
        raise StepError("The AWS CLI is not installed. See the README in step 000.")
    try:
        done = subprocess.run(
            [program, *arguments, "--region", REGION, "--output", "json"],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        return json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def signed_in_account():
    """Return the account number and user, such as ("123456789012", "user/name")."""
    identity = ask_aws("sts", "get-caller-identity")
    if not identity:
        raise StepError("Can't connect to AWS. Check your internet and sign-in. See the README in step 000.")
    return identity["Account"], identity["Arn"].split(":")[-1]


def steps_seen_in_aws():
    """Return the step numbers tagged on resources in AWS, or None if we can't ask."""
    answer = ask_aws(
        "resourcegroupstaggingapi", "get-resources",
        "--tag-filters", f"Key=Project,Values={PROJECT}", "Key=Step",
    )
    if answer is None:
        return None
    tags = [tag for found in answer["ResourceTagMappingList"] for tag in found["Tags"]]
    return sorted({tag["Value"] for tag in tags if tag["Key"] == "Step"})


def check_account(step):
    """Return the signed-in account, but stop if the step belongs to another one."""
    account, user = signed_in_account()
    owner = recorded_account(step) if created_resources(step) else None
    if owner and owner != account:
        raise StepError(
            f"{step.name} was created in AWS account {owner}, but you are signed in to "
            f"{account}. Switch accounts first."
        )
    return account, user


##################################################################################
# TERRAFORM
##################################################################################


def work_folder():
    """Return a short folder for Terraform's own files.

    Windows limits paths to 260 characters, and Terraform's file names are long.
    """
    base = os.environ.get("LOCALAPPDATA") or Path.home() / ".cache"
    return Path(base) / PROJECT


@contextmanager
def leave_ctrl_c_to_terraform():
    """Let Terraform handle Ctrl+C, so it can finish and save its state.

    Otherwise Python would kill Terraform, and resources could be left in AWS
    with no record of them.
    """
    previous = signal.signal(signal.SIGINT, lambda *_: None)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


def terraform(step, *arguments, allowed=(0,)):
    """Print and run one Terraform command in the step's infra folder.

    Returns the exit code. Any code that isn't in allowed is an error.
    """
    program = shutil.which("terraform")
    if program is None:
        raise StepError("Terraform is not installed. See step 000.")

    data = work_folder() / "steps" / step_number(step)
    cache = work_folder() / "providers"  # Shared, so each provider downloads once.
    data.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)

    settings = {**os.environ, "TF_DATA_DIR": str(data), "TF_PLUGIN_CACHE_DIR": str(cache)}
    # A workspace would keep the state somewhere this script doesn't look.
    settings.pop("TF_WORKSPACE", None)

    # list2cmdline adds quotes around paths with spaces, so the line can be copied.
    print(f"\n> {subprocess.list2cmdline(['terraform', *arguments])}", flush=True)
    with leave_ctrl_c_to_terraform():
        done = subprocess.run([program, *arguments], cwd=step / "infra", env=settings)
    if done.returncode not in allowed:
        raise StepError(
            f"terraform {arguments[0]} failed. Read the message above, then run status "
            "to see what exists."
        )
    return done.returncode


def confirm(question, expected):
    """Ask the person to type the step number. Anything else stops the script."""
    try:
        answer = input(f"\n{question}\nType {expected} to continue: ")
    except (EOFError, KeyboardInterrupt):  # No keyboard, or Ctrl+C.
        answer = ""
    if answer.strip() != expected:
        raise StepError("Stopped. Nothing was changed.")


def plan_and_apply(step, action, *plan_options):
    """Show the plan, ask, then apply exactly the plan that was shown.

    Returns True if it applied the plan, or False if there was nothing to change.
    """
    account, user = check_account(step)
    number = step_number(step)
    # The plan can contain private values, so keep it out of the project and delete it.
    plan = work_folder() / "steps" / f"{number}.tfplan"
    try:
        # readonly: use the exact provider version in .terraform.lock.hcl.
        terraform(step, "init", "-input=false", "-lockfile=readonly")
        result = terraform(
            step, "plan", "-input=false", "-detailed-exitcode", f"-out={plan}", *plan_options,
            allowed=(NO_CHANGES, HAS_CHANGES),
        )
        if result == NO_CHANGES:
            return False
        print(f"\nAWS account {account}, signed in as {user}, region {REGION}")
        confirm(f"{action} step {number} as shown in the plan above?", number)
        terraform(step, "apply", "-input=false", str(plan))
        return True
    finally:
        plan.unlink(missing_ok=True)


##################################################################################
# COMMANDS
##################################################################################


def status(steps=STEPS):
    """Compare what this computer has recorded with what AWS shows."""
    deployed = deployed_steps(steps)
    for step in deployed:
        print(f"Deployed: {step.name}")
        for name in created_resources(step):
            print(f"  {name}")
    if not deployed:
        print("No step is deployed from this computer.")

    account, user = signed_in_account()
    print(f"AWS account: {account} ({user})")
    for step in deployed:
        check_account(step)

    in_aws = steps_seen_in_aws()
    if in_aws is None:
        print("Couldn't list what is in AWS. The user may need permission to read tags.")
        return
    print(f"AWS shows: {', '.join(in_aws) or 'nothing'}")

    # Tags can take a few minutes to catch up, so these are hints and not errors.
    recorded = {step_number(step) for step in deployed}
    only_aws = sorted(set(in_aws) - recorded)
    only_here = sorted(recorded - set(in_aws))
    if only_aws:
        print(
            f"In AWS but not recorded here: {', '.join(only_aws)}. If you just destroyed it, "
            "check again in a few minutes."
        )
    if only_here:
        print(
            f"Recorded here but not seen in AWS: {', '.join(only_here)}. If you just deployed it, "
            "check again in a few minutes. If it was deleted on the AWS website, run destroy "
            "to correct the record."
        )


def deploy(number, steps=STEPS):
    """Create one step, or update it if it is already deployed."""
    step = find_step(number, steps)
    others = [folder.name for folder in deployed_steps(steps) if folder != step]
    if others:
        raise StepError(f"{', '.join(others)} is still deployed. Run destroy first.")
    if plan_and_apply(step, "Deploy"):
        print(f"\nStep {number} is deployed.")
    else:
        print(f"\nStep {number} already matches the code. Nothing to do.")


def destroy(steps=STEPS):
    """Delete whichever step is deployed, then check that nothing is left."""
    deployed = deployed_steps(steps)
    if not deployed:
        print("No step is deployed from this computer. Nothing to destroy.")
        return
    for step in deployed:
        plan_and_apply(step, "Permanently destroy", "-destroy")
        left = created_resources(step)
        if left:
            raise StepError(f"Still recorded: {', '.join(left)}. Run destroy again.")
        print(f"\nStep {step_number(step)} is destroyed.")


##################################################################################
# COMMAND LINE
##################################################################################


def main(arguments=None):
    """Read the command, run it, and return the exit code."""
    parser = argparse.ArgumentParser(description="Deploy one lesson step at a time.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="show the AWS account and the deployed step")
    commands.add_parser("deploy", help="deploy one step").add_argument("number", help="such as 001")
    commands.add_parser("destroy", help="delete the deployed step")
    options = parser.parse_args(arguments)

    try:
        if options.command == "status":
            status()
        elif options.command == "deploy":
            deploy(options.number)
        else:
            destroy()
    except StepError as error:
        print(f"\n{error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped. Run status to see what exists.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
