#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简易文件搜索工具
基于 Python + tkinter 开发的桌面本地文件搜索工具
"""

import os
import sys
import json
import time
import threading
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import (
    Tk, Frame, Label, Entry, Button, Checkbutton, StringVar, BooleanVar,
    IntVar, LabelFrame, messagebox, filedialog, Menu, Toplevel, scrolledtext
)
from tkinter import ttk


# =============================================================================
# ConfigManager 类 - 配置管理
# =============================================================================
class ConfigManager:
    """配置管理类，负责保存和读取用户配置"""

    CONFIG_FILE = "file_searcher_config.json"

    def __init__(self):
        self.config = {
            "last_path": "",
            "favorite_paths": [],
            "default_settings": {
                "case_sensitive": False,
                "recursive": True,
                "hide_system": True,
                "hide_hidden": False
            }
        }
        self.load_config()

    def load_config(self):
        """从JSON文件加载配置"""
        try:
            if os.path.exists(self.CONFIG_FILE):
                with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    loaded_config = json.load(f)
                    self.config.update(loaded_config)
        except Exception as e:
            print(f"加载配置失败: {e}")

    def save_config(self):
        """保存配置到JSON文件"""
        try:
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置失败: {e}")

    def get_last_path(self):
        """获取上次搜索路径"""
        return self.config.get("last_path", "")

    def set_last_path(self, path):
        """设置上次搜索路径"""
        self.config["last_path"] = path
        self.save_config()

    def get_default_settings(self):
        """获取默认设置"""
        return self.config.get("default_settings", {})

    def add_favorite_path(self, path):
        """添加常用路径"""
        if path and path not in self.config["favorite_paths"]:
            self.config["favorite_paths"].append(path)
            self.save_config()

    def get_favorite_paths(self):
        """获取常用路径列表"""
        return self.config.get("favorite_paths", [])


# =============================================================================
# FileSearcher 类 - 搜索逻辑核心
# =============================================================================
class FileSearcher:
    """文件搜索核心类，负责文件遍历和条件匹配"""

    @staticmethod
    def scan_directory(root_path, recursive=True, hide_system=True, hide_hidden=False):
        """
        扫描目录下的所有文件
        :param root_path: 根目录路径
        :param recursive: 是否递归搜索子文件夹
        :param hide_system: 是否隐藏系统文件夹
        :param hide_hidden: 是否隐藏隐藏文件
        :return: 文件路径生成器
        """
        try:
            if recursive:
                for dirpath, dirnames, filenames in os.walk(root_path):
                    # 过滤系统文件夹
                    if hide_system:
                        dirnames[:] = [d for d in dirnames if not d.startswith('$')]

                    for filename in filenames:
                        file_path = os.path.join(dirpath, filename)

                        # 检查是否为隐藏文件
                        if hide_hidden and FileSearcher._is_hidden(file_path):
                            continue

                        yield file_path
            else:
                for item in os.listdir(root_path):
                    item_path = os.path.join(root_path, item)
                    if os.path.isfile(item_path):
                        # 检查是否为隐藏文件
                        if hide_hidden and FileSearcher._is_hidden(item_path):
                            continue
                        yield item_path
        except PermissionError:
            pass
        except Exception as e:
            print(f"扫描目录出错: {e}")

    @staticmethod
    def _is_hidden(file_path):
        """检查文件是否为隐藏文件"""
        try:
            # Windows 系统
            if sys.platform == 'win32':
                import ctypes
                attribute = ctypes.windll.kernel32.GetFileAttributesW(file_path)
                return attribute != -1 and (attribute & 0x02)
            else:
                # Unix/Linux/Mac
                return os.path.basename(file_path).startswith('.')
        except:
            return False

    @staticmethod
    def is_match_name(file_path, keyword, case_sensitive=False):
        """
        检查文件名是否匹配关键词
        :param file_path: 文件路径
        :param keyword: 搜索关键词
        :param case_sensitive: 是否区分大小写
        :return: 是否匹配
        """
        if not keyword:
            return True

        filename = os.path.basename(file_path)

        if not case_sensitive:
            filename = filename.lower()
            keyword = keyword.lower()

        return keyword in filename

    @staticmethod
    def is_match_extension(file_path, extensions):
        """
        检查文件扩展名是否匹配
        :param file_path: 文件路径
        :param extensions: 扩展名列表，如 ['.txt', '.pdf']
        :return: 是否匹配
        """
        if not extensions:
            return True

        file_ext = os.path.splitext(file_path)[1].lower()
        return file_ext in [ext.lower() for ext in extensions]

    @staticmethod
    def is_match_size(file_path, min_size=None, max_size=None):
        """
        检查文件大小是否在范围内
        :param file_path: 文件路径
        :param min_size: 最小大小（字节）
        :param max_size: 最大大小（字节）
        :return: 是否匹配
        """
        try:
            file_size = os.path.getsize(file_path)

            if min_size is not None and file_size < min_size:
                return False

            if max_size is not None and file_size > max_size:
                return False

            return True
        except:
            return False

    @staticmethod
    def is_match_time(file_path, days=None, start_date=None, end_date=None):
        """
        检查文件修改时间是否在范围内
        :param file_path: 文件路径
        :param days: 最近N天
        :param start_date: 开始日期（datetime对象）
        :param end_date: 结束日期（datetime对象）
        :return: 是否匹配
        """
        try:
            mtime = os.path.getmtime(file_path)
            file_time = datetime.fromtimestamp(mtime)

            if days is not None:
                cutoff_time = datetime.now() - timedelta(days=days)
                return file_time >= cutoff_time

            if start_date is not None and file_time < start_date:
                return False

            if end_date is not None and file_time > end_date:
                return False

            return True
        except:
            return False

    @staticmethod
    def get_file_info(file_path):
        """
        获取文件详细信息
        :param file_path: 文件路径
        :return: 包含文件信息的字典
        """
        try:
            stat = os.stat(file_path)
            filename = os.path.basename(file_path)
            file_ext = os.path.splitext(filename)[1].lower()

            # 格式化文件大小
            size_bytes = stat.st_size
            if size_bytes < 1024:
                size_str = f"{size_bytes} B"
            elif size_bytes < 1024 * 1024:
                size_str = f"{size_bytes / 1024:.2f} KB"
            elif size_bytes < 1024 * 1024 * 1024:
                size_str = f"{size_bytes / (1024 * 1024):.2f} MB"
            else:
                size_str = f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"

            # 格式化修改时间
            mtime = datetime.fromtimestamp(stat.st_mtime)
            time_str = mtime.strftime("%Y-%m-%d %H:%M:%S")

            # 文件类型
            file_types = {
                '.txt': '文本文件', '.doc': 'Word文档', '.docx': 'Word文档',
                '.xls': 'Excel表格', '.xlsx': 'Excel表格', '.ppt': 'PPT演示',
                '.pptx': 'PPT演示', '.pdf': 'PDF文档', '.jpg': '图片',
                '.jpeg': '图片', '.png': '图片', '.gif': '图片', '.bmp': '图片',
                '.mp3': '音频', '.mp4': '视频', '.avi': '视频', '.mkv': '视频',
                '.zip': '压缩包', '.rar': '压缩包', '.7z': '压缩包',
                '.exe': '可执行文件', '.py': 'Python文件', '.java': 'Java文件',
                '.html': '网页文件', '.css': '样式文件', '.js': '脚本文件'
            }
            file_type = file_types.get(file_ext, '其他文件')

            return {
                'name': filename,
                'path': file_path,
                'size': size_str,
                'size_bytes': size_bytes,
                'mtime': time_str,
                'mtime_obj': mtime,
                'type': file_type,
                'extension': file_ext
            }
        except Exception as e:
            return None


# =============================================================================
# ResultTable 类 - 结果表格
# =============================================================================
class ResultTable:
    """结果表格类，封装 Treeview 组件"""

    def __init__(self, parent, on_double_click=None, on_right_click=None):
        self.parent = parent
        self.on_double_click = on_double_click
        self.on_right_click = on_right_click
        self.items = []
        self.sort_column = None
        self.sort_reverse = False

        self._create_widgets()
        self._bind_events()

    def _create_widgets(self):
        """创建表格组件"""
        # 创建Frame容器
        self.frame = Frame(self.parent)
        self.frame.pack(fill="both", expand=True, padx=5, pady=5)

        # 创建Treeview
        columns = ('name', 'path', 'size', 'mtime', 'type')
        self.tree = ttk.Treeview(
            self.frame,
            columns=columns,
            show='headings',
            selectmode='browse'
        )

        # 定义列
        self.tree.heading('name', text='文件名', command=lambda: self.sort_by_column('name'))
        self.tree.heading('path', text='路径', command=lambda: self.sort_by_column('path'))
        self.tree.heading('size', text='大小', command=lambda: self.sort_by_column('size'))
        self.tree.heading('mtime', text='修改时间', command=lambda: self.sort_by_column('mtime'))
        self.tree.heading('type', text='类型', command=lambda: self.sort_by_column('type'))

        self.tree.column('name', width=200, minwidth=100)
        self.tree.column('path', width=300, minwidth=150)
        self.tree.column('size', width=80, minwidth=60, anchor='center')
        self.tree.column('mtime', width=150, minwidth=120, anchor='center')
        self.tree.column('type', width=100, minwidth=80, anchor='center')

        # 滚动条
        self.vsb = ttk.Scrollbar(self.frame, orient="vertical", command=self.tree.yview)
        self.hsb = ttk.Scrollbar(self.frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=self.vsb.set, xscrollcommand=self.hsb.set)

        # 布局
        self.tree.grid(row=0, column=0, sticky='nsew')
        self.vsb.grid(row=0, column=1, sticky='ns')
        self.hsb.grid(row=1, column=0, sticky='ew')

        self.frame.grid_rowconfigure(0, weight=1)
        self.frame.grid_columnconfigure(0, weight=1)

        # 创建右键菜单
        self.context_menu = Menu(self.tree, tearoff=0)
        self.context_menu.add_command(label="打开文件", command=self.open_file)
        self.context_menu.add_command(label="打开所在文件夹", command=self.open_folder)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="复制文件路径", command=self.copy_path)
        self.context_menu.add_command(label="复制选中行信息", command=self.copy_row_info)

    def _bind_events(self):
        """绑定事件"""
        # 双击事件
        self.tree.bind('<Double-1>', self._on_double_click)
        # 右键事件
        self.tree.bind('<Button-3>', self._on_right_click)
        # 键盘事件
        self.tree.bind('<Return>', self._on_double_click)

    def _on_double_click(self, event):
        """双击事件处理"""
        if self.on_double_click:
            item = self.tree.selection()
            if item:
                values = self.tree.item(item[0])['values']
                if values:
                    self.on_double_click(values[1])  # 传递路径

    def _on_right_click(self, event):
        """右键事件处理"""
        # 选择点击的行
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)

    def insert_item(self, file_info):
        """
        插入一行数据
        :param file_info: 文件信息字典
        """
        values = (
            file_info['name'],
            file_info['path'],
            file_info['size'],
            file_info['mtime'],
            file_info['type']
        )
        item_id = self.tree.insert('', 'end', values=values)
        self.items.append({
            'id': item_id,
            'info': file_info,
            'values': values
        })

    def sort_by_column(self, col):
        """
        按列排序
        :param col: 列名
        """
        if self.sort_column == col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = col
            self.sort_reverse = False

        col_index = {'name': 0, 'path': 1, 'size': 2, 'mtime': 3, 'type': 4}[col]

        def sort_key(item):
            value = item['values'][col_index]
            if col == 'size':
                return item['info']['size_bytes']
            elif col == 'mtime':
                return item['info']['mtime_obj']
            else:
                return str(value).lower()

        self.items.sort(key=sort_key, reverse=self.sort_reverse)

        # 重新插入排序后的数据
        for item in self.tree.get_children():
            self.tree.delete(item)

        for item in self.items:
            self.tree.insert('', 'end', values=item['values'])

    def clear(self):
        """清空表格"""
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.items = []

    def get_selected_path(self):
        """获取选中项的文件路径"""
        item = self.tree.selection()
        if item:
            values = self.tree.item(item[0])['values']
            if values:
                return values[1]
        return None

    def open_file(self):
        """打开选中的文件"""
        path = self.get_selected_path()
        if path and os.path.exists(path):
            try:
                if sys.platform == 'win32':
                    os.startfile(path)
                elif sys.platform == 'darwin':
                    subprocess.run(['open', path])
                else:
                    subprocess.run(['xdg-open', path])
            except Exception as e:
                messagebox.showerror("错误", f"无法打开文件: {e}")

    def open_folder(self):
        """打开选中文件所在的文件夹"""
        path = self.get_selected_path()
        if path and os.path.exists(path):
            folder = os.path.dirname(path)
            try:
                if sys.platform == 'win32':
                    subprocess.run(['explorer', '/select,', path])
                elif sys.platform == 'darwin':
                    subprocess.run(['open', folder])
                else:
                    subprocess.run(['xdg-open', folder])
            except Exception as e:
                messagebox.showerror("错误", f"无法打开文件夹: {e}")

    def copy_path(self):
        """复制文件路径到剪贴板"""
        path = self.get_selected_path()
        if path:
            self._copy_to_clipboard(path)

    def copy_row_info(self):
        """复制选中行的完整信息"""
        item = self.tree.selection()
        if item:
            values = self.tree.item(item[0])['values']
            if values:
                info = f"文件名: {values[0]}\n路径: {values[1]}\n大小: {values[2]}\n修改时间: {values[3]}\n类型: {values[4]}"
                self._copy_to_clipboard(info)

    def _copy_to_clipboard(self, text):
        """复制文本到剪贴板"""
        try:
            import pyperclip
            pyperclip.copy(text)
        except ImportError:
            # 如果没有pyperclip，使用tkinter的clipboard
            self.parent.clipboard_clear()
            self.parent.clipboard_append(text)
            self.parent.update()

    def export_to_txt(self, filename):
        """导出结果到TXT文件"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("文件搜索结果\n")
                f.write("=" * 80 + "\n\n")
                for item in self.items:
                    info = item['info']
                    f.write(f"文件名: {info['name']}\n")
                    f.write(f"路径: {info['path']}\n")
                    f.write(f"大小: {info['size']}\n")
                    f.write(f"修改时间: {info['mtime']}\n")
                    f.write(f"类型: {info['type']}\n")
                    f.write("-" * 40 + "\n")
            return True
        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {e}")
            return False

    def export_to_csv(self, filename):
        """导出结果到CSV文件"""
        try:
            import csv
            with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(['文件名', '路径', '大小', '修改时间', '类型'])
                for item in self.items:
                    info = item['info']
                    writer.writerow([
                        info['name'],
                        info['path'],
                        info['size'],
                        info['mtime'],
                        info['type']
                    ])
            return True
        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {e}")
            return False


