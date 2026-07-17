"""终端交互界面（Rich 实现，支持搜索与翻页）"""

import sys
import os
import pyperclip
from rich.console import Console
from rich.table import Table
from rich import box
from storage import load_history, delete_entry
from config import PAGE_SIZE


# ── 跨平台按键读取 ──────────────────────────────────────────────

def _getch_unix():
    """Unix 下读取一个完整按键，返回规范化的键名。"""
    import select

    c = sys.stdin.read(1)
    if c != "\x1b":
        if c == "\x7f":
            return "BACKSPACE"
        if c == "\r" or c == "\n":
            return "ENTER"
        if c == "\t":
            return "TAB"
        return c  # 普通字符

    # 转义序列：用 select 检查缓冲区
    r, _, _ = select.select([sys.stdin], [], [], 0.05)
    if not r:
        return "ESC"

    c2 = sys.stdin.read(1)
    if c2 != "[" and c2 != "O":
        return "ESC"

    # 读取参数部分（数字 + 可能的 ; 分隔符）直到终止字符
    buf = ""
    term = None
    for _ in range(6):  # 最多读 6 个字符
        r, _, _ = select.select([sys.stdin], [], [], 0.05)
        if not r:
            break
        ch = sys.stdin.read(1)
        if ch in "ABCDEFGHJKLMOPQRSTUVZ~":
            term = ch
            break
        buf += ch

    if term is None:
        return "ESC"

    # 根据 c2 和 term 确定键名
    if c2 == "[":
        # CSI 序列
        csi_map = {
            "A": "UP", "B": "DN", "C": "RIGHT", "D": "LEFT",
            "H": "HOME", "F": "END",
        }
        if term in csi_map:
            return csi_map[term]
        if term == "~":
            if buf == "3":
                return "DEL"
            if buf == "5":
                return "PGUP"
            if buf == "6":
                return "PGDN"
            if buf == "1":
                return "HOME"
            if buf == "4":
                return "END"
            if buf == "7":
                return "HOME"
            if buf == "8":
                return "END"
    elif c2 == "O":
        # SS3
        ss3_map = {"H": "HOME", "F": "END", "P": "F1", "Q": "F2", "R": "F3", "S": "F4"}
        if term in ss3_map:
            return ss3_map[term]

    return None


def _getch_win():
    """Windows 下读取一个完整按键，返回规范化的键名。"""
    import msvcrt
    key = msvcrt.getch()
    if key == b"\x00" or key == b"\xe0":
        key2 = msvcrt.getch()
        win_map = {
            b"H": "UP", b"P": "DN", b"K": "LEFT", b"M": "RIGHT",
            b"I": "PGUP", b"Q": "PGDN", b"G": "HOME", b"O": "END",
            b"S": "DEL",
        }
        return win_map.get(key2)
    # 普通字符
    try:
        decoded = key.decode("utf-8", errors="replace")
    except Exception:
        return None
    if decoded == "\r" or decoded == "\n":
        return "ENTER"
    if decoded == "\x08":
        return "BACKSPACE"
    if decoded == "\t":
        return "TAB"
    if decoded == "\x1b":
        # Windows 上独立 ESC（不太常见但处理一下）
        return "ESC"
    return decoded


# ── TUI 主循环 ──────────────────────────────────────────────────

