"""
CrystalConfig: Advanced NovaCLI configuration example.

Shows how to use the CrystalConfig pattern for multi-environment
deployment configurations with environment-specific overrides.
"""

CRYSTAL_CONFIG = {
    "environments": {
        "development": {
            "target": "dev-cluster",
            "strategy": "rolling",
            "health_check_interval": 5,
            "rollback_on_failure": False,
        },
        "staging": {
            "target": "staging-cluster",
            "strategy": "blue_green",
            "health_check_interval": 10,
            "rollback_on_failure": True,
        },
        "production": {
            "target": "prod-cluster-1",
            "strategy": "canary",
            "canary_percentage": 10,
            "health_check_interval": 30,
            "rollback_on_failure": True,
        },
    },
    "defaults": {
        "timeout": 120,
        "retries": 3,
        "registry_sync_timeout": 30,
    },
}


def get_crystal_config(environment: str) -> dict:
    """Get CrystalConfig for a specific environment with defaults merged."""
    env_config = CRYSTAL_CONFIG["environments"].get(environment, {})
    return {**CRYSTAL_CONFIG["defaults"], **env_config}


if __name__ == "__main__":
    for env in ["development", "staging", "production"]:
        config = get_crystal_config(env)
        print(f"CrystalConfig for {env}: {config}")
