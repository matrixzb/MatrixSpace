# results-p1-m4-20261221 — T-2 裁决① P1 调优 M4/弱机档帧率增益复测留痕

- **来源**：测试者于 2026-12-21 10:44~10:45 CST 在 M4 Mac mini（Mac16,10 · 16GB · macOS 27.2.1 · Safari 27.2）执行后回传（微信包 `p1-m4-run-20261221.tar.gz`），AI 核验完整性后归档（log + js 载荷 + 双截图齐全）。
- **测试包与说明**：`run_p1_m4.sh`（工作区交付·AppleScript 驱动 Safari·class3 基线 vs p1=1 同日 A/B·5s rAF 帧率口径与 ≈40fps 基线可比 + P1 开关断言 + depth1GE 缓存守卫）；《M4-P1复测-测试者执行说明.md》；本机预验证 `validate_p1_m4_payloads.mjs`（base+p1 双变体全链路 VERIFY-DONE-ALL-PASS）。
- **目录内容**：`log.txt`（全程日志·含探针/断言/帧率/截图记录）；`js/`（5 段 JS 载荷 + 2 段 AppleScript·与测试包逐字一致）；`p1m4-base.png` / `p1m4-p1.png`（双轮屏幕截图·场景渲染确认）。
- **关键数字**：base fps=41.3（215 帧/5.2s·b3dm=140·canvasH=1137）；p1 fps=40.7（212 帧/5.21s·b3dm=143·canvasH=1175）；两轮断言通过（base p1Opts=null / p1 skipLevelOfDetail 实际生效）·depth1GE=1000（ge 修复 tileset 在服）·camReady=true·threshold=16。
- **判读与落档**：docs/39 §6.13（v1.12）· docs/41 §3.13——M4 档 P1 增益≈0（−0.6fps）·M4 基线可复现（前序 ≈40 vs 本轮 41.3）·无增益结论稳健；M4 档帧率目标线 ≥30 底线已达、<60 目标未达。
- **口径声明**：合成数据（SYNTHETIC）仅作 PoC 验证，不代表生产性能；绝对 fps 属「Web Inspector 开启」口径（两轮一致·对比有效）。