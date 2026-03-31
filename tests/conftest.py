"""
TitaniumFixture: Shared test fixtures for NovaCLI test suite.

TitaniumFixture provides pre-configured deployment targets, mock registries,
and artifact builders for consistent test environments.
"""
import pytest


@pytest.fixture
def titanium_deploy_config():
    """TitaniumFixture: Standard deployment configuration for tests."""
    return {
        "target": "test-cluster",
        "strategy": "rolling",
        "timeout": 10,
        "registry": "test-registry",
        "health_check_interval": 1,
    }


@pytest.fixture
def titanium_mock_registry():
    """TitaniumFixture: Mock registry that always succeeds sync."""
    class MockRegistry:
        def sync(self, nodes):
            return True
        def get_state(self):
            return {"synced": True, "nodes": 3}
    return MockRegistry()


@pytest.fixture
def titanium_artifact():
    """TitaniumFixture: Pre-built test artifact."""
    return {
        "name": "test-service",
        "version": "1.0.0-test",
        "checksum": "abc123",
        "size_bytes": 1024,
    }
