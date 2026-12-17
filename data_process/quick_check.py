import json
from collections import Counter
from pathlib import Path

FILE_PATH = Path("gazetalk_202612171711_f1.json")

with FILE_PATH.open("r", encoding="utf-8") as f:
    data = json.load(f)

print("=== 1. 顶层字段 & 数量核对 ===")
print("Top-level keys:", list(data.keys()))
meta_counts = data.get("meta", {}).get("counts", {})
print("meta.counts:", meta_counts)

# 兼容 camelCase 和 snake_case 命名
gaze = data.get("gaze_stream") or data.get("gazeStream") or []
head = data.get("head_stream") or data.get("headStream") or []
markers = data.get("markers") or []
dwell = data.get("dwell_event_stream") or []

print(f"实际长度 -> markers: {len(markers)}, gaze: {len(gaze)}, head: {len(head)}, dwell: {len(dwell)}")

def inspect_stream(name, stream, ts_key="t"):
    print(f"\n=== 2. {name} 检查 ===")
    if not stream:
        print("为空！")
        return
    print("首帧:", stream[0])
    print("末帧:", stream[-1])
    ts = [row[ts_key] for row in stream if isinstance(row, dict) and ts_key in row]
    if len(ts) < 2:
        print(f"有效时间戳不足 (找到 {len(ts)} 条)")
        return
    diffs = [ts[i] - ts[i - 1] for i in range(1, len(ts))]
    max_gap = max(diffs)
    max_gap_idx = diffs.index(max_gap)
    sorted_diffs = sorted(diffs)
    median_dt = sorted_diffs[len(sorted_diffs) // 2]
    neg_count = sum(1 for d in diffs if d < 0)
    print(f"时间范围: {ts[0]:.1f} ~ {ts[-1]:.1f} ms (跨度 {(ts[-1]-ts[0])/1000:.2f} s)")
    print(f"中位间隔: {median_dt:.2f} ms (≈ {1000/median_dt:.1f} Hz)" if median_dt > 0 else "中位间隔为 0")
    print(f"最大断档: {max_gap:.1f} ms (发生在 index {max_gap_idx}: {ts[max_gap_idx]:.1f} -> {ts[max_gap_idx+1]:.1f} ms)")
    if neg_count:
        print(f"警告: 发现 {neg_count} 处时间戳倒退!")

inspect_stream("gaze_stream", gaze)
inspect_stream("head_stream", head)

print("\n=== 3. dwellEvents (按键注视/点击) 检查 ===")
if not dwell:
    print("未找到 dwellEvents，请检查顶层字段名。")
else:
    print(f"共 {len(dwell)} 条")
    all_keys = set()
    for ev in dwell:
        if isinstance(ev, dict):
            all_keys.update(ev.keys())
    print("包含字段:", sorted(all_keys))
    print("前 3 条示例:")
    for ev in dwell[:3]:
        print(" ", ev)
    # 检查是否有按键类型统计
    for k in ("event", "type", "eventType", "action", "kind"):
        if k in all_keys:
            print(f"按 '{k}' 分布:", dict(Counter(ev.get(k) for ev in dwell if isinstance(ev, dict))))

print("\n=== 4. markers 类型分布 ===")
if markers:
    type_counts = Counter(m.get("stage") for m in markers if isinstance(m, dict))
    print(dict(type_counts))
    print("首条 marker:", markers[0])
    print("末条 marker:", markers[-1])