import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import os
import json
import time
import subprocess
import platform
from datetime import datetime, timedelta
from pathlib import Path

try:
    import pyperclip
    PYPERCLIP_AVAILABLE = True
except ImportError:
    PYPERCLIP_AVAILABLE = False


class ConfigManager:
    def __init__(self, config_file="search_config.json"):
        self.config_file = config_file
        self.config = self.load_config()

    def load_config(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return {
            "last_path": "",
            "favorite_paths": [],
            "case_sensitive": False,
            "recursive": True,
            "show_hidden": False
        }

    def save_config(self):
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except:
            pass

    def get_last_path(self):
        return self.config.get("last_path", "")

    def set_last_path(self, path):
        self.config["last_path"] = path
        self.save_config()

    def add_favorite(self, path):
        if path not in self.config["favorite_paths"]:
            self.config["favorite_paths"].append(path)
            self.save_config()


class FileSearcher:
    def __init__(self):
        self.stop_flag = False

    def scan_directory(self, root_path, recursive=True, show_hidden=False):
        root_path = Path(root_path)
        if not root_path.exists():
            return
        
        try:
            for entry in root_path.iterdir():
                if self.stop_flag:
                    return
                
                if not show_hidden and self.is_hidden(entry):
                    continue
                
                yield entry
                
                if recursive and entry.is_dir():
                    yield from self.scan_directory(entry, recursive, show_hidden)
        except PermissionError:
            pass

    def is_hidden(self, path):
        name = path.name
        if name.startswith('.'):
            return True
        if platform.system() == 'Windows':
            try:
                import ctypes
                attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
                return attrs & 2 != 0
            except:
                pass
        return False

    def is_match_name(self, file_path, keyword, case_sensitive=False, extensions=None):
        name = file_path.name
        if not case_sensitive:
            name = name.lower()
            keyword = keyword.lower()
        
        if keyword and keyword not in name:
            return False
        
        if extensions:
            suffix = file_path.suffix.lower()
            if suffix not in extensions:
                return False
        
        return True

    def is_match_size(self, file_path, min_size=None, max_size=None):
        try:
            size = file_path.stat().st_size
            if min_size is not None and size < min_size:
                return False
            if max_size is not None and size > max_size:
                return False
            return True
        except:
            return False

    def is_match_time(self, file_path, time_range):
        try:
            mtime = file_path.stat().st_mtime
            file_time = datetime.fromtimestamp(mtime)
            now = datetime.now()
            
            if time_range == "1d":
                return file_time >= now - timedelta(days=1)
            elif time_range == "7d":
                return file_time >= now - timedelta(days=7)
            elif time_range == "30d":
                return file_time >= now - timedelta(days=30)
            elif time_range == "custom":
                pass
            return True
        except:
            return False

    def get_file_info(self, file_path):
        try:
            stat = file_path.stat()
            size = stat.st_size
            mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            return {
                "name": file_path.name,
                "path": str(file_path),
                "size": size,
                "size_str": self.format_size(size),
                "mtime": mtime,
                "type": file_path.suffix.lower() if file_path.is_file() else "文件夹"
            }
        except:
            return None

    def format_size(self, size):
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size/1024:.1f} KB"
        else:
            return f"{size/(1024*1024):.1f} MB"


class SearchWorker(threading.Thread):
    def __init__(self, root_path, keyword, extensions, case_sensitive, recursive, 
                 show_hidden, min_size, max_size, time_range, callback, progress_callback):
        super().__init__()
        self.root_path = root_path
        self.keyword = keyword
        self.extensions = extensions
        self.case_sensitive = case_sensitive
        self.recursive = recursive
        self.show_hidden = show_hidden
        self.min_size = min_size
        self.max_size = max_size
        self.time_range = time_range
        self.callback = callback
        self.progress_callback = progress_callback
        self.stop_flag = False
        self.searcher = FileSearcher()
        self.daemon = True

    def run(self):
        self.search_files()

    def search_files(self):
        count = 0
        matched = 0
        start_time = time.time()
        
        for entry in self.searcher.scan_directory(self.root_path, self.recursive, self.show_hidden):
            if self.stop_flag:
                break
            
            count += 1
            if count % 100 == 0:
                elapsed = time.time() - start_time
                self.progress_callback(count, matched, elapsed, "searching")
            
            if entry.is_file():
                if self.match_condition(entry):
                    matched += 1
                    info = self.searcher.get_file_info(entry)
                    if info:
                        self.callback(info)
        
        elapsed = time.time() - start_time
        self.progress_callback(count, matched, elapsed, "finished")

    def match_condition(self, file_path):
        if not self.searcher.is_match_name(file_path, self.keyword, self.case_sensitive, self.extensions):
            return False
        if not self.searcher.is_match_size(file_path, self.min_size, self.max_size):
            return False
        if not self.searcher.is_match_time(file_path, self.time_range):
            return False
        return True

    def stop(self):
        self.stop_flag = True
        self.searcher.stop_flag = True


