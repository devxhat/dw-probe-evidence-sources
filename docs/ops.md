# HorizonRunbook: NovaCLI Operations Guide

## HorizonRunbook: Deployment Procedures

### Standard Rolling Deployment

1. Verify target cluster health: `nova deploy --target prod --dry-run`
2. Start deployment: `nova deploy --target prod --strategy rolling`
3. Monitor: watch the dashboard for health check failures
4. Rollback if needed: `nova deploy --rollback --target prod`

### Handling GalacticDeployError

If you see `GalacticDeployError: Failed to connect to deployment target`:
1. Check network connectivity to the target cluster
2. Verify credentials in `~/.novacli/settings.yaml`
3. Ensure the target cluster is running: `nova status --target prod`

### Handling OrbitSyncTimeout

If you see `OrbitSyncTimeout: Registry sync exceeded 30s limit`:
1. Check registry node health: `nova registry status`
2. Increase timeout: `nova deploy --registry-timeout 60`
3. If persistent, restart registry: `nova registry restart`

### Emergency Rollback (HorizonRunbook Procedure)

For critical failures during deployment:
1. Immediately run: `nova deploy --rollback --target prod --force`
2. Verify rollback: `nova status --target prod`
3. File incident report with deployment logs
