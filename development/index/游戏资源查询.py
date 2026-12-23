"""Launch the current game-resource catalog from the five-source index directory."""

from pathlib import Path
import runpy


if __name__ == "__main__":
    workspace = Path(__file__).resolve().parents[2]
    catalog = workspace / "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/游戏资源库"
    runpy.run_path(str(catalog / "asset_library.py"), run_name="__main__")
