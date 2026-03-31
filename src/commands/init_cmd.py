"""NovaCLI init command: Initialize a new project.

Creates a new project directory with the specified template structure,
including configuration files, source directories, and test scaffolding.
"""

import os
from pathlib import Path


class NovaInitError(Exception):
    """Raised when project initialization fails."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"NovaInitError: {reason}")


class InitCommand:
    """Handles project initialization with template support.

    Creates a new project directory structure based on the selected
    template, including default configuration and placeholder files.
    """

    TEMPLATES: dict[str, list[str]] = {
        "default": ["src", "tests", "docs", "config"],
        "microservice": ["src", "tests", "config", "deploy", "scripts"],
        "library": ["src", "tests", "docs", "examples"],
    }

    def run(self, project_name: str, template: str = "default") -> Path:
        """Initialize a new project.

        Args:
            project_name: Name of the project to create.
            template: Template to use for project structure.

        Returns:
            Path to the created project directory.

        Raises:
            NovaInitError: If the project directory already exists or
                the template is unknown.
        """
        self._validate_project_name(project_name)
        project_path = Path.cwd() / project_name

        if project_path.exists():
            raise NovaInitError("Project directory already exists")

        if template not in self.TEMPLATES:
            raise NovaInitError(f"Unknown template: {template}")

        directories = self.TEMPLATES[template]
        project_path.mkdir(parents=True)

        for directory in directories:
            (project_path / directory).mkdir(parents=True, exist_ok=True)
            init_file = project_path / directory / "__init__.py"
            if directory in ("src", "tests"):
                init_file.touch()

        self._write_config(project_path, project_name, template)
        return project_path

    def _validate_project_name(self, name: str) -> None:
        """Validate that the project name is acceptable."""
        if not name or not name.replace("-", "").replace("_", "").isalnum():
            raise NovaInitError(f"Invalid project name: {name}")

    def _write_config(self, path: Path, name: str, template: str) -> None:
        """Write default configuration file for the new project."""
        config_content = f"# NovaCLI project: {name}\ntemplate: {template}\n"
        config_dir = path / "config"
        config_dir.mkdir(exist_ok=True)
        (config_dir / "nova.yaml").write_text(config_content)