def run_tui():
    """启动 TUI 交互浏览。"""
    console = Console()

    # 检查历史是否为空
    entries = load_history()
    if not entries:
        console.print("[dim]暂无剪贴板历史[/dim]")
        console.input("\n按 Enter 退出...")
        return

    # 初始化跨平台按键读取
    if os.name == "nt":
        read_key = _getch_win
        cleanup = lambda: None
    else:
        import tty
        import termios
        fd = sys.stdin.fileno()
        old_attrs = termios.tcgetattr(fd)
        tty.setraw(fd)
        read_key = _getch_unix

        def cleanup():
            termios.tcsetattr(fd, termios.TCSADRAIN, old_attrs)

    # 状态
    search_text = ""
    current_index = 0
    scroll_offset = 0
    status_msg = ""  # 临时状态消息（如"已复制"）

    def filtered_entries():
        if search_text:
            kw = search_text.lower()
            return [
                e for e in entries
                if kw in e.get("content", "").lower()
                or kw in e.get("snippet", "").lower()
            ]
        return entries

    # 可靠清屏：Windows CMD 下 Rich 的 console.clear() 可能不生效
    if os.name == "nt":
        import ctypes
        import ctypes.wintypes
        _STD_OUTPUT_HANDLE = -11
        _ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
        _kernel32 = ctypes.windll.kernel32
        _handle = _kernel32.GetStdHandle(_STD_OUTPUT_HANDLE)
        _mode = ctypes.wintypes.DWORD()
        _kernel32.GetConsoleMode(_handle, ctypes.byref(_mode))
        _kernel32.SetConsoleMode(_handle, _mode.value | _ENABLE_VIRTUAL_TERMINAL_PROCESSING)

    def render():
        """绘制整个界面。"""
        # 先移动光标到左上角再清到屏幕末尾，避免闪烁
        sys.stdout.write("\033[H\033[J")
        sys.stdout.flush()

        filtered = filtered_entries()
        total = len(filtered)
        nonlocal current_index, scroll_offset, status_msg

        # 边界修正
        if total == 0:
            current_index = 0
            scroll_offset = 0
        else:
            if current_index >= total:
                current_index = total - 1
            if current_index < 0:
                current_index = 0
            # 滚动偏移跟随
            if current_index < scroll_offset:
                scroll_offset = current_index
            elif current_index >= scroll_offset + PAGE_SIZE:
                scroll_offset = current_index - PAGE_SIZE + 1
        if scroll_offset < 0:
            scroll_offset = 0

        # 空状态
        if total == 0:
            title = "剪贴板历史 — 无匹配结果" if search_text else "暂无剪贴板历史"
            console.print(f"\n  [bold yellow]{title}[/bold yellow]\n")
        else:
            # 表格标题
            title = f"剪贴板历史 ({total} 条)"
            if search_text:
                title += f"  搜索: [bold yellow]{search_text}[/bold yellow]"

            table = Table(
                title=title,
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan",
                title_style="bold white",
            )
            table.add_column("#", style="dim", width=5, justify="right")
            table.add_column("时间", style="green", width=20)
            table.add_column("内容预览", style="white", max_width=80)

            page_end = min(scroll_offset + PAGE_SIZE, total)
            page_entries = filtered[scroll_offset:page_end]

            for i, entry in enumerate(page_entries):
                real_idx = scroll_offset + i
                ts = entry.get("timestamp", "")
                snippet = entry.get("snippet", entry.get("content", ""))
                snippet = snippet.replace("\n", "↵").replace("\r", "")

                if real_idx == current_index:
                    table.add_row(
                        str(real_idx + 1), ts, snippet,
                        style="reverse bold",
                    )
                else:
                    table.add_row(str(real_idx + 1), ts, snippet)

            console.print(table)

        # 页脚
        total_pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1) if total > 0 else 1
        current_page = (scroll_offset // PAGE_SIZE) + 1 if total > 0 else 1
        footer_parts = [
            f"第 {current_page}/{total_pages} 页",
            "↑↓:移动  PgUp/PgDn:翻页  Home/End:首尾  Enter:复制  Del:删除  Shift+Q:退出",
        ]
        if search_text:
            footer_parts.append("键入:搜索  Backspace:删字符  Esc:清搜索")
        else:
            footer_parts.append("键入文字搜索")

        console.print(f"[dim]{'  |  '.join(footer_parts)}[/dim]")

        # 状态消息
        if status_msg:
            console.print(f"[bold green]{status_msg}[/bold green]")
            status_msg = ""  # 只显示一帧

        return filtered

    try:
        render()
        while True:
            key = read_key()
            if key is None:
                continue

            # ── 处理按键 ──
            if key == "Q":
                break

            elif key == "UP":
                current_index -= 1
                if current_index < 0:
                    current_index = 0

            elif key == "DN":
                current_index += 1
                f = filtered_entries()
                if f and current_index >= len(f):
                    current_index = len(f) - 1

            elif key == "PGUP":
                current_index -= PAGE_SIZE
                if current_index < 0:
                    current_index = 0

            elif key == "PGDN":
                current_index += PAGE_SIZE
                f = filtered_entries()
                if f and current_index >= len(f):
                    current_index = len(f) - 1

            elif key == "HOME":
                current_index = 0

            elif key == "END":
                f = filtered_entries()
                current_index = len(f) - 1 if f else 0

            elif key == "ENTER" or key == "TAB":
                f = filtered_entries()
                if f and 0 <= current_index < len(f):
                    content = f[current_index].get("content", "")
                    try:
                        pyperclip.copy(content)
                        status_msg = f"✓ 已复制 #{scroll_offset + current_index + 1}"
                    except Exception as e:
                        status_msg = f"✗ 复制失败: {e}"

            elif key == "DEL":
                f = filtered_entries()
                if f and 0 <= current_index < len(f):
                    entry_to_del = f[current_index]
                    try:
                        real_idx = entries.index(entry_to_del)
                        entries = delete_entry(real_idx)
                        status_msg = "✓ 已删除"
                    except ValueError:
                        entries = load_history()
                        status_msg = "⚠ 条目已不存在"
                    # 调整光标
                    f2 = filtered_entries()
                    if f2:
                        if current_index >= len(f2):
                            current_index = len(f2) - 1
                    else:
                        current_index = 0

            elif key == "BACKSPACE":
                if search_text:
                    search_text = search_text[:-1]
                    current_index = 0
                    scroll_offset = 0

            elif key == "ESC":
                search_text = ""
                current_index = 0
                scroll_offset = 0

            else:
                # 可打印字符 → 搜索
                if isinstance(key, str) and len(key) == 1 and key.isprintable():
                    search_text += key
                    current_index = 0
                    scroll_offset = 0

            render()

    finally:
        cleanup()
        console.clear()
        console.print("[dim]TUI 已退出。[/dim]")
