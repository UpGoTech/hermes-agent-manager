import os
import sys
from importlib import metadata
from pathlib import Path
from typing import NoReturn

import typer

from hermes_agent_manager.agent_control import AgentControl
from hermes_agent_manager.agent_paths import frappe_agent_root
from hermes_agent_manager.display import (
    print_agent_info,
    print_agent_list,
    print_create_summary,
)
from hermes_agent_manager.docker_runner import IMAGE, DockerRunner
from hermes_agent_manager.errors import InstallError
from hermes_agent_manager.fm_site import frappe_manager_home
from hermes_agent_manager.installer import AgentInstaller
from hermes_agent_manager.progress import ConsoleProgress, Progress

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    context_settings={"help_option_names": ["-h", "--help"]},
)


def package_version() -> str:
    try:
        return metadata.version("hermes-agent-manager")
    except metadata.PackageNotFoundError:
        return "0.0.0+dev"


def _version_option(value: bool) -> None:
    if value:
        typer.echo(f"ham {package_version()}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool | None = typer.Option(
        None,
        "--version",
        "-V",
        help="Show version and exit.",
        callback=_version_option,
        is_eager=True,
    ),
) -> None:
    """Install and manage Hermes agents linked to Frappe Manager sites."""


_SITE_OPTION = typer.Option(
    None,
    "--site",
    help="FM site when the same agent name exists on more than one site",
)


def installer_factory(progress: Progress) -> AgentInstaller:
    home = frappe_manager_home()
    return AgentInstaller(
        DockerRunner(),
        frappe_agent_root(home),
        os.getuid(),
        os.getgid(),
        progress,
        fm_home=home,
        interactive=sys.stdin.isatty(),
    )


def controller_factory(progress: Progress) -> AgentControl:
    return AgentControl(DockerRunner(), frappe_agent_root(), progress)


_SEED_REF_OPTION = typer.Option(
    None,
    "--seed-ref",
    help="OpsAi seed ref: opsai-seed-v* tag, branch, sha, or latest",
)


@app.command()
def create(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = typer.Option(
        None,
        "--site",
        help="Frappe Manager site name (required when stdin is not a TTY)",
    ),
    user: str | None = typer.Option(
        None,
        "--user",
        "-u",
        help="Hermes dashboard / OpsAi username (prompted when omitted on a TTY)",
    ),
    seed_ref: str | None = _SEED_REF_OPTION,
    expose: bool = typer.Option(
        False,
        "--expose",
        help="Publish dashboard on 0.0.0.0 (all interfaces)",
    ),
) -> None:
    """Install an agent container linked to an FM site."""
    progress = ConsoleProgress()
    try:
        result = installer_factory(progress).install(
            agent_name,
            site,
            user,
            seed_ref=seed_ref,
            expose=expose,
        )
    except InstallError as error:
        _fail(progress, error)
    print_create_summary(
        result.agent,
        result.dashboard_user,
        result.dashboard_password,
        result.data_directory,
    )


@app.command("build-image")
def build_image() -> None:
    """Rebuild the ham workstation image from the packaged Dockerfile."""
    progress = ConsoleProgress()
    try:
        progress.run(
            f"Building {IMAGE}",
            lambda: DockerRunner().build_image(IMAGE, pull=True),
        )
    except InstallError as error:
        _fail(progress, error)
    progress.done(f"Built {IMAGE}.")


@app.command("list")
def list_agents() -> None:
    """List agents."""
    records = _call(lambda progress: controller_factory(progress).list_agents())
    print_agent_list(records)


@app.command()
def info(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
) -> None:
    """Show one agent."""
    record = _call(
        lambda progress: controller_factory(progress).describe(agent_name, site)
    )
    print_agent_info(record)


@app.command()
def update(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
    expose: bool | None = typer.Option(
        None,
        "--expose/--no-expose",
        help="Publish dashboard on 0.0.0.0 or bind to 127.0.0.1 only",
    ),
) -> None:
    """Change dashboard host publish (recreates the container when needed)."""
    if expose is None:
        ConsoleProgress().done_error(
            "Pass --expose or --no-expose, e.g. ham update <agent> --expose"
        )
        raise typer.Exit(code=1)
    record = _call(
        lambda progress: controller_factory(progress).update_expose(
            agent_name, expose, site
        )
    )
    state = "exposed" if record.dashboard_expose else "localhost-only"
    ConsoleProgress().done(f"Updated {record.container_name} ({state}).")


@app.command()
def start(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
) -> None:
    """Start an agent container."""
    agent = _call(lambda progress: controller_factory(progress).start(agent_name, site))
    ConsoleProgress().done(f"Started {agent.container_name}.")


@app.command()
def stop(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
) -> None:
    """Stop an agent container."""
    agent = _call(lambda progress: controller_factory(progress).stop(agent_name, site))
    ConsoleProgress().done(f"Stopped {agent.container_name}.")


@app.command()
def restart(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
) -> None:
    """Restart an agent container."""
    agent = _call(
        lambda progress: controller_factory(progress).restart(agent_name, site)
    )
    ConsoleProgress().done(f"Restarted {agent.container_name}.")


@app.command()
def shell(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
) -> None:
    """Open a shell in the agent container at /opt/data."""
    _call(lambda progress: controller_factory(progress).shell(agent_name, site))


@app.command()
def seed(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
    seed_ref: str | None = _SEED_REF_OPTION,
) -> None:
    """Install OpsAi SOUL and erpnext skill into an existing agent."""
    agent = _call(
        lambda progress: controller_factory(progress).seed(
            agent_name,
            site,
            seed_ref=seed_ref,
        )
    )
    ConsoleProgress().done(f"Seeded OpsAi files in {agent.container_name}.")


@app.command()
def delete(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
    yes: bool = typer.Option(False, "--yes", help="Delete without asking"),
) -> None:
    """Remove the container and delete the agent data."""
    label = f"{agent_name} on {site}" if site else agent_name
    if not yes and not typer.confirm(f"Delete {label}, its container, and its data?"):
        ConsoleProgress().done_error("Delete cancelled.")
        raise typer.Exit(code=1)
    agent = _call(lambda progress: controller_factory(progress).delete(agent_name, site))
    ConsoleProgress().done(f"Deleted {agent.profile_name}.")


@app.command()
def backup(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    site: str | None = _SITE_OPTION,
    output: Path | None = typer.Option(None, "--output", help="Archive path"),
) -> None:
    """Archive the agent data directory."""
    archive = _call(
        lambda progress: controller_factory(progress).backup(agent_name, output, site)
    )
    ConsoleProgress().done(f"Wrote {archive}.")


@app.command()
def restore(
    agent_name: str = typer.Argument(help="Hermes profile name"),
    archive: Path = typer.Argument(help="Archive path"),
    site: str | None = _SITE_OPTION,
) -> None:
    """Replace the agent data directory from an archive."""
    agent = _call(
        lambda progress: controller_factory(progress).restore(agent_name, archive, site)
    )
    ConsoleProgress().done(f"Restored {agent.profile_name}.")


def _call(action):
    progress = ConsoleProgress()
    try:
        return action(progress)
    except InstallError as error:
        _fail(progress, error)


def _fail(progress: ConsoleProgress, error: InstallError) -> NoReturn:
    progress.done_error(str(error))
    raise typer.Exit(code=1) from error


def build_app() -> typer.Typer:
    return app


def run() -> None:
    app()
