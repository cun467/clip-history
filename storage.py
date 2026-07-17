"""JSON 读写、去重、增删查"""

import json
import os
from datetime import datetime
from config import HISTORY_FILE, HISTORY_DIR, MAX_ENTRIES, SNIPPET_LENGTH


def ensure_data_dir():
    """确保数据目录存在"""
    os.makedirs(HISTORY_DIR, exist_ok=True)


def load_history():
    """从 JSON 文件加载历史记录（最新在前）"""
    ensure_data_dir()
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        return []
    except (json.JSONDecodeError, IOError):
        return []


def save_history(entries):
    """保存历史记录到 JSON 文件（不返回写入结果）"""
    ensure_data_dir()
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def add_entry(content, clip_type="text"):
    """
    添加一条剪贴板记录。
    在调用前由调用方重新加载历史，避免覆盖 TUI/CLI 的删改。
    - 去重：如果最新一条内容相同，不重复记录
    - 上限：超过 MAX_ENTRIES 自动删除最早的
    返回 (was_added, entries) — was_added 为 True 表示确实新增了
    """
    entries = load_history()

    # 去重：最新一条内容相同则跳过
    if entries and entries[0].get("content") == content:
        return False, entries

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    snippet = content[:SNIPPET_LENGTH] if len(content) > SNIPPET_LENGTH else content

    entry = {
        "content": content,
        "snippet": snippet,
        "timestamp": now,
        "type": clip_type,
    }

    # 插入到最前面（最新在前）
    entries.insert(0, entry)

    # 超出上限则删除最早的
    if len(entries) > MAX_ENTRIES:
        entries = entries[:MAX_ENTRIES]

    save_history(entries)
    return True, entries


def clear_history():
    """清空全部历史"""
    ensure_data_dir()
    save_history([])


def search_history(keyword):
    """
    搜索历史记录。
    返回匹配的条目列表（匹配 content 或 snippet，不区分大小写）。
    """
    entries = load_history()
    keyword_lower = keyword.lower()
    return [
        e for e in entries
        if keyword_lower in e.get("content", "").lower()
        or keyword_lower in e.get("snippet", "").lower()
    ]


def delete_entry(index):
    """
    删除指定索引的条目（0-based，从最新开始）。
    返回更新后的条目列表。
    """
    entries = load_history()
    if 0 <= index < len(entries):
        entries.pop(index)
        save_history(entries)
    return entries
