"""入口 + CLI 参数解析"""

import sys
import os

# 确保项目根目录在 path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    args = sys.argv[1:]

    # python main.py  — 启动监控
    if not args:
        from monitor import start_monitor
        start_monitor()
        return

    # python main.py tui  — 启动 TUI 浏览
    if args[0] == "tui":
        from tui import run_tui
        run_tui()
        return

    # python main.py --list  — 列出全部历史
    if args[0] == "--list":
        from storage import load_history
        entries = load_history()
        if not entries:
            print("暂无剪贴板历史")
            return
        print(f"共 {len(entries)} 条记录:\n")
        for i, e in enumerate(entries):
            ts = e.get("timestamp", "")
            snippet = e.get("snippet", "")
            print(f"{i+1:>4}. [{ts}] {snippet}")
        return

    # python main.py --search 关键词  — 搜索历史
    if args[0] == "--search":
        if len(args) < 2:
            print("用法: python main.py --search 关键词")
            return
        keyword = " ".join(args[1:])
        from storage import search_history
        results = search_history(keyword)
        if not results:
            print(f"未找到匹配 \"{keyword}\" 的记录")
            return
        print(f"搜索 \"{keyword}\" 找到 {len(results)} 条:\n")
        for i, e in enumerate(results):
            ts = e.get("timestamp", "")
            snippet = e.get("snippet", "")
            print(f"{i+1:>4}. [{ts}] {snippet}")
        return

    # python main.py --clear  — 清空全部历史
    if args[0] == "--clear":
        from storage import clear_history
        clear_history()
        print("已清空全部剪贴板历史。")
        return

    # python main.py --export 路径  — 导出到文件
    if args[0] == "--export":
        if len(args) < 2:
            print("用法: python main.py --export 文件路径")
            return
        export_path = " ".join(args[1:])
        from storage import load_history
        entries = load_history()
        try:
            with open(export_path, "w", encoding="utf-8") as f:
                for e in entries:
                    ts = e.get("timestamp", "")
                    content = e.get("content", "")
                    f.write(f"[{ts}]\n{content}\n\n---\n\n")
            print(f"已导出 {len(entries)} 条记录到 {export_path}")
        except Exception as ex:
            print(f"导出失败: {ex}")
        return

    # 未知命令
    print("未知命令。用法:")
    print("  python main.py                 启动后台监控")
    print("  python main.py tui             启动 TUI 交互浏览")
    print("  python main.py --list          列出全部历史")
    print("  python main.py --search 关键词  搜索历史")
    print("  python main.py --clear         清空全部历史")
    print("  python main.py --export 路径    导出到文件")


if __name__ == "__main__":
    main()