# =============================================================================
# SearchWorker 类 - 搜索线程
# =============================================================================
class SearchWorker(threading.Thread):
    """搜索工作线程，在后台执行文件搜索"""

    def __init__(self, searcher, callback, finished_callback=None):
        """
        :param searcher: FileSearcher 实例
        :param callback: 找到匹配文件时的回调函数
        :param finished_callback: 搜索完成时的回调函数
        """
        super().__init__(daemon=True)
        self.searcher = searcher
        self.callback = callback
        self.finished_callback = finished_callback
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.pause_event.set()

        # 搜索条件
        self.root_path = ""
        self.keyword = ""
        self.extensions = []
        self.case_sensitive = False
        self.recursive = True
        self.hide_system = True
        self.hide_hidden = False
        self.min_size = None
        self.max_size = None
        self.time_range = None

        # 统计
        self.scanned_count = 0
        self.matched_count = 0
        self.start_time = None

    def set_search_params(self, **kwargs):
        """设置搜索参数"""
        self.root_path = kwargs.get('root_path', '')
        self.keyword = kwargs.get('keyword', '')
        self.extensions = kwargs.get('extensions', [])
        self.case_sensitive = kwargs.get('case_sensitive', False)
        self.recursive = kwargs.get('recursive', True)
        self.hide_system = kwargs.get('hide_system', True)
        self.hide_hidden = kwargs.get('hide_hidden', False)
        self.min_size = kwargs.get('min_size')
        self.max_size = kwargs.get('max_size')
        self.time_range = kwargs.get('time_range')

    def run(self):
        """执行搜索"""
        self.start_time = time.time()
        self.scanned_count = 0
        self.matched_count = 0

        try:
            if not os.path.exists(self.root_path):
                if self.finished_callback:
                    self.finished_callback(error="路径不存在")
                return

            for file_path in FileSearcher.scan_directory(
                self.root_path,
                self.recursive,
                self.hide_system,
                self.hide_hidden
            ):
                if self.stop_event.is_set():
                    break

                self.pause_event.wait()

                self.scanned_count += 1

                # 检查文件名匹配
                if not FileSearcher.is_match_name(file_path, self.keyword, self.case_sensitive):
                    continue

                # 检查扩展名匹配
                if not FileSearcher.is_match_extension(file_path, self.extensions):
                    continue

                # 检查大小匹配
                if not FileSearcher.is_match_size(file_path, self.min_size, self.max_size):
                    continue

                # 检查时间匹配
                if self.time_range:
                    if not FileSearcher.is_match_time(file_path, **self.time_range):
                        continue

                # 获取文件信息并回调
                file_info = FileSearcher.get_file_info(file_path)
                if file_info:
                    self.matched_count += 1
                    if self.callback:
                        self.callback(file_info, self.scanned_count, self.matched_count)

        except Exception as e:
            if self.finished_callback:
                self.finished_callback(error=str(e))
            return

        elapsed = time.time() - self.start_time
        if self.finished_callback:
            self.finished_callback(
                scanned=self.scanned_count,
                matched=self.matched_count,
                elapsed=elapsed
            )

    def stop(self):
        """停止搜索"""
        self.stop_event.set()

    def pause(self):
        """暂停搜索"""
        self.pause_event.clear()

    def resume(self):
        """恢复搜索"""
        self.pause_event.set()


