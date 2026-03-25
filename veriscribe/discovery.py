"""File discovery for SystemVerilog source files based on glob patterns."""

from __future__ import annotations

from pathlib import Path

from veriscribe.config import InputConfig
from veriscribe.utils.logger import get_logger

_log = get_logger(__name__)


class FileDiscovery:
    """Discovers SystemVerilog source files based on config glob patterns.

    Attributes:
        config: The ``InputConfig`` controlling source patterns and exclusions.
        base_dir: The root directory from which relative globs are resolved.
    """

    def __init__(self, config: InputConfig, base_dir: Path | None = None) -> None:
        """Initialise the file discovery engine.

        Args:
            config: Input configuration containing source/exclude patterns.
            base_dir: Root directory for glob resolution. Defaults to the
                current working directory.
        """
        self.config = config
        self.base_dir = (base_dir or Path.cwd()).resolve()

    def discover(self) -> list[Path]:
        """Find all matching source files.

        Steps:
            1. Expand each glob pattern in ``config.sources``.
            2. Remove files matching ``config.exclude`` patterns.
            3. Deduplicate.
            4. Sort alphabetically for deterministic output.
            5. Warn on patterns that match zero files.

        Returns:
            A sorted, deduplicated list of absolute ``Path`` objects.
        """
        matched: set[Path] = set()

        for pattern in self.config.sources:
            hits = list(self.base_dir.glob(pattern))
            file_hits = [h.resolve() for h in hits if h.is_file()]
            if not file_hits:
                _log.warning("Source pattern %r matched zero files.", pattern)
            matched.update(file_hits)

        excluded: set[Path] = set()
        for pattern in self.config.exclude:
            hits = list(self.base_dir.glob(pattern))
            exc = [h.resolve() for h in hits if h.is_file()]
            if not exc:
                _log.warning("Exclude pattern %r matched zero files.", pattern)
            excluded.update(exc)

        result = sorted(matched - excluded)

        _log.info(
            "Discovered %d source file(s) (%d excluded).",
            len(result),
            len(matched & excluded),
        )
        return result
