"""Fast checks for actual CLI and workflow integration failures."""

from pathlib import Path

import pytest
import yaml

from packages.data.pipeline import build

ROOT = Path(__file__).resolve().parents[1]


def test_public_synthetic_backend_reaches_generator(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[Path] = []

    def stop_after_dispatch(directory: Path) -> None:
        called.append(directory)
        raise RuntimeError("source dispatch observed")

    monkeypatch.setattr("packages.data.pipeline.generate", stop_after_dispatch)
    with pytest.raises(RuntimeError, match="source dispatch observed"):
        build(tmp_path, backend="synthetic")
    assert called == [tmp_path / "data/generated"]


def test_browser_ci_installs_chromium_then_runs_built_site() -> None:
    workflow = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    commands = [step["run"] for step in workflow["jobs"]["web"]["steps"] if "run" in step]
    build_index = next(index for index, command in enumerate(commands) if "npm run build" in command)
    install_index = commands.index("npx playwright install --with-deps chromium")
    browser_index = commands.index("npm run test:browser")
    assert build_index < install_index < browser_index
