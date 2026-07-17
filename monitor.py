"""剪贴板轮询监控"""

import time
import signal
import pyperclip
from storage import load_history, save_history


# 全局运行标记
_running = True


def _on_signal(signum, frame):
    """收到 Ctrl+C 时优雅退出"""
    global _running
    _running = False
    print("\n正在退出监控...")


def start_monitor():
    """启动后台剪贴板监控，Ctrl+C 停止"""
    global _running
    _running = True

    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    last_content = None

    # 启动时尝试获取当前剪贴板内容，避免重启后把当前内容当新内容记录
    try:
        last_content = pyperclip.paste()
    except Exception:
        pass

    print(f"剪贴板监控已启动（上限 500 条，间隔 0.5 秒）")
    print("按 Ctrl+C 停止\n")

    from config import POLL_INTERVAL

    while _running:
        try:
            current = pyperclip.paste()
        except Exception:
            time.sleep(POLL_INTERVAL)
            continue

        if current and current != last_content:
            last_content = current
            # 关键：每次记录前重新加载，避免覆盖 TUI/CLI 的删改
            entries = load_history()
            # 仅在确实有新内容且与最新条目不同时才添加
            if not entries or entries[0].get("content") != current:
                # 手动处理以使用已加载的 entries
                from datetime import datetime
                from config import SNIPPET_LENGTH, MAX_ENTRIES

                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                snippet = current[:SNIPPET_LENGTH] if len(current) > SNIPPET_LENGTH else current

                entry = {
                    "content": current,
                    "snippet": snippet,
                    "timestamp": now,
                    "type": "text",
                }

                entries.insert(0, entry)
                if len(entries) > MAX_ENTRIES:
                    entries = entries[:MAX_ENTRIES]

                save_history(entries)
                print(f"[{now}] 已记录: {snippet}")

        time.sleep(POLL_INTERVAL)

    # 退出时保存
    print("监控已停止。")
