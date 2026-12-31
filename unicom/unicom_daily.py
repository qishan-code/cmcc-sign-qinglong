#!/usr/bin/env python3
"""中国联通全任务入口（青龙单任务运行）。

执行顺序：
  1. unicom_signin.js：签到区 / 任务中心 / 月签有礼 / 话费红包与积分查询，
     并自动调用 unicom_tasks.py → chinaUnicom.py 的 10 个扩展模块
     （首页签到、联通祝福、天天领现金、权益超市、联通阅读、联通爱听、
      安全管家、联通云盘、沃云手机、区域专区）。
  2. unicom_extras.py：cu-tools 中主脚本未覆盖的 3 个扩展活动
     （通通乡村、福利商城九宫格、福利商城好运开转）。

可用环境变量：
  unicom_ck          联通授权 Cookie（必填，ecs_token=...; custId=手机号）
  unicom_all         主脚本是否调用 chinaUnicom.py 扩展模块，默认 on
  unicom_woread      是否执行联通阅读，默认 on；设为 off 可缩短耗时
  unicom_cmf         乘风破浪 2026 云盘活动，默认 off（活动已结束且未带辅助脚本）
  UNICOM_EXTRAS      是否执行 cu-tools 扩展任务，默认 on
  EXTRAS_TASKS       扩展任务列表，默认 farm,welfare,slot
  其他 unicom_* / UNICOM_* 细项见 README。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    env = os.environ.copy()
    env.setdefault("unicom_pypath", sys.executable or "python3")
    env.setdefault("unicom_all", "on")
    env.setdefault("unicom_cmf", "off")

    cache = HERE / ".unicom_ck.json"
    if not cache.exists():
        parent_cache = HERE.parent / ".unicom_ck.json"
        if parent_cache.exists():
            cache = parent_cache

    print("[unicom] 1/2 运行主脚本 unicom_signin.js ...", flush=True)
    rc = subprocess.call(
        ["node", str(HERE / "unicom_signin.js")], cwd=str(HERE), env=env
    )
    if rc != 0:
        print(f"[unicom] 主脚本退出码 {rc}，跳过扩展任务", flush=True)
        return rc

    extras_on = str(env.get("UNICOM_EXTRAS", "on")).strip().lower() not in (
        "off",
        "0",
        "false",
        "no",
    )
    tasks = str(env.get("EXTRAS_TASKS", "farm,welfare,slot")).strip()
    if not extras_on or not tasks:
        print("[unicom] 扩展任务已关闭，结束", flush=True)
        return 0
    if not cache.exists():
        print(
            f"[unicom] 未找到联通授权缓存 {cache}，跳过扩展任务", flush=True
        )
        return 1

    print(
        f"[unicom] 2/2 运行扩展任务 ({tasks}) ...", flush=True
    )
    rc2 = subprocess.call(
        [
            sys.executable,
            str(HERE / "unicom_extras.py"),
            "--cache",
            str(cache),
            "--tasks",
            tasks,
        ],
        cwd=str(HERE),
        env=env,
    )
    print(f"[unicom] 全部任务结束，扩展任务退出码 {rc2}", flush=True)
    return rc2


if __name__ == "__main__":
    raise SystemExit(main())
