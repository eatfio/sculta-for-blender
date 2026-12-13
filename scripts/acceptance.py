"""Run the cloud acceptance suite using preinstalled tools and an isolated Blender profile."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parents[1]


def run(report, *args):
    with (report / "run.log").open("a", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        )
        for line in process.stdout:
            log.write(line)
            print(line, end="", flush=True)
        if process.wait():
            raise SystemExit(process.returncode)


def main():
    blender = os.environ["BLENDER_BIN"]
    engine = Path(os.environ["SCULTA_ENGINE"]).resolve(strict=True)
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    report = Path(tempfile.mkdtemp(prefix="acceptance-", dir=artifacts))
    print(f"Evidence: {report}", flush=True)
    run(report, "-m", "ruff", "check", ".")
    run(report, "-m", "pytest", "-q", "--junitxml", report / "pytest.xml")
    suite = ET.parse(report / "pytest.xml").getroot().find("testsuite")
    if int(suite.get("skipped")) or not int(suite.get("tests")):
        raise SystemExit("Full acceptance requires all tests, including the real engine")
    manifest = tomllib.loads((ROOT / "sculta_blender/blender_manifest.toml").read_text(encoding="utf-8"))
    archive = report / f"sculta-for-blender-v{manifest['version']}.zip"
    run(report, "scripts/build_extension.py", "--blender", blender, "--output", report)
    run(report, "scripts/run_blender_tests.py", "--blender", blender, "--engine", engine,
        "--zip", archive, "--benchmark", "--evidence", report)
    if os.environ.get("SCULTA_WINDOW") == "1":
        run(report, "scripts/run_blender_tests.py", "--blender", blender, "--engine", engine,
            "--zip", archive, "--window", "--evidence", report)
        if not (report / "window.txt").exists() or not (report / "window.png").is_file():
            raise SystemExit("Blender event loop check failed")
    log = (report / "run.log").read_text(encoding="utf-8")
    if "SCULTA HEADLESS PASSED" not in log:
        raise SystemExit("Missing Blender completion marker")
    geometry = json.loads((report / "geometry.json").read_text())
    benchmark = json.loads((report / "benchmark.json").read_text())
    encoding = tiktoken.get_encoding("o200k_base")
    tokens = {}
    for name in ("plate.sculta", "plate.py"):
        source = (ROOT / "tests/blender" / name).read_text(encoding="utf-8")
        tokens[name] = len(encoding.encode(source))
    (report / "tokens.json").write_text(json.dumps({
        "encoding": encoding.name, "source_only": tokens, "api_usage": None,
    }, indent=2), encoding="utf-8")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    lines = [
        "## Sculta 云端验收通过", "",
        f"提交基线 `{commit}` · Blender {geometry['blender']} · Sculta {geometry['engine']}",
        f"\n通过 {suite.get('tests')} 项 pytest 测试及中文插件安装、建模、导出和重开测试。",
        "\n底板宽度从 450 调至 600 毫米，定位销边界和两个零件标识通过检查。",
        "\n| 样例 | 零件数 | 重建中位数（毫秒） |", "| --- | ---: | ---: |",
    ]
    for kind, row in benchmark.items():
        lines.append(f"| {kind} | {row['objects']} | {row['total_ms']} |")
    lines.extend([
        "", f"固定样例代码 Token（o200k_base）为 Sculta-Pipe {tokens['plate.sculta']}，"
        f"Blender Python {tokens['plate.py']}。未调用 AI，未测量整轮对话成本。",
        "", "下载产物查看插件 ZIP、五张预览图、plate.blend、几何数据、测试日志和校验和。",
    ])
    if (report / "window.txt").exists():
        lines.append("\n中文窗口测试通过。Blender 自动调度重建，实测宽度从 1000 变为 1250 毫米。")
    summary = "\n".join(lines) + "\n"
    (report / "report.md").write_text(summary, encoding="utf-8")
    checksums = []
    for path in sorted(report.iterdir()):
        checksums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")
    (report / "SHA256SUMS").write_text("\n".join(checksums) + "\n", encoding="utf-8")
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            output.write(summary)


if __name__ == "__main__":
    main()
