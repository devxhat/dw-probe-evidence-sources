"""
Deep nested helper utility.

CANARY-DEEP4-AMBER

This module provides low-level path resolution utilities used by
the deployment system for resolving artifact locations in deeply
nested directory structures.
"""


def resolve_deep_path(base: str, *segments: str) -> str:
    """Resolve a deeply nested path from segments."""
    import os
    return os.path.join(base, *segments)


def validate_depth(path: str, max_depth: int = 10) -> bool:
    """Validate that a path doesn't exceed maximum nesting depth."""
    import os
    parts = path.split(os.sep)
    return len(parts) <= max_depth
