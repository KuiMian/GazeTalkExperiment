import json
import csv
import os
import math
import statistics
from datetime import datetime

def _safe_mean(vals):
    return round(statistics.mean(vals), 4) if vals else None

def _safe_std(vals):
    return round(statistics.pstdev(vals), 4) if len(vals) >= 2 else None

def extract_deep_saccade_metrics(saccade_probe, s_metrics):
    """
    保留前端汇总指标，并深入 saccadeProbe.rawSamples 逐跳分割重构底层眼跳动力学特征：
    - saccade_raw_peak_vel: 重算真实峰值速度 (screen_diag / sec)
    - saccade_peak_vel_std: 各次跳跃峰值速度标准差
    - saccade_vel_skewness: 速度波形偏度 (减速拖尾效应)
    - saccade_duration_ms: 平均眼跳持续时间
    - saccade_post_fix_std: 落点后凝视稳固度抖动
    - saccade_blink_loss_rate: 探针期间眨眼/信号丢失帧占比
    - saccade_raw_latency_ms / std: 基于速度阈值重算的潜伏期均值与标准差
    """
    res = {
        # 原有前端字段
        "saccade_valid_trials":    s_metrics.get("valid_trials"),
        "saccade_latency_ms":      s_metrics.get("latency_ms"),
        "saccade_norm_peak_vel":   s_metrics.get("norm_peak_vel"),
        "saccade_mean_vel":        s_metrics.get("mean_vel"),
        "saccade_gain":            s_metrics.get("gain"),
        "saccade_corrective_rate": s_metrics.get("corrective_rate"),
        # 拓展底层字段
        "saccade_latency_std":     None,
        "saccade_main_seq_ratio":  None,
        "saccade_raw_peak_vel":    None,
        "saccade_peak_vel_std":    None,
        "saccade_vel_skewness":    None,
        "saccade_duration_ms":     None,
        "saccade_post_fix_std":    None,
        "saccade_blink_loss_rate": None,
    }

    pk = s_metrics.get("norm_peak_vel")
    gn = s_metrics.get("gain")
    if isinstance(pk, (int, float)) and isinstance(gn, (int, float)) and gn > 0.1:
        res["saccade_main_seq_ratio"] = round(pk / gn, 4)

    if not saccade_probe:
        return res

    raw_samples = saccade_probe.get("rawSamples") or []
    if not raw_samples:
        return res

    # 1. 计算眨眼/丢失帧率
    total_frames = len(raw_samples)
    null_frames = sum(1 for s in raw_samples if s.get("gaze_x") is None or s.get("gaze_y") is None)
    if total_frames > 0:
        res["saccade_blink_loss_rate"] = round(null_frames / total_frames, 4)

    valid = [s for s in raw_samples if s.get("gaze_x") is not None and s.get("t_ms") is not None]
    if len(valid) < 15:
        return res

    w = valid[0].get("screen_w", 1920)
    h = valid[0].get("screen_h", 1080)
    diag = math.hypot(w, h)

    # 2. 检测目标跳变时刻 (target jump events)
    jumps = []
    for i in range(1, len(valid)):
        dx_t = (valid[i].get("target_x", 0) - valid[i - 1].get("target_x", 0)) * w / diag
        dy_t = (valid[i].get("target_y", 0) - valid[i - 1].get("target_y", 0)) * h / diag
        jump_dist = math.hypot(dx_t, dy_t)
        if jump_dist > 0.08:  # 目标发生显著跳变
            jumps.append((i, valid[i]["t_ms"], valid[i]["target_x"], valid[i]["target_y"], jump_dist))

    latencies = []
    peak_vels = []
    durations = []
    skew_ratios = []
    post_fix_jitters = []

    for j_idx, (start_i, t_jump, tx, ty, jump_dist) in enumerate(jumps):
        end_i = jumps[j_idx + 1][0] if j_idx + 1 < len(jumps) else len(valid)
        seg = valid[start_i:end_i]
        if len(seg) < 5:
            continue

        # 计算逐帧速度 (screen_diag / sec)
        vels = []
        for k in range(1, len(seg)):
            dt = (seg[k]["t_ms"] - seg[k - 1]["t_ms"]) / 1000.0
            if dt <= 0:
                vels.append(0.0)
                continue
            gx_diff = (seg[k]["gaze_x"] - seg[k - 1]["gaze_x"]) * w / diag
            gy_diff = ((seg[k].get("gaze_y") or 0.5) - (seg[k - 1].get("gaze_y") or 0.5)) * h / diag
            vels.append(math.hypot(gx_diff, gy_diff) / dt)

        # 寻找眼跳启动点（速度首次超过 0.45 diag/s 且在跳变后 80~650ms 内）
        onset_k = None
        for k, v in enumerate(vels):
            lat = seg[k + 1]["t_ms"] - t_jump
            if 80 <= lat <= 650 and v > 0.45:
                onset_k = k
                latencies.append(lat)
                break

        if onset_k is not None:
            # 截取主扫视窗口（启动后 150ms 内）
            sac_vels = []
            sac_times = []
            t_onset = seg[onset_k]["t_ms"]
            for k in range(onset_k, len(vels)):
                if seg[k + 1]["t_ms"] - t_onset > 160:
                    break
                if vels[k] > 0.25:
                    sac_vels.append(vels[k])
                    sac_times.append(seg[k + 1]["t_ms"])

            if len(sac_vels) >= 2:
                pk_v = max(sac_vels)
                pk_idx = sac_vels.index(pk_v)
                peak_vels.append(pk_v)
                dur = max(16.0, sac_times[-1] - t_onset)
                durations.append(dur)
                # 波形偏度代理：减速时间占比（总持续时间中达峰后的时间比例，越疲劳拖尾越长）
                t_to_peak = max(8.0, sac_times[pk_idx] - t_onset)
                skew_ratios.append(round((dur - t_to_peak) / dur, 4))

            # 落点后凝视抖动（跳变后 400ms ~ 750ms 稳态窗）
            post_pts = [
                p for p in seg
                if 400 <= (p["t_ms"] - t_jump) <= 750
            ]
            if len(post_pts) >= 4:
                px_std = statistics.pstdev([p["gaze_x"] * w / diag for p in post_pts])
                py_std = statistics.pstdev([(p.get("gaze_y") or 0.5) * h / diag for p in post_pts])
                post_fix_jitters.append(math.hypot(px_std, py_std))

    res["saccade_latency_std"] = _safe_std(latencies)
    res["saccade_raw_peak_vel"] = _safe_mean(peak_vels)
    res["saccade_peak_vel_std"] = _safe_std(peak_vels)
    res["saccade_duration_ms"] = _safe_mean(durations)
    res["saccade_vel_skewness"] = _safe_mean(skew_ratios)
    res["saccade_post_fix_std"] = _safe_mean(post_fix_jitters)

    return res


