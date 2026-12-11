"""检查④（生产包一致性对账）测试。

基线：tests/fixtures/production 是当前 PCB2 经 4.1.126 无头会话重新导出的真实
生产包；对账时应如实得到 BOM/PnP 位号一致、焊盘点一致、孔位置一致（零发现）。
变异：在临时副本中改 BOM 删除一行、挪 PnP 一个氛围位置、加一个假位号；三者
都必须被检出。本文件不修改 fixture 原件。

运行：python -m pytest tests/ -q（需已安装 pytest），或用仓库纯 python runner
逐个调用 test_* 函数。
"""

import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check4 import check_production, DEFAULT_TOLERANCE_MM
from geotruth import cli


PRODUCTION = Path(__file__).parent / "fixtures" / "production"
PCB = Path(__file__).parent / "fixtures" / "pcb_wired" / "PCB2.epcb2"


def _pack_copy() -> Path:
    pack = Path(tempfile.mkdtemp(prefix="geotruth-check4-")) / "production"
    shutil.copytree(PRODUCTION, pack)
    return pack


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-16")


def _write_text(path: Path, text: str) -> None:
    path.write_bytes((text + "\r\n").encode("utf-16"))


def _mutate_bom_deleting(pack: Path, designator: str) -> None:
    path = pack / "BOM_cli-demo.csv"
    lines = _read_text(path).splitlines()
    new_lines = []
    removed = 0
    for line in lines:
        fields = line.split("\t")
        if len(fields) >= 4 and fields[3] == designator:
            removed += 1
            continue
        new_lines.append(line)
    assert removed == 1, f"应删除 {designator} 一行，实际 {removed}"
    _write_text(path, "\r\n".join(new_lines) + "\r\n")


def _mutate_pnp_position(pack: Path, designator: str, new_x: str) -> None:
    path = pack / "PickAndPlace_cli-demo.csv"
    text = _read_text(path)
    lines = text.splitlines()
    header = lines[0].split("\t")
    x_index = header.index("Mid X")
    hit = 0
    changed = False
    for index, line in enumerate(lines):
        if not line.lstrip().startswith(f'"{designator}"'):
            continue
        fields = line.split("\t")
        fields[x_index] = new_x
        lines[index] = "\t".join(fields)
        hit += 1
        changed = True
    assert hit == 1, f"{designator} 行数应为 1，实际 {hit}"
    assert changed
    _write_text(path, "\r\n".join(lines) + "\r\n")


def _mutate_pnp_add_fake(pack: Path, designator: str) -> None:
    path = pack / "PickAndPlace_cli-demo.csv"
    lines = _read_text(path).splitlines()
    header = lines[0].split("\t")
    row = [""] * len(header)
    row[0] = designator
    row[1] = "FAKE-0603"
    row[2] = "FAKE-FP"
    row[3] = "1.0mm"
    row[4] = "-5.828mm"
    lines.append("\t".join(row))
    _write_text(path, "\r\n".join(lines) + "\r\n")


def _kinds(result: dict) -> list[str]:
    return [finding["kind"] for finding in result["findings"]]


def test_baseline_reports_consistent_package():
    result = check_production(PRODUCTION, PCB)
    assert result["findings"] == [], result["findings"]
    assert result["summary"]["total_findings"] == 0
    assert result["top_layer"]["counts"]["pad_endpoints"] == 4
    assert result["source"]["pad_count"] == 4
    assert result["top_layer"]["counts"]["via_points"] == 1
    assert result["package"]["drill"]["holes"][0]["diameter_mm"] == 0.508


def test_deleting_bom_line_reports_missing_device():
    pack = _pack_copy()
    try:
        _mutate_bom_deleting(pack, "R1")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "BOM_DEVICE_MISSING"]
        assert any(f["detail"]["designator"] == "R1" for f in hits), result["findings"]
        assert all(f["kind"] != "BOM_DEVICE_EXTRA" for f in result["findings"])
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_small_pick_place_deviation_is_reported():
    pack = _pack_copy()
    try:
        _mutate_pnp_position(pack, "D1", "5.75mm")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "PICKPLACE_POSITION_DEVIATION"]
        assert hits, result["findings"]
        assert any(abs(f["detail"].get("deviation_mm", 0.0) - 0.5) < 0.01 for f in hits), hits
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_extra_pick_place_designator_is_reported():
    pack = _pack_copy()
    try:
        _mutate_pnp_add_fake(pack, "U99")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "PICKPLACE_DEVICE_EXTRA"]
        assert any(f["detail"]["designator"] == "U99" for f in hits), result["findings"]
        assert not any(f["kind"] == "PICKPLACE_DEVICE_MISSING" for f in result["findings"])
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_cli_check4_baseline_and_usage():
    result = cli.check4(str(PRODUCTION), str(PCB))
    assert result["findings"] == []
    assert result["tolerance_mm"] == DEFAULT_TOLERANCE_MM
    assert cli.main(["check4"]) == 2
    assert cli.main(["check4", str(PRODUCTION), str(PCB), "--tolerance", "abc"]) == 2
