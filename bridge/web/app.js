(() => {
  "use strict";

  let latestPayload = null;
  let sseSource = null;
  let jogTimers = { up: null, down: null };
  let isDraggingScale = false;

  const $ = (id) => document.getElementById(id);

  async function postJson(url, body) {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        console.warn("API error:", url, err);
      }
    } catch (err) {
      console.warn("Network error:", url, err);
    }
  }

  // ------------------------------------------------------------------
  // Button & Switch Bindings
  // ------------------------------------------------------------------
  document.querySelectorAll("[data-call-kind]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const kind = btn.getAttribute("data-call-kind");
      const floor = parseInt(btn.getAttribute("data-floor"), 10);
      postJson("/api/cmd/call", { kind, floor, duration_ms: 220 });
    });
  });

  // Door Open / Close: support both click pulse and press-and-hold
  function bindMomentaryHold(el, cmdName) {
    let held = false;
    let downAt = 0;
    const startHold = (e) => {
      e.preventDefault();
      held = true;
      downAt = performance.now();
      el.classList.add("held");
      postJson("/api/cmd/toggle", { name: cmdName, value: true });
    };
    const endHold = () => {
      if (!held) return;
      held = false;
      el.classList.remove("held");
      const elapsed = performance.now() - downAt;
      const delay = elapsed < 180 ? 180 - elapsed : 0;
      setTimeout(() => postJson("/api/cmd/toggle", { name: cmdName, value: false }), delay);
    };
    el.addEventListener("pointerdown", startHold);
    el.addEventListener("pointerup", endHold);
    el.addEventListener("pointercancel", endHold);
    el.addEventListener("pointerleave", endHold);
    window.addEventListener("blur", endHold);
  }

  bindMomentaryHold($("btnDoorOpen"), "door_open_btn");
  bindMomentaryHold($("btnDoorClose"), "door_close_btn");

  // Dead-man Inspection Jog (keepalive every 350ms while held; instant release on blur/up/leave)
  function bindJog(el, direction) {
    let active = false;
    const stopJog = () => {
      if (!active) return;
      active = false;
      el.classList.remove("held");
      if (jogTimers[direction]) {
        clearInterval(jogTimers[direction]);
        jogTimers[direction] = null;
      }
      postJson("/api/cmd/jog", { direction, active: false });
    };
    const startJog = (e) => {
      if (el.disabled) return;
      e.preventDefault();
      if (active) return;
      active = true;
      el.classList.add("held");
      postJson("/api/cmd/jog", { direction, active: true });
      jogTimers[direction] = setInterval(() => {
        if (active) postJson("/api/cmd/jog", { direction, active: true });
      }, 350);
    };
    el.addEventListener("pointerdown", startJog);
    el.addEventListener("pointerup", stopJog);
    el.addEventListener("pointercancel", stopJog);
    el.addEventListener("pointerleave", stopJog);
    window.addEventListener("blur", stopJog);
  }

  bindJog($("btnJogUp"), "up");
  bindJog($("btnJogDown"), "down");

  // Latching Toggles
  function currentCmd(field) {
    return Boolean(latestPayload && latestPayload.data && latestPayload.data.cmd[field]);
  }

  $("btnInspectMode").addEventListener("click", () => {
    postJson("/api/cmd/toggle", { name: "inspection_mode", value: !currentCmd("inspection_mode") });
  });

  $("btnFireRecall").addEventListener("click", () => {
    postJson("/api/cmd/toggle", { name: "fire_recall", value: !currentCmd("fire_recall") });
  });

  $("btnSysEnable").addEventListener("click", () => {
    postJson("/api/cmd/toggle", { name: "system_enable", value: !currentCmd("system_enable") });
  });

  $("btnSafetyPulse").addEventListener("click", () => {
    postJson("/api/cmd/pulse", { name: "door_safety_edge", duration_ms: 1200 });
  });

  $("btnSafetyHold").addEventListener("click", () => {
    postJson("/api/cmd/toggle", { name: "door_safety_edge", value: !currentCmd("door_safety_edge") });
  });

  $("btnOverload").addEventListener("click", () => {
    postJson("/api/cmd/toggle", { name: "overload", value: !currentCmd("overload") });
  });

  const toggleEstop = () => {
    postJson("/api/cmd/toggle", { name: "emergency_stop", value: !currentCmd("emergency_stop") });
  };
  $("btnEstopCop").addEventListener("click", toggleEstop);
  $("btnEstopAux").addEventListener("click", toggleEstop);

  $("btnFaultReset").addEventListener("click", () => {
    postJson("/api/cmd/pulse", { name: "fault_reset", duration_ms: 250 });
  });

  $("btnSimReset").addEventListener("click", () => {
    postJson("/api/cmd/pulse", { name: "sim_reset", duration_ms: 250 });
  });

  $("btnOverUpper").addEventListener("click", () => postJson("/api/cmd/overtravel", { mode: "upper" }));
  $("btnOverLower").addEventListener("click", () => postJson("/api/cmd/overtravel", { mode: "lower" }));
  $("btnOverClear").addEventListener("click", () => postJson("/api/cmd/overtravel", { mode: "clear" }));

  // Simulation Speed Scale
  const rngScale = $("rngScale");
  rngScale.addEventListener("pointerdown", () => { isDraggingScale = true; });
  rngScale.addEventListener("pointerup", () => { isDraggingScale = false; });
  rngScale.addEventListener("input", () => {
    $("lblScale").textContent = `${parseFloat(rngScale.value).toFixed(1)}x`;
  });
  rngScale.addEventListener("change", () => {
    isDraggingScale = false;
    postJson("/api/cmd/scale", { scale: parseFloat(rngScale.value) });
  });

  // SolidWorks Runtime Controls
  $("btnSwRopes").addEventListener("click", () => {
    if (!latestPayload || !latestPayload.sw.enabled) return;
    postJson("/api/sw/config", { ropes_enabled: !latestPayload.sw.ropes_enabled });
  });

  $("btnSwPause").addEventListener("click", () => {
    if (!latestPayload || !latestPayload.sw.enabled) return;
    postJson("/api/sw/config", { paused: !latestPayload.sw.paused });
  });

  // ------------------------------------------------------------------
  // UI State Synchronization
  // ------------------------------------------------------------------
  function renderUI(payload) {
    latestPayload = payload;
    const { plc, sw, data, events } = payload;

    // 1. Topbar PLC status
    const dotPlc = $("dotPlc");
    dotPlc.className = "dot " + (plc.connected && plc.heartbeat_alive ? "ok" : plc.connected ? "warn" : "err");
    $("lblPlcMode").textContent = plc.mode === "mock" ? "Mock S7-1500" : "S7-PLCSIM Advanced";
    const hb = data ? data.telemetry.heartbeat : "--";
    $("lblPlcMeta").textContent = `RTT ${plc.rtt_mean_ms.toFixed(2)} ms · HB ${hb}`;

    // 2. Topbar SolidWorks status
    const dotSw = $("dotSw");
    const btnRopes = $("btnSwRopes");
    const btnPause = $("btnSwPause");
    if (!sw.enabled) {
      dotSw.className = "dot";
      $("lblSwMode").textContent = "SolidWorks 未启用";
      $("lblSwMeta").textContent = "纯 2D 井道模式 (--no-sw)";
      btnRopes.disabled = true;
      btnPause.disabled = true;
    } else if (sw.connected) {
      dotSw.className = "dot " + (sw.paused ? "warn" : "ok");
      $("lblSwMode").textContent = `SolidWorks ${sw.version || "2026"}${sw.clamped ? " (限幅)" : ""}`;
      const fpsStr = sw.est_fps > 0 ? `${sw.est_fps.toFixed(1)} FPS` : "静止待机";
      $("lblSwMeta").textContent = `${fpsStr} · 重建 ${sw.last_rebuild_ms.toFixed(0)} ms (${sw.rebuilds_count}帧)`;
      btnRopes.disabled = false;
      btnPause.disabled = false;
      btnRopes.textContent = sw.ropes_enabled ? "钢丝绳: 开" : "钢丝绳: 关(高速)";
      btnRopes.className = "mini-btn" + (sw.ropes_enabled ? " active" : "");
      btnPause.textContent = sw.paused ? "恢复 SW 驱动" : "暂停 SW";
      btnPause.className = "mini-btn" + (sw.paused ? " paused" : "");
    } else {
      dotSw.className = "dot err";
      $("lblSwMode").textContent = "SolidWorks 未就绪";
      $("lblSwMeta").textContent = sw.last_error || "等待连接";
      btnRopes.disabled = true;
      btnPause.disabled = true;
    }

    if (!data) return;
    const { cmd, sensor, actuator, telemetry } = data;

    if (!isDraggingScale) {
      rngScale.value = cmd.sim_time_scale.toFixed(1);
      $("lblScale").textContent = `${cmd.sim_time_scale.toFixed(1)}x`;
    }

    // 3. State Badge & Kinematics Readouts
    const badge = $("badgeState");
    badge.textContent = `${telemetry.state_en} · ${telemetry.state_zh}`;
    badge.className = "state-badge";
    if (telemetry.state_code === 99 || telemetry.state_code === 95) {
      badge.classList.add("danger");
    } else if (telemetry.state_code === 90 || actuator.alarm_buzzer) {
      badge.classList.add("warn");
    } else if (telemetry.state_code === 20 || telemetry.state_code === 30) {
      badge.classList.add("moving");
    }

    $("valCarPos").textContent = `${telemetry.car_pos_mm.toFixed(1)} mm`;
    $("valCwtPos").textContent = `${telemetry.cwt_pos_mm.toFixed(1)} mm`;
    $("valDoorOpen").textContent = `${telemetry.car_door_open_mm.toFixed(1)} mm`;
    $("valSheaveAng").textContent = `${telemetry.sheave_angle_deg.toFixed(1)}°`;

    // 4. COP CPI & Call Lamps
    $("cpiFloor").textContent = `${telemetry.current_floor}F`;
    $("cpiState").textContent = `${telemetry.state_en} (${telemetry.state_code})`;
    $("lblTargetFloor").textContent = telemetry.target_floor > 0 ? `目标: ${telemetry.target_floor}F` : "目标: 无";
    $("arrUp").classList.toggle("active", telemetry.direction === 1);
    $("arrDown").classList.toggle("active", telemetry.direction === -1);
    $("ledOverload").classList.toggle("active", cmd.overload && sensor.at_level);
    $("ledBuzzer").classList.toggle("active", actuator.alarm_buzzer);

    document.querySelectorAll('[data-call-kind="car"]').forEach((btn) => {
      const f = parseInt(btn.getAttribute("data-floor"), 10);
      btn.classList.toggle("lit", Boolean(actuator.car_call_lamp[f - 1]));
    });
    document.querySelectorAll('[data-call-kind="hall_up"]').forEach((btn) => {
      const f = parseInt(btn.getAttribute("data-floor"), 10);
      btn.classList.toggle("lit", Boolean(actuator.hall_up_lamp[f - 1]));
    });
    document.querySelectorAll('[data-call-kind="hall_down"]').forEach((btn) => {
      const f = parseInt(btn.getAttribute("data-floor"), 10);
      btn.classList.toggle("lit", Boolean(actuator.hall_down_lamp[f - 1]));
    });

    // 5. LOP Current Floor Highlight & Door Bars
    document.querySelectorAll(".lop-row").forEach((row) => {
      const f = parseInt(row.getAttribute("data-floor"), 10);
      row.classList.toggle("current-floor", f === telemetry.current_floor);
      const fill = $(`hallDoorBar${f}`);
      if (fill) {
        const pct = Math.max(0, Math.min(100, ((telemetry.hall_door_open_mm[f - 1] - 2.0) / 448.0) * 100));
        fill.style.width = `${pct.toFixed(1)}%`;
      }
    });

    // 6. Tier 2 Safety Stations
    const btnInsp = $("btnInspectMode");
    btnInsp.textContent = cmd.inspection_mode ? "检修中 (ON)" : "正常模式";
    btnInsp.className = "toggle-chip" + (cmd.inspection_mode ? " warn-on" : "");
    $("btnJogUp").disabled = !cmd.inspection_mode;
    $("btnJogDown").disabled = !cmd.inspection_mode;

    const btnFire = $("btnFireRecall");
    btnFire.textContent = cmd.fire_recall ? "消防迫降中（点击撤除）" : "启动消防迫降";
    btnFire.classList.toggle("active", cmd.fire_recall);
    $("lblFireGlass").textContent = cmd.fire_recall ? "保护罩已掀开" : "保护罩闭合";

    const btnSys = $("btnSysEnable");
    btnSys.textContent = cmd.system_enable ? "系统使能: 开" : "系统使能: 停";
    btnSys.className = "toggle-chip" + (cmd.system_enable ? " on" : "");

    const btnSH = $("btnSafetyHold");
    btnSH.textContent = cmd.door_safety_edge ? "光幕触发中" : "持续遮挡";
    btnSH.className = "toggle-chip" + (cmd.door_safety_edge ? " warn-on" : "");

    const btnOv = $("btnOverload");
    btnOv.textContent = cmd.overload ? "超载报警中" : "正常载重";
    btnOv.className = "toggle-chip" + (cmd.overload ? " danger-on" : "");

    $("btnEstopCop").classList.toggle("latched", cmd.emergency_stop);
    const btnEAux = $("btnEstopAux");
    btnEAux.textContent = cmd.emergency_stop ? "急停: 已按下" : "急停: 释放";
    btnEAux.className = "toggle-chip" + (cmd.emergency_stop ? " danger-on" : "");

    // 7. LED Matrix & Interlocks
    const ledMap = {
      motor_up: actuator.motor_up,
      motor_down: actuator.motor_down,
      speed_high: actuator.speed_high,
      speed_low: actuator.speed_low,
      brake_release: actuator.brake_release,
      door_open_cmd: actuator.door_open_cmd,
      door_close_cmd: actuator.door_close_cmd,
      at_level: sensor.at_level,
      door_closed_limit: sensor.door_closed_limit,
      door_opened_limit: sensor.door_opened_limit,
      upper_limit: sensor.upper_limit,
      lower_limit: sensor.lower_limit,
    };
    document.querySelectorAll("[data-led]").forEach((el) => {
      const k = el.getAttribute("data-led");
      el.classList.toggle("on", Boolean(ledMap[k]));
    });
    const lblIlk = $("lblInterlock");
    lblIlk.textContent = `硬互锁: ${plc.interlock_violations} 违规`;
    lblIlk.style.color = plc.interlock_violations > 0 ? "#c81e1e" : "";

    // 8. Event Log
    const ul = $("eventLog");
    ul.innerHTML = "";
    (events || []).forEach((ev) => {
      const li = document.createElement("li");
      li.className = `lv-${ev.level || "info"}`;
      li.innerHTML = `<span class="ts">${ev.ts}</span><span>${escapeHtml(ev.text)}</span>`;
      ul.appendChild(li);
    });
  }

  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  // ------------------------------------------------------------------
  // 2D Real-Time Shaft Cross-Section Canvas (1:1 specs/dimensions.yaml)
  // ------------------------------------------------------------------
  const canvas = $("shaftCanvas");
  const ctx = canvas.getContext("2d");

  function drawShaft() {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(240, Math.floor(rect.width));
    const h = Math.max(320, Math.floor(rect.height));
    if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    // World bounds (mm): X in [-1350, +1350], Y in [-1800, +18100]
    const yMin = -1800;
    const yMax = 18100;
    const padL = 44;
    const padR = 14;
    const padT = 14;
    const padB = 14;
    const scaleY = (h - padT - padB) / (yMax - yMin);
    const scaleX = Math.min((w - padL - padR) / 2600, scaleY * 2.15);
    const originX = padL + (w - padL - padR) * 0.5;
    const toX = (xmm) => originX + xmm * scaleX;
    const toY = (ymm) => h - padB - (ymm - yMin) * scaleY;

    const tel = latestPayload && latestPayload.data ? latestPayload.data.telemetry : null;
    const sen = latestPayload && latestPayload.data ? latestPayload.data.sensor : null;
    const cmd = latestPayload && latestPayload.data ? latestPayload.data.cmd : null;
    const act = latestPayload && latestPayload.data ? latestPayload.data.actuator : null;

    const carPos = tel ? tel.car_pos_mm : 0;
    const cwtPos = tel ? tel.cwt_pos_mm : 12000;
    const carDoor = tel ? tel.car_door_open_mm : 2;
    const hallDoors = tel ? tel.hall_door_open_mm : [2, 2, 2, 2, 2];
    const sheaveDeg = tel ? tel.sheave_angle_deg : 0;

    // 1. Shaft clear cavity background
    ctx.fillStyle = "#e4e9f0";
    ctx.fillRect(toX(-1100), toY(16200), (2200) * scaleX, (16200 - (-1500)) * scaleY);

    // 2. Machine Room Deck & Pit Slab
    ctx.fillStyle = "#7a8796";
    ctx.fillRect(toX(-1200), toY(16400), 2400 * scaleX, 200 * scaleY);
    ctx.fillRect(toX(-1200), toY(-1500), 2400 * scaleX, 150 * scaleY);

    // Shaft Steel Columns
    ctx.fillStyle = "#5c6b7c";
    ctx.fillRect(toX(-1200), toY(16200), 100 * scaleX, 17700 * scaleY);
    ctx.fillRect(toX(1100), toY(16200), 100 * scaleX, 17700 * scaleY);

    // Guide Rails (Car Left/Right + CWT)
    ctx.strokeStyle = "#8a99a8";
    ctx.lineWidth = 2;
    [-970, 590, 850].forEach((rx) => {
      ctx.beginPath();
      ctx.moveTo(toX(rx), toY(-1500));
      ctx.lineTo(toX(rx), toY(16200));
      ctx.stroke();
    });

    // 3. Machine Room Siemens PLC Cabinet + Overspeed Governor + Pit Tension Sheave
    ctx.fillStyle = "#364150";
    ctx.fillRect(toX(-1080), toY(17900), 540 * scaleX, 1500 * scaleY);
    ctx.fillStyle = "#008b8b";
    ctx.fillRect(toX(-1050), toY(17780), 480 * scaleX, 260 * scaleY);
    // Governor ropes
    ctx.strokeStyle = "#b45309";
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(toX(-960), toY(16660));
    ctx.lineTo(toX(-960), toY(-1120));
    ctx.stroke();
    ctx.setLineDash([]);
    // Governor sheave & tension sheave
    ctx.fillStyle = "#d97706";
    ctx.beginPath();
    ctx.arc(toX(-960), toY(16660), Math.max(4, 120 * scaleX), 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(toX(-960), toY(-1120), Math.max(3.5, 100 * scaleX), 0, Math.PI * 2);
    ctx.fill();

    // Pit Buffers
    ctx.fillStyle = "#c81e1e";
    ctx.fillRect(toX(-245), toY(-900), 140 * scaleX, 600 * scaleY);
    ctx.fillRect(toX(790), toY(-900), 120 * scaleX, 600 * scaleY);

    // 4. 5 Floors: Elevations, Leveling Vanes & Hall Doors
    ctx.font = "600 10px 'Segoe UI', sans-serif";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let f = 1; f <= 5; f++) {
      const yf = (f - 1) * 3000;
      const py = toY(yf);
      // Floor line & ruler tick
      ctx.strokeStyle = "#adb8c5";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(toX(-1200), py);
      ctx.lineTo(toX(1200), py);
      ctx.stroke();

      ctx.fillStyle = tel && tel.current_floor === f ? "#008b8b" : "#546272";
      ctx.fillText(`${f}F`, toX(-1240), py - 4);
      ctx.font = "400 9px 'Segoe UI', sans-serif";
      ctx.fillText(`${yf / 1000}m`, toX(-1240), py + 7);
      ctx.font = "600 10px 'Segoe UI', sans-serif";

      // Leveling vane at left rail
      const vaneActive = sen && sen.at_level && tel && tel.current_floor === f;
      ctx.fillStyle = vaneActive ? "#00a3a3" : "#64748b";
      ctx.fillRect(toX(-960), toY(yf + 2450), 75 * scaleX, 200 * scaleY);

      // Hall door opening indicator on front landing
      const hd = hallDoors[f - 1] || 2;
      const openFrac = Math.max(0, Math.min(1, (hd - 2) / 448));
      const doorTop = toY(yf + 2100);
      const doorH = 2100 * scaleY;
      ctx.strokeStyle = "rgba(0,139,139,0.28)";
      ctx.strokeRect(toX(-625), doorTop, 900 * scaleX, doorH);
      if (openFrac > 0.02) {
        const halfOpenPx = openFrac * 450 * scaleX;
        ctx.fillStyle = "rgba(0, 139, 139, 0.22)";
        ctx.fillRect(toX(-175) - halfOpenPx, doorTop, halfOpenPx * 2, doorH);
      }
    }

    // Overtravel Limit Switches (+12150 / -150)
    ctx.fillStyle = sen && sen.upper_limit ? "#dc2626" : "#475569";
    ctx.fillRect(toX(-1030), toY(14700), 90 * scaleX, 180 * scaleY);
    ctx.fillStyle = sen && sen.lower_limit ? "#dc2626" : "#475569";
    ctx.fillRect(toX(-1030), toY(-80), 90 * scaleX, 180 * scaleY);

    // 5. Hoisting Ropes (dynamic)
    const carClamped = Math.max(-250, Math.min(12250, carPos));
    const cwtClamped = Math.max(-250, Math.min(12250, cwtPos));
    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 2;
    // Car drop from Traction Sheave left tangent (X=-175, Y=17050) to Car sling top
    ctx.beginPath();
    ctx.moveTo(toX(-175), toY(17050));
    ctx.lineTo(toX(-175), toY(carClamped + 2480));
    ctx.stroke();
    // Sheave bridge + CWT drop from Deflector Sheave right tangent (X=+850, Y=16650)
    ctx.beginPath();
    ctx.moveTo(toX(125), toY(17350));
    ctx.lineTo(toX(650), toY(16850));
    ctx.moveTo(toX(850), toY(16650));
    ctx.lineTo(toX(850), toY(cwtClamped + 2600));
    ctx.stroke();

    // 6. Traction Sheave (rotating!) & Deflector Sheave
    const drawSheave = (cx, cy, rMm, angleDeg, color) => {
      const px = toX(cx);
      const py = toY(cy);
      const pr = Math.max(6, rMm * scaleX);
      ctx.save();
      ctx.translate(px, py);
      ctx.rotate((-angleDeg * Math.PI) / 180);
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(0, 0, pr, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#f8fafc";
      ctx.lineWidth = 1.4;
      for (let k = 0; k < 6; k++) {
        const a = (k * Math.PI) / 3;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(Math.cos(a) * (pr - 1), Math.sin(a) * (pr - 1));
        ctx.stroke();
      }
      ctx.restore();
    };
    drawSheave(125, 17050, 300, sheaveDeg, "#1e293b");
    drawSheave(650, 16650, 200, -sheaveDeg * 1.5, "#475569");

    // 7. Counterweight (X in [740, 960], H=2600)
    ctx.fillStyle = "#3f4e60";
    ctx.fillRect(toX(740), toY(cwtClamped + 2600), 220 * scaleX, 2600 * scaleY);
    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = 1;
    ctx.strokeRect(toX(740), toY(cwtClamped + 2600), 220 * scaleX, 2600 * scaleY);

    // 8. Car Frame & Sling (X in [-850, +500], H=2300 + sling 180)
    const carLeft = toX(-850);
    const carTop = toY(carClamped + 2300);
    const carW = 1350 * scaleX;
    const carH = 2300 * scaleY;
    // Sling header
    ctx.fillStyle = "#475569";
    ctx.fillRect(toX(-870), toY(carClamped + 2480), 1390 * scaleX, 180 * scaleY);
    // Yellow Car-Top Inspection Box silhouette
    ctx.fillStyle = cmd && cmd.inspection_mode ? "#facc15" : "#ca8a04";
    ctx.fillRect(toX(-520), toY(carClamped + 2465), 260 * scaleX, 165 * scaleY);
    // Car cab body
    ctx.fillStyle = act && act.alarm_buzzer ? "#fee2e2" : "#ffffff";
    ctx.fillRect(carLeft, carTop, carW, carH);
    ctx.strokeStyle = act && act.alarm_buzzer ? "#c81e1e" : "#008b8b";
    ctx.lineWidth = 2;
    ctx.strokeRect(carLeft, carTop, carW, carH);

    // Car center-opening doors (X in [-625, +275])
    const leafW = 450 * scaleX;
    const doorShift = Math.max(0, (carDoor - 2) * scaleX);
    const cdTop = toY(carClamped + 2100);
    const cdH = 2100 * scaleY;
    ctx.fillStyle = "#b8c4d0";
    ctx.fillRect(toX(-625) - doorShift, cdTop, leafW, cdH);
    ctx.fillRect(toX(-175) + doorShift, cdTop, leafW, cdH);
    ctx.strokeStyle = "#475569";
    ctx.lineWidth = 1;
    ctx.strokeRect(toX(-625) - doorShift, cdTop, leafW, cdH);
    ctx.strokeRect(toX(-175) + doorShift, cdTop, leafW, cdH);

    // Door light curtain / safety edge visual beam
    if (cmd && cmd.door_safety_edge) {
      ctx.strokeStyle = "#dc2626";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(toX(-175), cdTop);
      ctx.lineTo(toX(-175), cdTop + cdH);
      ctx.stroke();
    }

    // Car floor label inside cab
    ctx.fillStyle = "#18212b";
    ctx.font = "700 12px 'Segoe UI', sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const dirSym = tel ? (tel.direction === 1 ? "▲ " : tel.direction === -1 ? "▼ " : "") : "";
    ctx.fillText(`${dirSym}${tel ? tel.current_floor : 1}F`, toX(-175), toY(carClamped + 1150));

    // Car-bottom safety gear blocks
    ctx.fillStyle = "#dc2626";
    ctx.fillRect(toX(-920), toY(carClamped + 440), 70 * scaleX, 180 * scaleY);
    ctx.fillRect(toX(500), toY(carClamped + 440), 70 * scaleX, 180 * scaleY);

    requestAnimationFrame(drawShaft);
  }

  // ------------------------------------------------------------------
  // SSE Stream + Initial Snapshot Fetch
  // ------------------------------------------------------------------
  function connectSSE() {
    if (sseSource) sseSource.close();
    sseSource = new EventSource("/api/events");
    sseSource.onmessage = (ev) => {
      try {
        renderUI(JSON.parse(ev.data));
      } catch (err) {
        console.warn("SSE parse error", err);
      }
    };
    sseSource.onerror = () => {
      if (sseSource) sseSource.close();
      setTimeout(connectSSE, 1200);
    };
  }

  fetch("/api/state")
    .then((r) => r.json())
    .then(renderUI)
    .catch(() => {});

  connectSSE();
  requestAnimationFrame(drawShaft);
})();