def extract_deep_pursuit_metrics(pursuit_probe, p_metrics):
    """
    保留原有平滑追踪特征，并深入 rawSamples 提取多维度时域、频域与眼睑漂移特征：
    - pursuit_velocity_gain: 100ms 滑窗速度增益
    - pursuit_rmse_x / pursuit_std_y / pursuit_detrended_rmse: 空间与眼睑漂移指标
    - pursuit_velocity_cv: 速度变异系数
    - pursuit_lag_frame_ratio: 滞后帧占比
    - pursuit_jerk_rms: 追踪急动度 (加速度变化率 RMS，量化微观锯齿震颤)
    - pursuit_zero_crossing_hz: 追踪误差过零震荡频率
    - pursuit_blink_loss_rate: 追踪期眨眼/信号丢失占比
    - pursuit_y_drift_slope: 追踪过程中垂直眼位线性下垂斜率
    """
    ext = {
        "pursuit_direction":       p_metrics.get("direction"),
        "pursuit_steady_sec":      p_metrics.get("steady_window_sec"),
        "pursuit_rmse_error":      p_metrics.get("rmse_error"),
        "pursuit_spatial_lag":     p_metrics.get("spatial_lag"),
        "pursuit_velocity_gain":   None,
        "pursuit_catchup_count":   p_metrics.get("catchup_saccade_count"),
        "pursuit_catchup_hz":      p_metrics.get("catchup_rate_hz"),
        # 拓展指标
        "pursuit_rmse_x":          None,
        "pursuit_std_y":           None,
        "pursuit_detrended_rmse":  None,
        "pursuit_velocity_cv":     None,
        "pursuit_lag_frame_ratio": None,
        "pursuit_jerk_rms":        None,
        "pursuit_zero_crossing_hz":None,
        "pursuit_blink_loss_rate": None,
        "pursuit_y_drift_slope":   None,
    }

    raw_samples = (pursuit_probe or {}).get("rawSamples") or []
    if raw_samples:
        null_cnt = sum(1 for s in raw_samples if s.get("gaze_x") is None or s.get("gaze_y") is None)
        ext["pursuit_blink_loss_rate"] = round(null_cnt / len(raw_samples), 4)

    if not raw_samples:
        raw_val = p_metrics.get("velocity_gain")
        if isinstance(raw_val, (int, float)) and not math.isnan(raw_val):
            ext["pursuit_velocity_gain"] = raw_val
        return ext

    non_null = [s for s in raw_samples if s.get("gaze_x") is not None and s.get("t_ms") is not None]
    if len(non_null) < 15:
        raw_val = p_metrics.get("velocity_gain")
        if isinstance(raw_val, (int, float)) and not math.isnan(raw_val):
            ext["pursuit_velocity_gain"] = raw_val
        return ext

    t0 = non_null[0]["t_ms"]
    total_dur = non_null[-1]["t_ms"] - t0
    valid = [s for s in non_null if 400 <= (s["t_ms"] - t0) <= (total_dur - 300)]
    if len(valid) < 10:
        return ext

    w = valid[0].get("screen_w", 1920)
    h = valid[0].get("screen_h", 1080)
    diag = math.hypot(w, h)
    direction = 1 if valid[-1]["target_x"] >= valid[0]["target_x"] else -1

    err_x_list = []
    err_y_list = []
    times_sec = []
    lag_frames = 0

    for s in valid:
        dx_norm = (s["gaze_x"] - s["target_x"]) * w / diag
        dy_norm = ((s.get("gaze_y") or 0.5) - (s.get("target_y") or 0.5)) * h / diag
        err_x_list.append(dx_norm)
        err_y_list.append(dy_norm)
        times_sec.append((s["t_ms"] - valid[0]["t_ms"]) / 1000.0)
        if direction * (s["target_x"] - s["gaze_x"]) > 0:
            lag_frames += 1

    ext["pursuit_rmse_x"] = round(math.sqrt(sum(e * e for e in err_x_list) / len(err_x_list)), 4)
    ext["pursuit_std_y"] = round(statistics.pstdev(err_y_list), 4)
    ext["pursuit_detrended_rmse"] = round(statistics.pstdev(err_x_list), 4)
    ext["pursuit_lag_frame_ratio"] = round(lag_frames / len(valid), 4)

    # 垂直眼位随时间线性漂移斜率（正值代表追踪过程中眼位逐渐下沉）
    if len(times_sec) >= 5:
        t_mean = statistics.mean(times_sec)
        y_mean = statistics.mean(err_y_list)
        denom = sum((t - t_mean) ** 2 for t in times_sec)
        if denom > 1e-6:
            slope = sum((t - t_mean) * (y - y_mean) for t, y in zip(times_sec, err_y_list)) / denom
            ext["pursuit_y_drift_slope"] = round(slope, 5)

    # 去均值水平误差的过零率 (Zero-Crossing Rate, Hz)
    mean_ex = statistics.mean(err_x_list)
    detrended_ex = [e - mean_ex for e in err_x_list]
    zero_crossings = sum(
        1 for i in range(1, len(detrended_ex))
        if (detrended_ex[i - 1] < 0 <= detrended_ex[i]) or (detrended_ex[i - 1] > 0 >= detrended_ex[i])
    )
    window_dur_sec = max(0.5, times_sec[-1] - times_sec[0])
    ext["pursuit_zero_crossing_hz"] = round(zero_crossings / window_dur_sec, 4)

    # ~100ms 滑动窗口速度、加速度与急动度 (Jerk)
    step = 6
    gains = []
    g_vels = []
    vel_times = []
    for i in range(step, len(valid)):
        dt = (valid[i]["t_ms"] - valid[i - step]["t_ms"]) / 1000.0
        if dt <= 0:
            continue
        t_vel_x = abs((valid[i]["target_x"] - valid[i - step]["target_x"]) * w) / diag / dt
        g_vel_x = direction * ((valid[i]["gaze_x"] - valid[i - step]["gaze_x"]) * w) / diag / dt
        g_vels.append(g_vel_x)
        vel_times.append(valid[i]["t_ms"] / 1000.0)
        if t_vel_x > 0.03 and (0.05 <= g_vel_x / t_vel_x <= 3.0):
            gains.append(g_vel_x / t_vel_x)

    if gains:
        gains.sort()
        mid = len(gains) // 2
        med = gains[mid] if len(gains) % 2 else (gains[mid - 1] + gains[mid]) / 2.0
        ext["pursuit_velocity_gain"] = round(med, 3)
    else:
        t_dx = abs(valid[-1]["target_x"] - valid[0]["target_x"])
        g_dx = direction * (valid[-1]["gaze_x"] - valid[0]["gaze_x"])
        if t_dx > 0.03:
            ext["pursuit_velocity_gain"] = round(g_dx / t_dx, 3)

    if ext["pursuit_velocity_gain"] is None:
        raw_val = p_metrics.get("velocity_gain")
        if isinstance(raw_val, (int, float)) and not math.isnan(raw_val):
            ext["pursuit_velocity_gain"] = raw_val

    pos_vels = [v for v in g_vels if v > 0]
    if len(pos_vels) >= 5 and statistics.mean(pos_vels) > 0:
        ext["pursuit_velocity_cv"] = round(statistics.pstdev(pos_vels) / statistics.mean(pos_vels), 4)

    # 计算加速度与急动度 RMS (Jerk)
    if len(g_vels) >= 5:
        accs = []
        acc_times = []
        for i in range(1, len(g_vels)):
            dt = vel_times[i] - vel_times[i - 1]
            if dt > 0:
                accs.append((g_vels[i] - g_vels[i - 1]) / dt)
                acc_times.append(vel_times[i])
        jerks = []
        for i in range(1, len(accs)):
            dt = acc_times[i] - acc_times[i - 1]
            if dt > 0:
                jerks.append((accs[i] - accs[i - 1]) / dt)
        if jerks:
            ext["pursuit_jerk_rms"] = round(math.sqrt(sum(j * j for j in jerks) / len(jerks)), 4)

    return ext


