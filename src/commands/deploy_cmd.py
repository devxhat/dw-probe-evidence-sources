# CANARY-DEPLOY-LINE1-TOPAZ
"""
DeployCommand: Handles deployment to various target environments.

Supports multiple deployment strategies including rolling updates,
blue-green deployments, and canary releases.
"""

import time
import hashlib
from dataclasses import dataclass, field
from typing import Any
from enum import Enum


class DeployStrategy(Enum):
    ROLLING = "rolling"
    BLUE_GREEN = "blue_green"
    CANARY = "canary"


class GalacticDeployError(Exception):
    """Raised when deployment fails to connect to the target environment.

    This typically indicates network issues, invalid credentials, or
    the target environment being unavailable.
    """
    def __init__(self, target: str, reason: str):
        self.target = target
        self.reason = reason
        super().__init__(f"GalacticDeployError: Failed to connect to deployment target '{target}': {reason}")


class OrbitSyncTimeout(Exception):
    """Raised when registry synchronization exceeds the timeout limit.

    The deployment registry must synchronize state across all nodes
    before proceeding. This error means sync took longer than allowed.
    """
    def __init__(self, registry: str, elapsed_seconds: float, limit_seconds: float = 30.0):
        self.registry = registry
        self.elapsed = elapsed_seconds
        self.limit = limit_seconds
        super().__init__(f"OrbitSyncTimeout: Registry sync for '{registry}' exceeded {limit_seconds}s limit (took {elapsed_seconds:.1f}s)")


@dataclass
class DeploymentTarget:
    """Represents a deployment target cluster."""
    name: str
    url: str
    auth_method: str = "token"
    healthy: bool = True
    current_version: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class DeployArtifact:
    """Represents a deployable artifact with checksum verification."""
    name: str
    version: str
    path: str
    checksum: str = ""
    size_bytes: int = 0
    build_timestamp: float = 0.0

    def compute_checksum(self) -> str:
        """Compute SHA-256 checksum of the artifact contents."""
        hasher = hashlib.sha256()
        hasher.update(f"{self.name}:{self.version}:{self.path}".encode())
        self.checksum = hasher.hexdigest()
        return self.checksum


@dataclass
class DeploymentResult:
    """Result of a completed deployment operation."""
    target: str
    strategy: DeployStrategy
    version: str
    success: bool
    duration_seconds: float
    health_check_passed: bool
    rollback_performed: bool = False
    error_message: str = ""


