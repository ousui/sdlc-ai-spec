"""Finite, reviewed upstream source locations; never infer renames or execute code."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable


SECTION_ENGINE_SOURCE = 'src/specify_cli/markdown_sections.py'
SECTION_ENGINE_RUNTIME = 'scripts/bash/markdown_sections.py'


def resolve_port_paths(upstream: Path, commands: Iterable[str], previous: dict) -> set[str]:
    """Discover the reviewed Bash profile and its standalone section helper."""
    paths = {'templates/commands/' + name + '.md' for name in commands}
    paths.add('LICENSE')
    paths.update('templates/' + path.name for path in (upstream / 'templates').glob('*.md'))
    paths.update('scripts/bash/' + path.name for path in (upstream / 'scripts/bash').glob('*.sh'))
    common = upstream / 'scripts/bash/common.sh'
    script = common.read_text(encoding='utf-8') if common.is_file() else ''
    if re.search(r'\bSPECKIT_SECTION_ENGINE\b', script):
        if 'SPECKIT_SECTION_ENGINE="$section_engine"' not in script:
            raise ValueError('Bash section engine binding changed; review upstream scope')
        engine = upstream / SECTION_ENGINE_SOURCE
        if not engine.is_file() or engine.resolve() != upstream.resolve() / SECTION_ENGINE_SOURCE:
            raise ValueError('Missing regular Bash section engine source: ' + SECTION_ENGINE_SOURCE)
        paths.add(SECTION_ENGINE_SOURCE)
    elif SECTION_ENGINE_SOURCE in previous:
        raise ValueError('Locked Bash section engine binding disappeared; review upstream scope')
    return paths


# These are source-provenance alternatives, not product/runtime path aliases.
WATCHED_RELOCATIONS = (
    ('src/specify_cli/commands/init.py', 'src/specify_cli/command_init.py'),
    ('src/specify_cli/events.py', 'src/specify_cli/events/__init__.py'),
)

# Reviewed dependencies of the reorganized init/event/integration producers.
# Presence adds evidence, not support for external adapters, events or CLI dispatch.
REVIEWED_DEPENDENCIES = (
    # Core init still resolves/materializes templates through these modules
    # when presets/extensions are empty; the directory name is not a scope gate.
    'src/specify_cli/__init__.py',
    'src/specify_cli/_agent_config.py',
    'src/specify_cli/_assets.py',
    'src/specify_cli/_utils.py',
    'src/specify_cli/extensions/__init__.py',
    'src/specify_cli/presets/__init__.py',
    'src/specify_cli/presets/_manager.py',
    'src/specify_cli/presets/_resolver.py',
    'src/specify_cli/presets/_registry.py',
    'src/specify_cli/presets/_manifest.py',
    'src/specify_cli/integrations/__init__.py',
    'src/specify_cli/integrations/_helpers.py',
    'src/specify_cli/integrations/_commands.py',
    'src/specify_cli/_file_policy.py',
    'src/specify_cli/file_helper.py',
    'src/specify_cli/_init_options.py',
    'src/specify_cli/integration_runtime.py',
    'src/specify_cli/integration_state.py',
    'src/specify_cli/integrations/_capture.py',
    'src/specify_cli/integrations/_file_changes.py',
    'src/specify_cli/integrations/_lifecycle.py',
    'src/specify_cli/integrations/_registration.py',
    'src/specify_cli/integrations/installer.py',
    'src/specify_cli/integrations/manifest.py',
)

# Imports on the core file-writing, constitution and empty-registry init paths.
# The import sites distinguish the older producers from an incomplete new tree.
REVIEWED_IMPORT_DEPENDENCIES = (
    ('src/specify_cli/file_helper.py', 'from specify_cli._file_handles import ',
     'src/specify_cli/_file_handles.py'),
    ('src/specify_cli/presets/_manager.py', 'from .._install_ignore import ',
     'src/specify_cli/_install_ignore.py'),
    ('src/specify_cli/extensions/__init__.py', 'from ._skill_resources import ',
     'src/specify_cli/extensions/_skill_resources.py'),
)


def _regular_watch_file(upstream: Path, name: str) -> Path:
    path = upstream / name
    if not path.is_file() or path.resolve() != upstream.resolve() / name:
        raise ValueError('Watched source missing or redirected; review upstream scope: ' + name)
    return path


def resolve_watch_paths(upstream: Path, previous: dict) -> tuple[str, ...]:
    """Keep every prior watch; resolve only the two approved, exclusive moves.

    Returned keys are actual upstream paths. candidate_lock records a relocation
    as a reviewed removal plus addition, even when the file bytes did not change.
    Newly present reviewed dependencies are added for the reorganized layout;
    once locked, their disappearance remains an error like any other watch.
    """
    paths = set()
    for name in previous:
        alternatives = next((group for group in WATCHED_RELOCATIONS if name in group), None)
        if alternatives is None:
            if not (upstream / name).is_file():
                raise ValueError('Watched source missing; review upstream scope: ' + name)
            paths.add(name)
            continue
        present = [path for path in alternatives if (upstream / path).is_file()]
        if len(present) != 1:
            raise ValueError('Expected exactly one reviewed watched source: '
                             + repr(alternatives) + '; found ' + repr(present))
        paths.add(present[0])
    if any(group[1] in paths for group in WATCHED_RELOCATIONS):
        paths.update(name for name in REVIEWED_DEPENDENCIES if (upstream / name).is_file())
        for owner, import_statement, dependency in REVIEWED_IMPORT_DEPENDENCIES:
            if owner not in paths:
                continue
            source = _regular_watch_file(upstream, owner)
            if (upstream / dependency).is_file() or any(
                line.lstrip().startswith(import_statement) for line in source.read_text(encoding='utf-8').splitlines()
            ):
                paths.add(dependency)
    for name in paths:
        _regular_watch_file(upstream, name)
    return tuple(sorted(paths))