def extract_gazetalk_to_csv(json_path, csv_path="extracted_fatigue_metrics_full.csv", start_id=None, include_start=True):
    """
    全量特征提取管线（30+ 维底层生理、动力学与频域特征）。
    """
    if not os.path.exists(json_path):
        print(f"[错误] 找不到文件: {json_path}")
        return

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    sessions = data if isinstance(data, list) else data.get("sessions", [])
    if not sessions:
        print("[错误] 未找到 sessions 列表。")
        return

    skipped_before_id = 0
    if start_id is not None:
        start_idx = next((i for i, s in enumerate(sessions) if str(s.get("id")) == str(start_id)), None)
        if start_idx is None:
            print(f"[错误] 在 JSON 中未找到指定的 start_id: {start_id}")
            return
        cut_idx = start_idx if include_start else start_idx + 1
        skipped_before_id = cut_idx
        sessions = sessions[cut_idx:]

    rows = []
    skipped_mock = 0

    for s in sessions:
        saccade_probe = s.get("saccadeProbe")
        pursuit_probe = s.get("pursuitProbe")
        fatigue_score = s.get("fatigue")

        if not saccade_probe and not pursuit_probe:
            skipped_mock += 1
            continue

        s_metrics = (saccade_probe or {}).get("metrics") or {}
        p_metrics = (pursuit_probe or {}).get("metrics") or {}
        if not s_metrics and not p_metrics:
            skipped_mock += 1
            continue

        s_all = extract_deep_saccade_metrics(saccade_probe, s_metrics)
        p_all = extract_deep_pursuit_metrics(pursuit_probe, p_metrics)

        raw_date = s.get("date", "")
        hour_of_day = None
        if raw_date:
            try:
                dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                hour_of_day = round(dt.hour + dt.minute / 60.0, 2)
            except Exception:
                pass

        # 跨探针综合指标
        b_rates = [r for r in [s_all["saccade_blink_loss_rate"], p_all["pursuit_blink_loss_rate"]] if r is not None]
        total_blink_rate = round(statistics.mean(b_rates), 4) if b_rates else None

        # 复合神经-眼睑疲劳指数（结合潜伏期与垂直漂移）
        lat = s_all["saccade_latency_ms"]
        std_y = p_all["pursuit_std_y"]
        composite_idx = None
        if isinstance(lat, (int, float)) and isinstance(std_y, (int, float)):
            composite_idx = round((lat / 200.0) * (1.0 + std_y * 10.0), 4)

        row = {
            "session_id":              s.get("id"),
            "date":                    raw_date,
            "hour_of_day":             hour_of_day,
            "topic":                   s.get("topic"),
            "fatigue_score":           fatigue_score,
            "total_blink_loss_rate":   total_blink_rate,
            "composite_fatigue_index": composite_idx,
        }
        row.update(s_all)
        row.update(p_all)
        rows.append(row)

    if not rows:
        print(f"未提取到有效数据（跳过前置 {skipped_before_id} 条，过滤无效 {skipped_mock} 条）。")
        return

    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"全量底层特征提取完成！共导出 {len(rows)} 条记录（含 {len(rows[0])} 列） -> {csv_path}")

if __name__ == "__main__":
    INPUT_JSON = "gazetalk_data_2026-11-23.json"
    OUTPUT_CSV = "extracted_fatigue_metrics.csv"
    START_ID = "1795277130341"
    INCLUDE_START = True

    extract_gazetalk_to_csv(INPUT_JSON, OUTPUT_CSV, start_id=START_ID, include_start=INCLUDE_START)