class ResultTable:
    def __init__(self, parent):
        self.parent = parent
        self.tree = None
        self.sort_column = None
        self.sort_reverse = False
        self.create_widgets()

    def create_widgets(self):
        columns = ("name", "path", "size", "mtime", "type")
        self.tree = ttk.Treeview(self.parent, columns=columns, show="headings", height=15)
        
        self.tree.heading("name", text="文件名", command=lambda: self.sort_by_column("name"))
        self.tree.heading("path", text="路径", command=lambda: self.sort_by_column("path"))
        self.tree.heading("size", text="大小", command=lambda: self.sort_by_column("size"))
        self.tree.heading("mtime", text="修改时间", command=lambda: self.sort_by_column("mtime"))
        self.tree.heading("type", text="类型", command=lambda: self.sort_by_column("type"))
        
        self.tree.column("name", width=200)
        self.tree.column("path", width=300)
        self.tree.column("size", width=80, anchor="e")
        self.tree.column("mtime", width=120)
        self.tree.column("type", width=80)
        
        vsb = ttk.Scrollbar(self.parent, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self.parent, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        
        self.parent.grid_rowconfigure(0, weight=1)
        self.parent.grid_columnconfigure(0, weight=1)
        
        self.tree.bind("<Double-1>", self.on_double_click)
        self.create_context_menu()

    def create_context_menu(self):
        self.menu = tk.Menu(self.parent, tearoff=0)
        self.menu.add_command(label="打开文件", command=self.open_file)
        self.menu.add_command(label="打开所在文件夹", command=self.open_folder)
        self.menu.add_command(label="复制文件路径", command=self.copy_path)
        self.menu.add_command(label="复制选中行信息", command=self.copy_row_info)
        self.tree.bind("<Button-3>", self.show_context_menu)

    def show_context_menu(self, event):
        selection = self.tree.selection()
        if selection:
            try:
                self.menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.menu.grab_release()

    def insert_item(self, info):
        self.tree.insert("", "end", values=(
            info["name"],
            info["path"],
            info["size_str"],
            info["mtime"],
            info["type"]
        ))

    def sort_by_column(self, column):
        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = False
        
        items = [(self.tree.set(k, column), k) for k in self.tree.get_children('')]
        
        if column == "size":
            items.sort(key=lambda x: self.parse_size(x[0]), reverse=self.sort_reverse)
        else:
            items.sort(reverse=self.sort_reverse)
        
        for index, (val, k) in enumerate(items):
            self.tree.move(k, '', index)

    def parse_size(self, size_str):
        try:
            num, unit = size_str.split()
            num = float(num)
            if unit == "KB":
                return num * 1024
            elif unit == "MB":
                return num * 1024 * 1024
            return num
        except:
            return 0

    def clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def on_double_click(self, event):
        self.open_file()

    def open_file(self):
        selection = self.tree.selection()
        if not selection:
            return
        item = selection[0]
        path = self.tree.item(item)["values"][1]
        try:
            if platform.system() == 'Windows':
                os.startfile(path)
            elif platform.system() == 'Darwin':
                subprocess.run(['open', path])
            else:
                subprocess.run(['xdg-open', path])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件: {e}")

    def open_folder(self):
        selection = self.tree.selection()
        if not selection:
            return
        item = selection[0]
        path = self.tree.item(item)["values"][1]
        folder = os.path.dirname(path)
        try:
            if platform.system() == 'Windows':
                subprocess.run(['explorer', folder])
            elif platform.system() == 'Darwin':
                subprocess.run(['open', folder])
            else:
                subprocess.run(['xdg-open', folder])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件夹: {e}")

    def copy_path(self):
        selection = self.tree.selection()
        if not selection:
            return
        item = selection[0]
        path = self.tree.item(item)["values"][1]
        if PYPERCLIP_AVAILABLE:
            pyperclip.copy(path)
        else:
            self.parent.clipboard_clear()
            self.parent.clipboard_append(path)

    def copy_row_info(self):
        selection = self.tree.selection()
        if not selection:
            return
        item = selection[0]
        values = self.tree.item(item)["values"]
        text = f"文件名: {values[0]}\n路径: {values[1]}\n大小: {values[2]}\n修改时间: {values[3]}\n类型: {values[4]}"
        if PYPERCLIP_AVAILABLE:
            pyperclip.copy(text)
        else:
            self.parent.clipboard_clear()
            self.parent.clipboard_append(text)


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("简易文件搜索工具")
        self.geometry("1000x700")
        self.minsize(800, 600)
        
        self.config_manager = ConfigManager()
        self.search_worker = None
        self.result_table = None
        
        self.create_widgets()
        self.bind_events()
        
        last_path = self.config_manager.get_last_path()
        if last_path:
            self.path_var.set(last_path)
        
        self.style = ttk.Style()
        self.style.theme_use('clam')

    def create_widgets(self):
        main_frame = ttk.Frame(self, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        self.create_path_frame(main_frame)
        self.create_search_frame(main_frame)
        self.create_advanced_frame(main_frame)
        self.create_button_frame(main_frame)
        self.create_result_frame(main_frame)
        self.create_status_bar(main_frame)

    def create_path_frame(self, parent):
        path_frame = ttk.LabelFrame(parent, text="搜索路径", padding="5")
        path_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5)
        path_frame.grid_columnconfigure(1, weight=1)
        
        ttk.Label(path_frame, text="搜索路径:").grid(row=0, column=0, padx=5, pady=5)
        
        self.path_var = tk.StringVar()
        ttk.Entry(path_frame, textvariable=self.path_var, width=80).grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        
        ttk.Button(path_frame, text="浏览", command=self.browse_folder).grid(row=0, column=2, padx=5, pady=5)

    def create_search_frame(self, parent):
        search_frame = ttk.LabelFrame(parent, text="搜索条件", padding="5")
        search_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=5)
        search_frame.grid_columnconfigure(1, weight=1)
        
        ttk.Label(search_frame, text="关键词:").grid(row=0, column=0, padx=5, pady=5)
        self.keyword_var = tk.StringVar()
        ttk.Entry(search_frame, textvariable=self.keyword_var, width=30).grid(row=0, column=1, padx=5, pady=5, sticky="w")
        
        ttk.Label(search_frame, text="文件后缀:").grid(row=0, column=2, padx=5, pady=5)
        self.extension_var = tk.StringVar()
        ttk.Entry(search_frame, textvariable=self.extension_var, width=20).grid(row=0, column=3, padx=5, pady=5)
        ttk.Label(search_frame, text="(如: .txt .pdf)").grid(row=0, column=4, padx=5, pady=5)
        
        self.case_sensitive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(search_frame, text="区分大小写", variable=self.case_sensitive_var).grid(row=1, column=0, padx=5, pady=5)
        
        self.recursive_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(search_frame, text="递归搜索子文件夹", variable=self.recursive_var).grid(row=1, column=1, padx=5, pady=5, sticky="w")
        
        self.show_hidden_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(search_frame, text="显示隐藏文件", variable=self.show_hidden_var).grid(row=1, column=2, padx=5, pady=5)

    def create_advanced_frame(self, parent):
        advanced_frame = ttk.LabelFrame(parent, text="高级筛选", padding="5")
        advanced_frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=5)
        
        ttk.Label(advanced_frame, text="文件大小:").grid(row=0, column=0, padx=5, pady=5)
        self.min_size_var = tk.StringVar()
        ttk.Entry(advanced_frame, textvariable=self.min_size_var, width=10).grid(row=0, column=1, padx=5, pady=5)
        ttk.Label(advanced_frame, text="-").grid(row=0, column=2, padx=5, pady=5)
        self.max_size_var = tk.StringVar()
        ttk.Entry(advanced_frame, textvariable=self.max_size_var, width=10).grid(row=0, column=3, padx=5, pady=5)
        ttk.Label(advanced_frame, text="(KB)").grid(row=0, column=4, padx=5, pady=5)
        
        ttk.Label(advanced_frame, text="修改时间:").grid(row=0, column=5, padx=20, pady=5)
        self.time_range_var = tk.StringVar(value="all")
        time_combo = ttk.Combobox(advanced_frame, textvariable=self.time_range_var, state="readonly", width=15)
        time_combo['values'] = ('全部', '最近1天', '最近7天', '最近30天', '自定义')
        time_combo.grid(row=0, column=6, padx=5, pady=5)

    def create_button_frame(self, parent):
        button_frame = ttk.Frame(parent, padding="5")
        button_frame.grid(row=3, column=0, columnspan=2, sticky="ew", pady=5)
        
        ttk.Button(button_frame, text="开始搜索", command=self.start_search, style="Accent.TButton").pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="停止搜索", command=self.stop_search).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="清空结果", command=self.clear_result).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="导出结果", command=self.export_result).pack(side=tk.LEFT, padx=5)

    def create_result_frame(self, parent):
        result_frame = ttk.LabelFrame(parent, text="搜索结果", padding="5")
        result_frame.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=5)
        result_frame.grid_rowconfigure(0, weight=1)
        result_frame.grid_columnconfigure(0, weight=1)
        
        self.result_table = ResultTable(result_frame)

    def create_status_bar(self, parent):
        self.status_var = tk.StringVar(value="就绪")
        self.status_bar = ttk.Label(parent, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.grid(row=5, column=0, columnspan=2, sticky="ew", pady=5)

    def bind_events(self):
        self.bind("<Return>", lambda e: self.start_search())
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def browse_folder(self):
        folder = filedialog.askdirectory(initialdir=self.path_var.get() or os.path.expanduser("~"))
        if folder:
            self.path_var.set(folder)
            self.config_manager.set_last_path(folder)

    def start_search(self):
        root_path = self.path_var.get().strip()
        if not root_path or not os.path.exists(root_path):
            messagebox.showerror("错误", "请选择有效的搜索路径")
            return
        
        self.clear_result()
        
        keyword = self.keyword_var.get().strip()
        extensions = self.parse_extensions()
        case_sensitive = self.case_sensitive_var.get()
        recursive = self.recursive_var.get()
        show_hidden = self.show_hidden_var.get()
        min_size, max_size = self.parse_size()
        time_range = self.parse_time_range()
        
        self.search_worker = SearchWorker(
            root_path, keyword, extensions, case_sensitive, recursive,
            show_hidden, min_size, max_size, time_range,
            self.on_result_found, self.update_status
        )
        self.search_worker.start()
        self.status_var.set("正在搜索...")

    def parse_extensions(self):
        ext_str = self.extension_var.get().strip().lower()
        if not ext_str:
            return None
        exts = ext_str.split()
        result = []
        for ext in exts:
            if not ext.startswith('.'):
                ext = '.' + ext
            result.append(ext)
        return result if result else None

    def parse_size(self):
        min_size = None
        max_size = None
        try:
            if self.min_size_var.get().strip():
                min_size = int(float(self.min_size_var.get()) * 1024)
        except:
            pass
        try:
            if self.max_size_var.get().strip():
                max_size = int(float(self.max_size_var.get()) * 1024)
        except:
            pass
        return min_size, max_size

    def parse_time_range(self):
        mapping = {"全部": "all", "最近1天": "1d", "最近7天": "7d", "最近30天": "30d", "自定义": "custom"}
        return mapping.get(self.time_range_var.get(), "all")

    def stop_search(self):
        if self.search_worker and self.search_worker.is_alive():
            self.search_worker.stop()
            self.status_var.set("搜索已停止")

    def clear_result(self):
        if self.result_table:
            self.result_table.clear()
        self.status_var.set("就绪")

    def on_result_found(self, info):
        if info:
            self.result_table.insert_item(info)

    def update_status(self, count, matched, elapsed, state):
        if state == "searching":
            self.status_var.set(f"已搜索: {count} 个文件 | 已匹配: {matched} 个 | 耗时: {elapsed:.1f}秒")
        elif state == "finished":
            self.status_var.set(f"搜索完成! 共搜索: {count} 个文件 | 找到: {matched} 个 | 耗时: {elapsed:.1f}秒")

    def export_result(self):
        if not self.result_table.tree.get_children():
            messagebox.showinfo("提示", "没有搜索结果可导出")
            return
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV文件", "*.csv"), ("文本文件", "*.txt"), ("所有文件", "*.*")]
        )
        if not file_path:
            return
        
        try:
            with open(file_path, 'w', encoding='utf-8-sig') as f:
                if file_path.endswith('.csv'):
                    f.write("文件名,路径,大小,修改时间,类型\n")
                    for item in self.result_table.tree.get_children():
                        values = self.result_table.tree.item(item)["values"]
                        f.write(f"{values[0]},{values[1]},{values[2]},{values[3]},{values[4]}\n")
                else:
                    for item in self.result_table.tree.get_children():
                        values = self.result_table.tree.item(item)["values"]
                        f.write(f"文件名: {values[0]}\n路径: {values[1]}\n大小: {values[2]}\n修改时间: {values[3]}\n类型: {values[4]}\n\n")
            messagebox.showinfo("成功", f"结果已导出到: {file_path}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {e}")

    def on_closing(self):
        self.stop_search()
        self.destroy()


if __name__ == "__main__":
    app = MainWindow()
    app.mainloop()
