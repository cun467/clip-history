"""常量配置"""

import os

# 项目根目录
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))

# 数据目录与文件
HISTORY_DIR = os.path.join(ROOT_DIR, "history")
HISTORY_FILE = os.path.join(HISTORY_DIR, "history.json")

# 监控配置
POLL_INTERVAL = 0.5          # 剪贴板轮询间隔（秒）
MAX_ENTRIES = 500            # 最大记录数

# TUI 配置
PAGE_SIZE = 25               # 每页显示条数
SNIPPET_LENGTH = 100         # 截断片段长度
