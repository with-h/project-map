"""Build an allowlisted engine-only tree for Astra CLI or overlay updates."""
import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    'plugin.toml', 'requirements.txt', 'icon.png', 'LICENSE', 'README.md',
    'README.en.md', 'CHANGELOG.md', 'UPDATE-RU.txt', 'AGENTS.md', 'ATLAS-RU.md',
    'docs/GUIDE.md', 'docs/GUIDE.en.md', 'scripts/stage_release.py',
    'main.py', 'standalone.py', 'runtime_storage.py', 'map_compiler.py',
    'engineering.py', 'canvas_workspace.py', 'source_connector.py',
    'project_tools.py', 'agent_context.py', 'mcp_server.py', 'map-v2.schema.json',
    'ui/map.html', 'ui/workspace.js', 'ui/canvases.js', 'ui/explorer.js',
    'ui/layout-ui.js', 'ui/canvases.css', 'ui/explorer.css', 'ui/themes.css', 'ui/dock.css',
    'examples/example.json', 'examples/creative-example.json',
    'integrations/vscode/README.md', 'integrations/vscode/package.json',
    'integrations/vscode/extension.js', '.well-known/astra-plugin-owner',
)


def stage(destination):
    dest = Path(destination).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise ValueError('Release staging directory must be empty')
    for name in FILES:
        src = ROOT / name
        if not src.is_file() or src.is_symlink():
            raise ValueError('Missing or unsafe release input: ' + name)
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination')
    args = parser.parse_args()
    print(stage(args.destination))
