"""NovaCLI: Main CLI entry point.

Provides the top-level command group and global options for the
NovaCLI command-line toolkit. All subcommands are registered here.
"""

import click

from src.commands.init_cmd import InitCommand
from src.commands.build_cmd import BuildCommand
from src.commands.deploy_cmd import DeployCommand, DeployStrategy


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose output.")
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=False),
    default="~/.novacli/settings.yaml",
    help="Path to configuration file.",
)
@click.pass_context
def cli(ctx: click.Context, verbose: bool, config: str) -> None:
    """NovaCLI: Command-line toolkit for project scaffolding and deployment."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["config"] = config


@cli.command()
@click.argument("project_name")
@click.option("--template", "-t", default="default", help="Project template to use.")
@click.pass_context
def init(ctx: click.Context, project_name: str, template: str) -> None:
    """Initialize a new project with the given name."""
    cmd = InitCommand()
    cmd.run(project_name=project_name, template=template)


@cli.command()
@click.option("--target", "-t", default="development", help="Build target environment.")
@click.option("--optimize", is_flag=True, help="Enable build optimizations.")
@click.pass_context
def build(ctx: click.Context, target: str, optimize: bool) -> None:
    """Build the project for the specified target environment."""
    cmd = BuildCommand()
    cmd.run(target=target, optimize=optimize)


@cli.command()
@click.option("--target", "-t", required=True, help="Deployment target cluster.")
@click.option(
    "--strategy",
    "-s",
    type=click.Choice(["rolling", "blue_green", "canary"]),
    default="rolling",
    help="Deployment strategy.",
)
@click.pass_context
def deploy(ctx: click.Context, target: str, strategy: str) -> None:
    """Deploy the project to the target environment."""
    config_path = ctx.obj.get("config", "")
    cmd = DeployCommand(config={"config_path": config_path})
    cmd.run(target=target, strategy=DeployStrategy(strategy))


def main() -> None:
    """Main entry point for NovaCLI."""
    cli()
