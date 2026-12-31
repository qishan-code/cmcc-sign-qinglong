#!/usr/bin/env python3
"""中国联通 cu-tools 扩展任务（独立版，去掉 carrier-daily 的 stdin/stdout 协议）。

复用主脚本 unicom_signin.js 写入的 .unicom_ck.json 中的 ecs_token，直接执行主脚本
尚未覆盖的 3 个全国性扩展活动：
  farm     通通乡村（登录/签到/新手任务/种植/充能/收获）
  welfare  福利商城九宫格抽奖
  slot     福利商城「好运开转」老虎机抽奖

可单独运行：
  python3 unicom_extras.py --cache .unicom_ck.json --tasks farm,welfare,slot
也可以由 unicom_daily.py 在主脚本执行完后自动调用。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from cu_tasks.common import redact_text  # noqa: E402
from cu_tasks.config import Settings  # noqa: E402
from cu_tasks.registry import TASKS as CU_TASKS  # noqa: E402
from cu_tasks.session import Account  # noqa: E402

# 暴露 cu-tools 全部任务（默认仍只跑 carrier-daily 实际启用的 3 个全国活动，
# 其余模块与 chinaUnicom.py 的 10 个模块有重叠，可通过 EXTRAS_TASKS 按需选择）
EXTRA_TASKS: dict[str, type] = {task.name: task for task in CU_TASKS}
TASK_LABELS = {task.name: task.label for task in CU_TASKS}

MAX_LINES_PER_TASK = 80
LINE_RE = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}\]\s+\[账号\d+\]\s+(?:\[([^\]]+)\]\s+)?(.*)$"
)
SKIP_MSG = {"", "开始"}


class EcsAccount(Account):
    """只带 ecs_token 的账号：跳过 onLine 登录链，直接复用主脚本的登录态。"""

    def __init__(self, ecs_token: str, idx: int, mobile: str):
        super().__init__("ecs-session", idx)
        self.mobile = mobile
        self.ecs_token = ecs_token
        self.province = ""
        self.client.cookies.set("ecs_token", ecs_token, domain=".10010.com")

    async def login(self) -> bool:  # noqa: D102
        return True

    def emit(self, line: str, sink: list[str]) -> None:  # noqa: D102
        sink.append(redact_text(line, mobile=self.mobile))


def load_tokens(cache_path: Path) -> dict[str, str]:
    """从主脚本的 .unicom_ck.json 读取 {手机号: ecs_token}。"""
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}
    out: dict[str, str] = {}
    if not isinstance(data, dict):
        return out
    for key, rec in data.items():
        if not isinstance(rec, dict):
            continue
        mobile = str(rec.get("mobile") or "")
        if not mobile and str(key).startswith("m:"):
            mobile = str(key)[2:]
        token = str(rec.get("token") or "")
        if mobile and len(token) > 100:
            out[mobile] = token
    return out


def clean_task_lines(raw_lines: list[str], default_label: str) -> list[str]:
    """把 [HH:MM:SS] [账号1] [通通乡村] xxx 变成「通通乡村: xxx」。"""
    out: list[str] = []
    for raw in raw_lines or []:
        s = str(raw).strip()
        if not s:
            continue
        m = LINE_RE.match(s)
        if m:
            tag = (m.group(1) or default_label).strip()
            msg = m.group(2).strip()
        else:
            tag, msg = default_label, s
        if msg in SKIP_MSG:
            continue
        out.append(f"{tag}: {msg}")
        if len(out) >= MAX_LINES_PER_TASK:
            out.append(f"{tag}: …（其余日志已省略）")
            break
    return out


async def run_account(
    idx: int,
    mobile: str,
    token: str,
    names: list[str],
    settings: Settings,
    per_task_timeout: int,
) -> bool:
    if not token:
        print(f"[extras] 账号{idx} 无有效 ecs_token，跳过扩展任务", flush=True)
        return False
    t0 = time.time()
    account = EcsAccount(token, idx, mobile)
    mask = f"{mobile[:3]}****{mobile[-4:] if len(mobile) == 11 else ''}"
    print(f"[extras] 账号{idx} {mask} 开始: {','.join(names)}", flush=True)
    try:
        for name in names:
            cls = EXTRA_TASKS[name]
            task = None
            try:
                task = cls(account, settings)
                if not task.applicable():
                    print(
                        f"[extras]   {cls.label}: 当前账号归属地不适用，跳过",
                        flush=True,
                    )
                    await task.close()
                    task = None
                    continue
                await asyncio.wait_for(task.run(), timeout=per_task_timeout)
            except asyncio.TimeoutError:
                print(
                    f"[extras]   {cls.label}: 执行超时（>{per_task_timeout}s），已跳过",
                    flush=True,
                )
            except Exception as exc:  # 单模块失败不影响其他模块，也不让整个任务判失败
                detail = redact_text(
                    f"{type(exc).__name__}: {exc}", mobile=mobile
                )
                if "活动已经结束" in detail or "活动已结束" in detail:
                    print(f"[extras]   {cls.label}: 活动已结束，跳过", flush=True)
                else:
                    print(f"[extras]   {cls.label}: 异常 {detail}", flush=True)
            finally:
                if task is not None:
                    for ln in clean_task_lines(task.lines, cls.label):
                        print(f"[extras]   {ln}", flush=True)
                    try:
                        await task.close()
                    except Exception:
                        pass
    finally:
        try:
            await account.close()
        except Exception:
            pass
    print(
        f"[extras] 账号{idx} 完成，耗时 {round(time.time() - t0, 1)}s",
        flush=True,
    )
    # 单个扩展活动结束、未登录或接口异常都属于业务状态，不让青龙任务整体判失败
    return True


async def _run_all(
    items: list[tuple[int, str, str]],
    names: list[str],
    settings: Settings,
    per_task_timeout: int,
) -> bool:
    ok = True
    for i, (idx, mobile, token) in enumerate(items):
        ok = await run_account(
            idx, mobile, token, names, settings, per_task_timeout
        ) and ok
        if i < len(items) - 1:
            await asyncio.sleep(1)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="cu-tools 扩展任务运行器（独立版）")
    ap.add_argument(
        "--cache",
        default=str(HERE / ".unicom_ck.json"),
        help="主脚本 .unicom_ck.json 路径",
    )
    ap.add_argument(
        "--tasks",
        default=os.environ.get("EXTRAS_TASKS", "farm,welfare,slot"),
        help="逗号分隔的任务名，默认 farm,welfare,slot",
    )
    ap.add_argument(
        "--timeout",
        type=int,
        default=int(os.environ.get("EXTRAS_TIMEOUT", "600")),
        help="单个任务超时秒数",
    )
    args = ap.parse_args()

    names = [
        n.strip() for n in args.tasks.split(",") if n.strip() in EXTRA_TASKS
    ]
    if not names:
        print(
            f"[extras] 没有可执行的扩展任务（--tasks={args.tasks!r}），"
            f"可选: {','.join(EXTRA_TASKS)}",
            flush=True,
        )
        return 1

    tokens = load_tokens(Path(args.cache))
    if not tokens:
        print(
            f"[extras] 未从缓存 {args.cache} 读到有效 ecs_token，跳过扩展任务",
            flush=True,
        )
        return 1

    items = [
        (i, mobile, token)
        for i, (mobile, token) in enumerate(tokens.items(), start=1)
    ]
    try:
        settings = Settings.from_env()
        ok = asyncio.run(
            _run_all(items, names, settings, max(30, args.timeout))
        )
        return 0 if ok else 1
    except Exception as exc:
        print(f"[extras] 执行失败: {type(exc).__name__}: {exc}", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