# =============================================================================
# MainWindow 类 - 主窗口
# =============================================================================
class MainWindow(Tk):
    """主窗口类"""

    def __init__(self):
        super().__init__()

        self.title("简易文件搜索工具")
        self.geometry("1000x700")
        self.minsize(800, 600)

        # 配置管理
        self.config_manager = ConfigManager()

        # 搜索线程
        self.search_worker = None

        # 创建界面
        self._create_variables()
        self._create_widgets()
        self._bind_events()

        # 加载上次路径
        last_path = self.config_manager.get_last_path()
        if last_path and os.path.exists(last_path):
            self.path_var.set(last_path)

    def _create_variables(self):
        """创建变量"""
        self.path_var = StringVar()
        self.keyword_var = StringVar()
        self.extension_var = StringVar()
        self.case_sensitive_var = BooleanVar(value=False)
        self.recursive_var = BooleanVar(value=True)
        self.hide_system_var = BooleanVar(value=True)
        self.hide_hidden_var = BooleanVar(value=False)
        self.min_size_var = StringVar()
        self.max_size_var = StringVar()
        self.size_unit_var = StringVar(value="MB")
        self.time_range_var = StringVar(value="全部")

    def _create_widgets(self):
        """创建界面组件"""
        # 顶部路径选择区
        self._create_path_section()

        # 搜索条件区
        self._create_search_section()

        # 高级筛选区
        self._create_advanced_section()

        # 操作按钮区
        self._create_button_section()

        # 结果表格区
        self._create_result_section()

        # 底部状态栏
        self._create_status_section()

    def _create_path_section(self):
        """创建路径选择区"""
        path_frame = Frame(self, relief="groove", bd=1)
        path_frame.pack(fill="x", padx=10, pady=5)

        Label(path_frame, text="搜索路径:", font=("Microsoft YaHei", 10)).pack(side="left", padx=5, pady=5)

        Entry(path_frame, textvariable=self.path_var, font=("Microsoft YaHei", 10)).pack(
            side="left", fill="x", expand=True, padx=5, pady=5
        )

        Button(path_frame, text="浏览...", command=self._browse_folder, font=("Microsoft YaHei", 9)).pack(
            side="left", padx=5, pady=5
        )

        Button(path_frame, text="常用路径 ▼", command=self._show_favorite_menu, font=("Microsoft YaHei", 9)).pack(
            side="left", padx=5, pady=5
        )

    def _create_search_section(self):
        """创建搜索条件区"""
        search_frame = Frame(self, relief="groove", bd=1)
        search_frame.pack(fill="x", padx=10, pady=5)

        # 关键词
        Label(search_frame, text="关键词:", font=("Microsoft YaHei", 10)).grid(
            row=0, column=0, sticky="w", padx=5, pady=5
        )
        Entry(search_frame, textvariable=self.keyword_var, font=("Microsoft YaHei", 10)).grid(
            row=0, column=1, sticky="ew", padx=5, pady=5
        )

        # 文件后缀
        Label(search_frame, text="文件后缀:", font=("Microsoft YaHei", 10)).grid(
            row=0, column=2, sticky="w", padx=5, pady=5
        )
        Entry(search_frame, textvariable=self.extension_var, font=("Microsoft YaHei", 10)).grid(
            row=0, column=3, sticky="ew", padx=5, pady=5
        )
        Label(search_frame, text="(多个用空格分隔,如: .txt .pdf)", font=("Microsoft YaHei", 8), fg="gray").grid(
            row=0, column=4, sticky="w", padx=5, pady=5
        )

        # 复选框
        cb_frame = Frame(search_frame)
        cb_frame.grid(row=1, column=0, columnspan=5, sticky="w", padx=5, pady=5)

        Checkbutton(cb_frame, text="区分大小写", variable=self.case_sensitive_var, font=("Microsoft YaHei", 9)).pack(
            side="left", padx=10
        )
        Checkbutton(cb_frame, text="递归子文件夹", variable=self.recursive_var, font=("Microsoft YaHei", 9)).pack(
            side="left", padx=10
        )
        Checkbutton(cb_frame, text="隐藏系统文件夹", variable=self.hide_system_var, font=("Microsoft YaHei", 9)).pack(
            side="left", padx=10
        )
        Checkbutton(cb_frame, text="隐藏隐藏文件", variable=self.hide_hidden_var, font=("Microsoft YaHei", 9)).pack(
            side="left", padx=10
        )

        search_frame.columnconfigure(1, weight=1)
        search_frame.columnconfigure(3, weight=1)

    def _create_advanced_section(self):
        """创建高级筛选区"""
        adv_frame = LabelFrame(self, text="高级筛选", font=("Microsoft YaHei", 10))
        adv_frame.pack(fill="x", padx=10, pady=5)

        # 文件大小
        Label(adv_frame, text="文件大小:", font=("Microsoft YaHei", 9)).grid(
            row=0, column=0, sticky="w", padx=5, pady=5
        )
        Label(adv_frame, text="最小", font=("Microsoft YaHei", 9)).grid(row=0, column=1, padx=2)
        Entry(adv_frame, textvariable=self.min_size_var, width=8, font=("Microsoft YaHei", 9)).grid(row=0, column=2, padx=2)
        Label(adv_frame, text="-", font=("Microsoft YaHei", 9)).grid(row=0, column=3)
        Label(adv_frame, text="最大", font=("Microsoft YaHei", 9)).grid(row=0, column=4, padx=2)
        Entry(adv_frame, textvariable=self.max_size_var, width=8, font=("Microsoft YaHei", 9)).grid(row=0, column=5, padx=2)
        ttk.Combobox(adv_frame, textvariable=self.size_unit_var, values=["B", "KB", "MB", "GB"], width=5, state="readonly").grid(
            row=0, column=6, padx=5
        )
        Label(adv_frame, text="(留空表示不限制)", font=("Microsoft YaHei", 8), fg="gray").grid(
            row=0, column=7, sticky="w", padx=5
        )

        # 时间范围
        Label(adv_frame, text="修改时间:", font=("Microsoft YaHei", 9)).grid(
            row=1, column=0, sticky="w", padx=5, pady=5
        )
        time_combo = ttk.Combobox(
            adv_frame,
            textvariable=self.time_range_var,
            values=["全部", "最近1天", "最近7天", "最近30天", "最近90天"],
            width=15,
            state="readonly"
        )
        time_combo.grid(row=1, column=1, columnspan=3, sticky="w", padx=5, pady=5)

    def _create_button_section(self):
        """创建操作按钮区"""
        btn_frame = Frame(self)
        btn_frame.pack(fill="x", padx=10, pady=5)

        self.start_btn = Button(
            btn_frame,
            text="开始搜索",
            command=self._start_search,
            bg="#4CAF50",
            fg="white",
            font=("Microsoft YaHei", 10, "bold"),
            width=12
        )
        self.start_btn.pack(side="left", padx=5)

        self.stop_btn = Button(
            btn_frame,
            text="停止搜索",
            command=self._stop_search,
            bg="#f44336",
            fg="white",
            font=("Microsoft YaHei", 10, "bold"),
            width=12,
            state="disabled"
        )
        self.stop_btn.pack(side="left", padx=5)

        Button(
            btn_frame,
            text="清空结果",
            command=self._clear_results,
            font=("Microsoft YaHei", 10),
            width=12
        ).pack(side="left", padx=5)

        Button(
            btn_frame,
            text="导出结果",
            command=self._export_results,
            font=("Microsoft YaHei", 10),
            width=12
        ).pack(side="left", padx=5)

        Button(
            btn_frame,
            text="添加到常用",
            command=self._add_to_favorite,
            font=("Microsoft YaHei", 10),
            width=12
        ).pack(side="left", padx=5)

    def _create_result_section(self):
        """创建结果表格区"""
        self.result_table = ResultTable(
            self,
            on_double_click=self._open_file,
            on_right_click=None
        )

    def _create_status_section(self):
        """创建底部状态栏"""
        self.status_frame = Frame(self, relief="sunken", bd=1)
        self.status_frame.pack(fill="x", side="bottom", padx=10, pady=5)

        self.status_label = Label(self.status_frame, text="就绪", font=("Microsoft YaHei", 9))
        self.status_label.pack(side="left", padx=10, pady=3)

        self.stats_label = Label(self.status_frame, text="", font=("Microsoft YaHei", 9))
        self.stats_label.pack(side="right", padx=10, pady=3)

    def _bind_events(self):
        """绑定事件"""
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _browse_folder(self):
        """浏览文件夹"""
        folder = filedialog.askdirectory()
        if folder:
            self.path_var.set(folder)

    def _show_favorite_menu(self):
        """显示常用路径菜单"""
        menu = Menu(self, tearoff=0)
        favorites = self.config_manager.get_favorite_paths()

        if favorites:
            for path in favorites:
                menu.add_command(label=path, command=lambda p=path: self.path_var.set(p))
        else:
            menu.add_command(label="暂无常用路径", state="disabled")

        menu.add_separator()
        menu.add_command(label="管理常用路径...", command=self._manage_favorites)

        # 显示菜单
        try:
            menu.tk_popup(self.winfo_pointerx(), self.winfo_pointery())
        finally:
            menu.grab_release()

    def _manage_favorites(self):
        """管理常用路径"""
        dialog = Toplevel(self)
        dialog.title("管理常用路径")
        dialog.geometry("400x300")
        dialog.transient(self)
        dialog.grab_set()

        listbox_frame = Frame(dialog)
        listbox_frame.pack(fill="both", expand=True, padx=10, pady=10)

        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side="right", fill="y")

        listbox = ttk.Treeview(listbox_frame, columns=('path',), show='headings', yscrollcommand=scrollbar.set)
        listbox.heading('path', text='路径')
        listbox.column('path', width=350)
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=listbox.yview)

        # 加载数据
        favorites = self.config_manager.get_favorite_paths()
        for path in favorites:
            listbox.insert('', 'end', values=(path,))

        def delete_selected():
            selected = listbox.selection()
            if selected:
                for item in selected:
                    listbox.delete(item)

        def save_changes():
            new_favorites = []
            for item in listbox.get_children():
                values = listbox.item(item)['values']
                if values:
                    new_favorites.append(values[0])
            self.config_manager.config['favorite_paths'] = new_favorites
            self.config_manager.save_config()
            dialog.destroy()

        btn_frame = Frame(dialog)
        btn_frame.pack(fill="x", padx=10, pady=5)

        Button(btn_frame, text="删除选中", command=delete_selected).pack(side="left", padx=5)
        Button(btn_frame, text="保存", command=save_changes).pack(side="right", padx=5)
        Button(btn_frame, text="取消", command=dialog.destroy).pack(side="right", padx=5)

    def _add_to_favorite(self):
        """添加当前路径到常用"""
        path = self.path_var.get()
        if path and os.path.exists(path):
            self.config_manager.add_favorite_path(path)
            messagebox.showinfo("提示", "已添加到常用路径")
        else:
            messagebox.showwarning("警告", "请先选择有效的路径")

    def _parse_size(self, size_str):
        """解析大小字符串为字节数"""
        if not size_str:
            return None
        try:
            size = float(size_str)
            unit = self.size_unit_var.get()
            multipliers = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}
            return int(size * multipliers.get(unit, 1))
        except ValueError:
            return None

    def _get_time_range(self):
        """获取时间范围参数"""
        time_range_str = self.time_range_var.get()
        if time_range_str == "全部":
            return None
        elif time_range_str == "最近1天":
            return {'days': 1}
        elif time_range_str == "最近7天":
            return {'days': 7}
        elif time_range_str == "最近30天":
            return {'days': 30}
        elif time_range_str == "最近90天":
            return {'days': 90}
        return None

    def _start_search(self):
        """开始搜索"""
        root_path = self.path_var.get().strip()

        if not root_path:
            messagebox.showwarning("警告", "请选择搜索路径")
            return

        if not os.path.exists(root_path):
            messagebox.showwarning("警告", "路径不存在")
            return

        # 保存路径
        self.config_manager.set_last_path(root_path)

        # 清空之前的结果
        self.result_table.clear()

        # 解析扩展名
        ext_str = self.extension_var.get().strip()
        extensions = [e.strip() for e in ext_str.split() if e.strip()] if ext_str else []

        # 解析大小
        min_size = self._parse_size(self.min_size_var.get().strip())
        max_size = self._parse_size(self.max_size_var.get().strip())

        # 获取时间范围
        time_range = self._get_time_range()

        # 创建并启动搜索线程
        self.search_worker = SearchWorker(
            FileSearcher(),
            callback=self._on_search_result,
            finished_callback=self._on_search_finished
        )

        self.search_worker.set_search_params(
            root_path=root_path,
            keyword=self.keyword_var.get().strip(),
            extensions=extensions,
            case_sensitive=self.case_sensitive_var.get(),
            recursive=self.recursive_var.get(),
            hide_system=self.hide_system_var.get(),
            hide_hidden=self.hide_hidden_var.get(),
            min_size=min_size,
            max_size=max_size,
            time_range=time_range
        )

        self.search_worker.start()

        # 更新UI状态
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_label.config(text="正在搜索...")
        self.stats_label.config(text="已扫描: 0 | 匹配: 0")

    def _stop_search(self):
        """停止搜索"""
        if self.search_worker and self.search_worker.is_alive():
            self.search_worker.stop()
            self.status_label.config(text="已停止")

    def _clear_results(self):
        """清空结果"""
        self.result_table.clear()
        self.status_label.config(text="就绪")
        self.stats_label.config(text="")

    def _export_results(self):
        """导出结果"""
        if not self.result_table.items:
            messagebox.showwarning("警告", "没有可导出的结果")
            return

        filetypes = [
            ("文本文件", "*.txt"),
            ("CSV文件", "*.csv"),
            ("所有文件", "*.*")
        ]
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=filetypes
        )

        if filename:
            if filename.endswith('.csv'):
                if self.result_table.export_to_csv(filename):
                    messagebox.showinfo("提示", f"已导出到: {filename}")
            else:
                if self.result_table.export_to_txt(filename):
                    messagebox.showinfo("提示", f"已导出到: {filename}")

    def _on_search_result(self, file_info, scanned, matched):
        """搜索结果的回调函数"""
        # 在主线程中更新UI
        self.after(0, lambda: self._update_result_ui(file_info, scanned, matched))

    def _update_result_ui(self, file_info, scanned, matched):
        """更新结果UI"""
        self.result_table.insert_item(file_info)
        self.stats_label.config(text=f"已扫描: {scanned} | 匹配: {matched}")
        self.status_label.config(text="正在搜索...")

    def _on_search_finished(self, scanned=0, matched=0, elapsed=0, error=None):
        """搜索完成的回调函数"""
        self.after(0, lambda: self._update_finished_ui(scanned, matched, elapsed, error))

    def _update_finished_ui(self, scanned, matched, elapsed, error):
        """更新完成后的UI"""
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")

        if error:
            self.status_label.config(text=f"错误: {error}")
        else:
            self.status_label.config(text="搜索完成")
            self.stats_label.config(
                text=f"已扫描: {scanned} | 匹配: {matched} | 耗时: {elapsed:.2f}秒"
            )

    def _open_file(self, path):
        """打开文件"""
        if path and os.path.exists(path):
            try:
                if sys.platform == 'win32':
                    os.startfile(path)
                elif sys.platform == 'darwin':
                    subprocess.run(['open', path])
                else:
                    subprocess.run(['xdg-open', path])
            except Exception as e:
                messagebox.showerror("错误", f"无法打开文件: {e}")

    def _on_close(self):
        """关闭窗口"""
        if self.search_worker and self.search_worker.is_alive():
            self.search_worker.stop()
            self.search_worker.join(timeout=1)
        self.destroy()


# =============================================================================
# 主程序入口
# =============================================================================
def main():
    """主函数"""
    app = MainWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