class DeployCommand:
    """Handles deployment to various target environments.

    Manages the full deployment lifecycle including target connection,
    registry synchronization, artifact upload, health checking, and
    rollback on failure.

    Attributes:
        config: Deployment configuration dictionary.
        timeout: Maximum deployment duration in seconds.
        retries: Number of retry attempts for transient failures.
        registry_url: URL of the deployment registry.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        """Initialize DeployCommand with configuration.

        Args:
            config: Dictionary containing deployment settings including
                registry URL, timeout, retry count, and auth credentials.
        """
        self.config = config
        self.timeout: int = config.get("timeout", 120)
        self.retries: int = config.get("retries", 3)
        self.registry_url: str = config.get("registry", "http://localhost:8080")
        self._deployment_log: list[str] = []
        self._active_targets: dict[str, DeploymentTarget] = {}
        self._previous_versions: dict[str, str] = {}

    def run(self, target: str, strategy: DeployStrategy) -> DeploymentResult:
        """Execute deployment to the specified target.

        Performs the full deployment lifecycle: connect to target, sync
        registry, upload artifacts, execute strategy, and health check.

        Args:
            target: Name of the deployment target cluster.
            strategy: Deployment strategy to use.

        Returns:
            DeploymentResult with deployment outcome details.

        Raises:
            GalacticDeployError: If connection to target fails.
            OrbitSyncTimeout: If registry sync exceeds timeout.
        """
        start_time = time.monotonic()
        self._log(f"Starting {strategy.value} deployment to {target}")

        # Phase 1: Connect to target
        target_info = self._connect_target(target)
        self._active_targets[target] = target_info
        self._previous_versions[target] = target_info.current_version

        # Phase 2: Sync registry
        self._sync_registry(self.registry_url)

        # Phase 3: Prepare artifacts
        artifact = self._prepare_artifact(target)

        # Phase 4: Execute deployment strategy
        success = False
        try:
            if strategy == DeployStrategy.ROLLING:
                success = self._rolling_deploy(target, artifact)
            elif strategy == DeployStrategy.BLUE_GREEN:
                success = self._blue_green_deploy(target, artifact)
            elif strategy == DeployStrategy.CANARY:
                canary_pct = self.config.get("canary_percentage", 10)
                success = self._canary_deploy(target, artifact, canary_pct)
        except Exception as exc:
            self._log(f"Deployment failed: {exc}")
            self._rollback(target, self._previous_versions.get(target, ""))
            elapsed = time.monotonic() - start_time
            return DeploymentResult(
                target=target,
                strategy=strategy,
                version=artifact.version,
                success=False,
                duration_seconds=elapsed,
                health_check_passed=False,
                rollback_performed=True,
                error_message=str(exc),
            )

        # Phase 5: Health check
        health_ok = self._health_check(target)
        if not health_ok and success:
            self._log("Health check failed after deployment, initiating rollback")
            self._rollback(target, self._previous_versions.get(target, ""))
            elapsed = time.monotonic() - start_time
            return DeploymentResult(
                target=target,
                strategy=strategy,
                version=artifact.version,
                success=False,
                duration_seconds=elapsed,
                health_check_passed=False,
                rollback_performed=True,
                error_message="Post-deployment health check failed",
            )

        elapsed = time.monotonic() - start_time
        self._log(f"Deployment completed in {elapsed:.1f}s")
        return DeploymentResult(
            target=target,
            strategy=strategy,
            version=artifact.version,
            success=success,
            duration_seconds=elapsed,
            health_check_passed=health_ok,
        )

    def _connect_target(self, target: str) -> DeploymentTarget:
        """Establish connection to the deployment target.

        Validates the target exists, checks credentials, and verifies
        the target cluster is reachable and healthy.

        Args:
            target: Name of the deployment target.

        Returns:
            DeploymentTarget with connection information.

        Raises:
            GalacticDeployError: If connection cannot be established.
        """
        self._log(f"Connecting to target: {target}")
        known_targets = self.config.get("targets", {})

        if target not in known_targets and not target.startswith(("dev-", "staging-", "prod-")):
            raise GalacticDeployError(target, "Unknown target and does not match naming convention")

        target_config = known_targets.get(target, {})
        target_url = target_config.get("url", f"https://{target}.cluster.internal")
        auth_method = target_config.get("auth", "token")

        # Simulate connection validation
        if "invalid" in target or "offline" in target:
            raise GalacticDeployError(target, "Target cluster is unreachable")

        return DeploymentTarget(
            name=target,
            url=target_url,
            auth_method=auth_method,
            healthy=True,
            current_version=target_config.get("current_version", "0.0.0"),
        )

    def _sync_registry(self, registry: str) -> None:
        """Synchronize the deployment registry across all nodes.

        Ensures all registry nodes have consistent state before
        proceeding with deployment.

        Args:
            registry: Registry identifier or URL to synchronize.

        Raises:
            OrbitSyncTimeout: If synchronization exceeds the configured timeout.
        """
        self._log(f"Synchronizing registry: {registry}")
        sync_timeout = self.config.get("registry_sync_timeout", 30.0)
        start = time.monotonic()

        # Simulate registry sync with configurable behavior
        simulated_delay = self.config.get("_simulated_sync_delay", 0.0)
        if simulated_delay > sync_timeout:
            raise OrbitSyncTimeout(registry, simulated_delay, sync_timeout)

        elapsed = time.monotonic() - start
        if elapsed > sync_timeout:
            raise OrbitSyncTimeout(registry, elapsed, sync_timeout)

        self._log(f"Registry sync completed in {elapsed:.2f}s")

    def _prepare_artifact(self, target: str) -> DeployArtifact:
        """Prepare the deployment artifact for the target.

        Builds or retrieves the artifact, computes its checksum,
        and validates it before deployment.

        Args:
            target: Target environment for artifact preparation.

        Returns:
            DeployArtifact ready for deployment.
        """
        version = self.config.get("version", "1.0.0")
        artifact = DeployArtifact(
            name=f"nova-{target}",
            version=version,
            path=f"dist/{target}/bundle.tar.gz",
            build_timestamp=time.time(),
        )
        artifact.compute_checksum()
        self._log(f"Artifact prepared: {artifact.name}@{artifact.version} ({artifact.checksum[:12]})")
        return artifact

    def _rolling_deploy(self, target: str, artifact: DeployArtifact) -> bool:
        """Execute a rolling deployment strategy.

        Updates instances one at a time, waiting for each to become
        healthy before proceeding to the next.

        Args:
            target: Deployment target name.
            artifact: Artifact to deploy.

        Returns:
            True if all instances were updated successfully.
        """
        self._log(f"Starting rolling deploy to {target}")
        instance_count = self.config.get("instance_count", 3)
        batch_size = self.config.get("batch_size", 1)

        for batch_start in range(0, instance_count, batch_size):
            batch_end = min(batch_start + batch_size, instance_count)
            batch_instances = list(range(batch_start, batch_end))
            self._log(f"Updating instances {batch_instances}")

            for instance_id in batch_instances:
                self._deploy_to_instance(target, instance_id, artifact)

            # Verify batch health before continuing
            if not self._verify_batch_health(target, batch_instances):
                self._log(f"Batch {batch_instances} failed health check")
                return False

        self._log("Rolling deploy completed successfully")
        return True

# CANARY-DEPLOY-MID-RUBY
# --- Deployment verification and monitoring section ---

    def _blue_green_deploy(self, target: str, artifact: DeployArtifact) -> bool:
        """Execute a blue-green deployment strategy.

        Deploys to the inactive environment, verifies health, then
        switches traffic from the active to the newly deployed environment.

        Args:
            target: Deployment target name.
            artifact: Artifact to deploy.

        Returns:
            True if the switch was successful.
        """
        self._log(f"Starting blue-green deploy to {target}")
        active_env = self._get_active_environment(target)
        inactive_env = "blue" if active_env == "green" else "green"

        self._log(f"Deploying to inactive environment: {inactive_env}")
        self._deploy_to_environment(target, inactive_env, artifact)

        if not self._health_check_environment(target, inactive_env):
            self._log(f"Health check failed for {inactive_env} environment")
            return False

        self._log(f"Switching traffic from {active_env} to {inactive_env}")
        self._switch_traffic(target, from_env=active_env, to_env=inactive_env)
        self._log("Blue-green deploy completed successfully")
        return True

    def _canary_deploy(
        self, target: str, artifact: DeployArtifact, percentage: int
    ) -> bool:
        """Execute a canary deployment strategy.

        Deploys to a small percentage of instances first, monitors
        for errors, then gradually increases to full deployment.

        Args:
            target: Deployment target name.
            artifact: Artifact to deploy.
            percentage: Initial canary traffic percentage (1-100).

        Returns:
            True if the canary was promoted to full deployment.
        """
        self._log(f"Starting canary deploy to {target} at {percentage}%")

        # Phase 1: Deploy canary instances
        canary_instances = self._select_canary_instances(target, percentage)
        for instance_id in canary_instances:
            self._deploy_to_instance(target, instance_id, artifact)

        # Phase 2: Monitor canary health
        monitor_duration = self.config.get("canary_monitor_duration", 60)
        if not self._monitor_canary(target, canary_instances, monitor_duration):
            self._log("Canary monitoring detected issues, aborting promotion")
            return False

        # Phase 3: Promote to full deployment
        self._log("Canary healthy, promoting to full deployment")
        return self._promote_canary(target, artifact)

    def _health_check(self, target: str) -> bool:
        """Perform post-deployment health check on the target.

        Sends health probe requests to all instances and verifies
        response codes and latency are within acceptable bounds.

        Args:
            target: Deployment target to check.

        Returns:
            True if all health checks pass.
        """
        self._log(f"Running health check on {target}")
        target_info = self._active_targets.get(target)
        if target_info is None:
            self._log(f"No active target info for {target}")
            return False

        check_interval = self.config.get("health_check_interval", 5)
        max_attempts = self.config.get("health_check_attempts", 3)

        for attempt in range(1, max_attempts + 1):
            self._log(f"Health check attempt {attempt}/{max_attempts}")
            if self._probe_target_health(target):
                self._log("Health check passed")
                return True

        self._log("Health check failed after all attempts")
        return False

    def _rollback(self, target: str, previous_version: str) -> None:
        """Rollback deployment to the previous version.

        Restores the target to its previous state by redeploying
        the prior version artifact.

        Args:
            target: Deployment target to rollback.
            previous_version: Version string to rollback to.
        """
        self._log(f"Rolling back {target} to version {previous_version}")
        rollback_artifact = DeployArtifact(
            name=f"nova-{target}",
            version=previous_version,
            path=f"dist/{target}/bundle-{previous_version}.tar.gz",
        )
        rollback_artifact.compute_checksum()

        instance_count = self.config.get("instance_count", 3)
        for instance_id in range(instance_count):
            self._deploy_to_instance(target, instance_id, rollback_artifact)

        self._log(f"Rollback to {previous_version} completed")

    def _deploy_to_instance(
        self, target: str, instance_id: int, artifact: DeployArtifact
    ) -> None:
        """Deploy artifact to a specific instance.

        Args:
            target: Deployment target name.
            instance_id: Instance identifier within the target.
            artifact: Artifact to deploy.
        """
        self._log(f"Deploying {artifact.version} to {target}/instance-{instance_id}")

    def _verify_batch_health(self, target: str, instance_ids: list[int]) -> bool:
        """Verify health of a batch of instances after deployment.

        Args:
            target: Deployment target name.
            instance_ids: List of instance IDs to check.

        Returns:
            True if all instances in the batch are healthy.
        """
        for instance_id in instance_ids:
            self._log(f"Checking health of {target}/instance-{instance_id}")
        return True

    def _get_active_environment(self, target: str) -> str:
        """Get the currently active environment for blue-green deployments.

        Args:
            target: Deployment target name.

        Returns:
            Either 'blue' or 'green'.
        """
        return self.config.get("active_environment", "blue")

    def _deploy_to_environment(
        self, target: str, environment: str, artifact: DeployArtifact
    ) -> None:
        """Deploy artifact to a named environment.

        Args:
            target: Deployment target name.
            environment: Environment name (blue or green).
            artifact: Artifact to deploy.
        """
        self._log(f"Deploying {artifact.version} to {target}/{environment}")

    def _health_check_environment(self, target: str, environment: str) -> bool:
        """Health check a specific environment.

        Args:
            target: Deployment target name.
            environment: Environment name to check.

        Returns:
            True if the environment is healthy.
        """
        self._log(f"Health checking {target}/{environment}")
        return True

    def _switch_traffic(self, target: str, from_env: str, to_env: str) -> None:
        """Switch traffic between environments.

        Args:
            target: Deployment target name.
            from_env: Source environment.
            to_env: Destination environment.
        """
        self._log(f"Switching traffic on {target}: {from_env} -> {to_env}")

    def _select_canary_instances(self, target: str, percentage: int) -> list[int]:
        """Select instances for canary deployment.

        Args:
            target: Deployment target name.
            percentage: Percentage of instances to include.

        Returns:
            List of instance IDs selected for canary.
        """
        instance_count = self.config.get("instance_count", 3)
        canary_count = max(1, instance_count * percentage // 100)
        return list(range(canary_count))

    def _monitor_canary(
        self, target: str, instances: list[int], duration: int
    ) -> bool:
        """Monitor canary instances for the specified duration.

        Args:
            target: Deployment target name.
            instances: Canary instance IDs.
            duration: Monitoring duration in seconds.

        Returns:
            True if canary instances remain healthy.
        """
        self._log(f"Monitoring {len(instances)} canary instances for {duration}s")
        return True

    def _promote_canary(self, target: str, artifact: DeployArtifact) -> bool:
        """Promote canary deployment to all instances.

        Args:
            target: Deployment target name.
            artifact: Artifact to deploy to remaining instances.

        Returns:
            True if promotion succeeded.
        """
        self._log(f"Promoting canary to full deployment on {target}")
        return True

    def _probe_target_health(self, target: str) -> bool:
        """Send health probe to the target.

        Args:
            target: Deployment target name.

        Returns:
            True if probe response is healthy.
        """
        return True

    def _log(self, message: str) -> None:
        """Append a message to the deployment log.

        Args:
            message: Log message to record.
        """
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{timestamp}] {message}"
        self._deployment_log.append(entry)


class DeploymentMonitor:
    """Monitors deployment health and performance metrics.

    Provides continuous monitoring of deployed services, checking
    response times, error rates, and resource utilization.
    """

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        """Initialize the deployment monitor.

        Args:
            config: Optional monitoring configuration.
        """
        self.config = config or {}
        self._alerts: list[dict[str, Any]] = []
        self._metrics_buffer: list[dict[str, float]] = []
        self._watchers: dict[str, bool] = {}

    def watch(self, target: str, duration: int = 300) -> dict[str, Any]:
        """Watch a deployment target for the specified duration.

        Continuously monitors the target, collecting metrics and
        checking for anomalies.

        Args:
            target: Deployment target to monitor.
            duration: Monitoring duration in seconds.

        Returns:
            Summary of monitoring results including metrics and alerts.
        """
        self._watchers[target] = True
        metrics_collected = 0
        alerts_triggered = 0

        check_interval = self.config.get("check_interval", 10)
        iterations = duration // check_interval

        for i in range(iterations):
            if not self._watchers.get(target, False):
                break
            metrics = self.check_metrics(target)
            self._metrics_buffer.append(metrics)
            metrics_collected += 1

            if metrics.get("error_rate", 0) > 0.05:
                self.alert_on_failure(target)
                alerts_triggered += 1

        return {
            "target": target,
            "duration": duration,
            "metrics_collected": metrics_collected,
            "alerts_triggered": alerts_triggered,
            "final_status": "healthy" if alerts_triggered == 0 else "degraded",
        }

    def check_metrics(self, target: str) -> dict[str, float]:
        """Collect current metrics from the deployment target.

        Args:
            target: Deployment target to query.

        Returns:
            Dictionary of metric name to value pairs.
        """
        return {
            "response_time_ms": 45.2,
            "error_rate": 0.001,
            "cpu_utilization": 0.35,
            "memory_utilization": 0.62,
            "requests_per_second": 1250.0,
            "active_connections": 847,
        }

    def alert_on_failure(self, target: str) -> None:
        """Trigger an alert for a deployment failure.

        Args:
            target: Deployment target that failed.
        """
        alert = {
            "target": target,
            "timestamp": time.time(),
            "severity": "critical",
            "message": f"Deployment health degraded on {target}",
        }
        self._alerts.append(alert)

    def stop_watching(self, target: str) -> None:
        """Stop monitoring a specific target.

        Args:
            target: Target to stop monitoring.
        """
        self._watchers[target] = False

    def get_alerts(self) -> list[dict[str, Any]]:
        """Return all triggered alerts.

        Returns:
            List of alert dictionaries.
        """
        return list(self._alerts)


class ArtifactManager:
    """Manages build artifacts for deployment.

    Handles artifact creation, upload, storage, and integrity
    verification through checksum validation.
    """

    def __init__(self, storage_path: str = "dist") -> None:
        """Initialize the artifact manager.

        Args:
            storage_path: Base path for artifact storage.
        """
        self.storage_path = storage_path
        self._artifacts: dict[str, DeployArtifact] = {}

    def build_artifact(self, source: str, version: str = "1.0.0") -> DeployArtifact:
        """Build a deployment artifact from source.

        Args:
            source: Source directory or file to build from.
            version: Version string for the artifact.

        Returns:
            Built DeployArtifact with computed checksum.
        """
        artifact = DeployArtifact(
            name=source,
            version=version,
            path=f"{self.storage_path}/{source}-{version}.tar.gz",
            size_bytes=1024 * 1024,
            build_timestamp=time.time(),
        )
        artifact.compute_checksum()
        self._artifacts[f"{source}:{version}"] = artifact
        return artifact

    def upload(self, artifact: DeployArtifact, target: str) -> bool:
        """Upload an artifact to the deployment target.

        Args:
            artifact: Artifact to upload.
            target: Target to upload to.

        Returns:
            True if upload succeeded.
        """
        if not artifact.checksum:
            artifact.compute_checksum()
        return True

    def verify_checksum(self, artifact: DeployArtifact) -> bool:
        """Verify the integrity of an artifact using its checksum.

        Args:
            artifact: Artifact to verify.

        Returns:
            True if checksum matches.
        """
        expected = artifact.checksum
        actual = artifact.compute_checksum()
        return expected == actual

    def get_artifact(self, name: str, version: str) -> DeployArtifact | None:
        """Retrieve a stored artifact by name and version.

        Args:
            name: Artifact name.
            version: Artifact version.

        Returns:
            The artifact if found, None otherwise.
        """
        return self._artifacts.get(f"{name}:{version}")

    def list_artifacts(self) -> list[DeployArtifact]:
        """List all stored artifacts.

        Returns:
            List of all managed artifacts.
        """
        return list(self._artifacts.values())


class RegistryClient:
    """Client for interacting with the deployment registry.

    Manages state synchronization across registry nodes and provides
    methods for querying and updating deployment state.
    """

    def __init__(self, url: str = "http://localhost:8080") -> None:
        """Initialize the registry client.

        Args:
            url: Registry server URL.
        """
        self.url = url
        self._state: dict[str, Any] = {"version": 1, "nodes": [], "deployments": []}
        self._connected: bool = False

    def sync(self, nodes: list[str]) -> bool:
        """Synchronize state across the specified registry nodes.

        Args:
            nodes: List of node identifiers to synchronize.

        Returns:
            True if all nodes synchronized successfully.
        """
        self._state["nodes"] = nodes
        self._connected = True
        return True

    def get_state(self) -> dict[str, Any]:
        """Get the current registry state.

        Returns:
            Dictionary containing the full registry state.
        """
        return dict(self._state)

    def update_state(self, state: dict[str, Any]) -> bool:
        """Update the registry state.

        Args:
            state: New state to apply to the registry.

        Returns:
            True if the state was updated successfully.
        """
        self._state.update(state)
        self._state["version"] = self._state.get("version", 0) + 1
        return True

    def register_deployment(self, target: str, version: str, strategy: str) -> str:
        """Register a new deployment in the registry.

        Args:
            target: Deployment target name.
            version: Version being deployed.
            strategy: Deployment strategy used.

        Returns:
            Deployment ID string.
        """
        deployment_id = hashlib.sha256(
            f"{target}:{version}:{time.time()}".encode()
        ).hexdigest()[:16]
        self._state["deployments"].append({
            "id": deployment_id,
            "target": target,
            "version": version,
            "strategy": strategy,
            "status": "registered",
        })
        return deployment_id

    def get_deployment(self, deployment_id: str) -> dict[str, Any] | None:
        """Retrieve a deployment record by ID.

        Args:
            deployment_id: The deployment identifier.

        Returns:
            Deployment record dictionary, or None if not found.
        """
        for dep in self._state.get("deployments", []):
            if dep.get("id") == deployment_id:
                return dep
        return None

    def is_connected(self) -> bool:
        """Check if the client is connected to the registry.

        Returns:
            True if connected.
        """
        return self._connected


# CANARY-DEPLOY-END-JADE
