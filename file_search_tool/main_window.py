import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional
from datetime import datetime
import os
import time

from .config_manager import ConfigManager
from .search_worker import SearchWorker
from .result_table import ResultTable


class MainWindow(tk.Tk):
    
    def __init__(self):
        super().__init__()
        
        self.title('简易文件搜索工具')
        self.geometry('1100x750')
        self.minsize(900, 600)
        
        self.config_manager = ConfigManager()
        self.search_worker: Optional[SearchWorker] = None
        self.search_start_time = None
        
        self._create_widgets()
        self._bind_events()
        self._load_config()
        
        self.protocol("WM_DELETE_WINDOW", self._on_closing)
    
    def _create_widgets(self):
        style = ttk.Style()
        style.configure('Title.TLabel', font=('Arial', 10, 'bold'))
        style.configure('Status.TLabel', font=('Arial', 9))
        
        main_frame = ttk.Frame(self, padding="10")
        main_frame.grid(row=0, column=0, sticky='nsew')
        
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(5, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)
        
        path_frame = ttk.LabelFrame(main_frame, text='搜索路径', padding="5")
        path_frame.grid(row=0, column=0, sticky='ew', pady=(0, 5))
        
        ttk.Label(path_frame, text='搜索目录:').grid(row=0, column=0, padx=5)
        
        self.path_var = tk.StringVar()
        self.path_entry = ttk.Entry(path_frame, textvariable=self.path_var, width=80)
        self.path_entry.grid(row=0, column=1, padx=5, sticky='ew')
        
        self.browse_btn = ttk.Button(path_frame, text='浏览...', command=self._browse_folder)
        self.browse_btn.grid(row=0, column=2, padx=5)
        
        self.favorites_btn = ttk.Menubutton(path_frame, text='常用路径')
        self.favorites_menu = tk.Menu(self.favorites_btn, tearoff=0)
        self.favorites_btn['menu'] = self.favorites_menu
        self.favorites_btn.grid(row=0, column=3, padx=5)
        
        path_frame.columnconfigure(1, weight=1)
        
        search_frame = ttk.LabelFrame(main_frame, text='搜索条件', padding="5")
        search_frame.grid(row=1, column=0, sticky='ew', pady=5)
        
        ttk.Label(search_frame, text='关键词:').grid(row=0, column=0, padx=5, sticky='e')
        self.keyword_var = tk.StringVar()
        self.keyword_entry = ttk.Entry(search_frame, textvariable=self.keyword_var, width=40)
        self.keyword_entry.grid(row=0, column=1, padx=5, sticky='w')
        
        ttk.Label(search_frame, text='文件后缀:').grid(row=0, column=2, padx=5, sticky='e')
        self.extension_var = tk.StringVar()
        self.extension_entry = ttk.Entry(search_frame, textvariable=self.extension_var, width=20)
        self.extension_entry.grid(row=0, column=3, padx=5, sticky='w')
        ttk.Label(search_frame, text='(如: .txt .pdf .jpg)', foreground='gray').grid(row=0, column=4, padx=5, sticky='w')
        
        self.case_sensitive_var = tk.BooleanVar(value=False)
        self.case_sensitive_check = ttk.Checkbutton(search_frame, text='区分大小写', 
                                                     variable=self.case_sensitive_var)
        self.case_sensitive_check.grid(row=0, column=5, padx=10)
        
        self.recursive_var = tk.BooleanVar(value=True)
        self.recursive_check = ttk.Checkbutton(search_frame, text='递归子文件夹', 
                                                variable=self.recursive_var)
        self.recursive_check.grid(row=0, column=6, padx=10)
        
        self.show_hidden_var = tk.BooleanVar(value=False)
        self.show_hidden_check = ttk.Checkbutton(search_frame, text='显示隐藏文件', 
                                                  variable=self.show_hidden_var)
        self.show_hidden_check.grid(row=0, column=7, padx=10)
        
        search_frame.columnconfigure(1, weight=1)
        
        filter_frame = ttk.LabelFrame(main_frame, text='高级筛选', padding="5")
        filter_frame.grid(row=2, column=0, sticky='ew', pady=5)
        
        ttk.Label(filter_frame, text='文件大小:').grid(row=0, column=0, padx=5, sticky='e')
        
        self.min_size_var = tk.StringVar()
        self.min_size_entry = ttk.Entry(filter_frame, textvariable=self.min_size_var, width=10)
        self.min_size_entry.grid(row=0, column=1, padx=2)
        
        ttk.Label(filter_frame, text='-').grid(row=0, column=2, padx=2)
        
        self.max_size_var = tk.StringVar()
        self.max_size_entry = ttk.Entry(filter_frame, textvariable=self.max_size_var, width=10)
        self.max_size_entry.grid(row=0, column=3, padx=2)
        
        self.size_unit_var = tk.StringVar(value='KB')
        self.size_unit_combo = ttk.Combobox(filter_frame, textvariable=self.size_unit_var, 
                                            values=['B', 'KB', 'MB', 'GB'], width=5, state='readonly')
        self.size_unit_combo.grid(row=0, column=4, padx=5)
        
        ttk.Label(filter_frame, text='修改时间:').grid(row=0, column=5, padx=10, sticky='e')
        
        self.time_range_var = tk.StringVar(value='全部')
        self.time_range_combo = ttk.Combobox(filter_frame, textvariable=self.time_range_var,
                                             values=['全部', '今天', '最近1天', '最近7天', 
                                                    '最近30天', '最近90天', '自定义'],
                                             width=12, state='readonly')
        self.time_range_combo.grid(row=0, column=6, padx=5)
        
        self.custom_time_frame = ttk.Frame(filter_frame)
        self.custom_time_frame.grid(row=0, column=7, padx=5)
        
        ttk.Label(self.custom_time_frame, text='从:').grid(row=0, column=0, padx=2)
        self.start_date_var = tk.StringVar()
        self.start_date_entry = ttk.Entry(self.custom_time_frame, textvariable=self.start_date_var, width=12)
        self.start_date_entry.grid(row=0, column=1, padx=2)
        
        ttk.Label(self.custom_time_frame, text='到:').grid(row=0, column=2, padx=2)
        self.end_date_var = tk.StringVar()
        self.end_date_entry = ttk.Entry(self.custom_time_frame, textvariable=self.end_date_var, width=12)
        self.end_date_entry.grid(row=0, column=3, padx=2)
        
        ttk.Label(self.custom_time_frame, text='(格式: YYYY-MM-DD)', 
                 foreground='gray').grid(row=0, column=4, padx=5)
        
        filter_frame.columnconfigure(6, weight=1)
        
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, sticky='ew', pady=10)
        
        self.search_btn = ttk.Button(button_frame, text='🔍 开始搜索', command=self._start_search, width=15)
        self.search_btn.grid(row=0, column=0, padx=5)
        
        self.stop_btn = ttk.Button(button_frame, text='⏹ 停止搜索', command=self._stop_search, 
                                   width=15, state='disabled')
        self.stop_btn.grid(row=0, column=1, padx=5)
        
        self.clear_btn = ttk.Button(button_frame, text='🗑 清空结果', command=self._clear_results, width=15)
        self.clear_btn.grid(row=0, column=2, padx=5)
        
        ttk.Separator(button_frame, orient='vertical').grid(row=0, column=3, sticky='ns', padx=10)
        
        self.export_txt_btn = ttk.Button(button_frame, text='📄 导出TXT', 
                                         command=lambda: self._export_results('txt'), width=12)
        self.export_txt_btn.grid(row=0, column=4, padx=5)
        
        self.export_csv_btn = ttk.Button(button_frame, text='📊 导出CSV', 
                                         command=lambda: self._export_results('csv'), width=12)
        self.export_csv_btn.grid(row=0, column=5, padx=5)
        
        ttk.Separator(button_frame, orient='vertical').grid(row=0, column=6, sticky='ns', padx=10)
        
        self.add_favorite_btn = ttk.Button(button_frame, text='⭐ 添加到常用', 
                                           command=self._add_to_favorites, width=12)
        self.add_favorite_btn.grid(row=0, column=7, padx=5)
        
        button_frame.columnconfigure(8, weight=1)
        
        result_frame = ttk.LabelFrame(main_frame, text='搜索结果', padding="5")
        result_frame.grid(row=5, column=0, sticky='nsew', pady=5)
        result_frame.grid_rowconfigure(0, weight=1)
        result_frame.grid_columnconfigure(0, weight=1)
        
        self.result_table = ResultTable(result_frame, on_double_click=self._on_result_double_click)
        
        status_frame = ttk.Frame(main_frame)
        status_frame.grid(row=6, column=0, sticky='ew', pady=(5, 0))
        
        self.status_var = tk.StringVar(value='就绪')
        self.status_label = ttk.Label(status_frame, textvariable=self.status_var, 
                                      style='Status.TLabel', relief='sunken', padding=(5, 2))
        self.status_label.grid(row=0, column=0, sticky='ew')
        
        self.count_var = tk.StringVar(value='已搜索: 0 | 匹配: 0 | 耗时: 0.00秒')
        self.count_label = ttk.Label(status_frame, textvariable=self.count_var,
                                     style='Status.TLabel', relief='sunken', padding=(5, 2))
        self.count_label.grid(row=0, column=1, sticky='e', padx=(5, 0))
        
        status_frame.columnconfigure(0, weight=1)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(status_frame, mode='indeterminate', length=200)
        self.progress_bar.grid(row=0, column=2, padx=5)
    
    def _bind_events(self):
        self.keyword_entry.bind('<Return>', lambda e: self._start_search())
        self.path_entry.bind('<Return>', lambda e: self._start_search())
        
        self.time_range_combo.bind('<<ComboboxSelected>>', self._on_time_range_change)
    
    def _load_config(self):
        last_path = self.config_manager.get_last_path()
        if last_path and os.path.exists(last_path):
            self.path_var.set(last_path)
        
        self.case_sensitive_var.set(self.config_manager.get('case_sensitive', False))
        self.recursive_var.set(self.config_manager.get('recursive_search', True))
        self.show_hidden_var.set(self.config_manager.get('show_hidden_files', False))
        
        self._update_favorites_menu()
    
    def _save_config(self):
        self.config_manager.set_last_path(self.path_var.get())
        self.config_manager.set('case_sensitive', self.case_sensitive_var.get())
        self.config_manager.set('recursive_search', self.recursive_var.get())
        self.config_manager.set('show_hidden_files', self.show_hidden_var.get())
    
    def _browse_folder(self):
        folder = filedialog.askdirectory(title='选择搜索目录')
        if folder:
            self.path_var.set(folder)
    
    def _on_time_range_change(self, event):
        if self.time_range_var.get() == '自定义':
            self.start_date_entry.config(state='normal')
            self.end_date_entry.config(state='normal')
        else:
            self.start_date_entry.config(state='disabled')
            self.end_date_entry.config(state='disabled')
    
    def _parse_extensions(self) -> list:
        ext_str = self.extension_var.get().strip()
        if not ext_str:
            return []
        
        extensions = []
        for ext in ext_str.split():
            ext = ext.strip()
            if ext and not ext.startswith('.'):
                ext = '.' + ext
            if ext:
                extensions.append(ext.lower())
        
        return extensions
    
    def _parse_size(self, size_str: str) -> Optional[float]:
        if not size_str or not size_str.strip():
            return None
        try:
            return float(size_str.strip())
        except ValueError:
            return None
    
    def _parse_custom_dates(self) -> tuple:
        if self.time_range_var.get() != '自定义':
            return None, None
        
        start_date = None
        end_date = None
        
        start_str = self.start_date_var.get().strip()
        end_str = self.end_date_var.get().strip()
        
        try:
            if start_str:
                start_date = datetime.strptime(start_str, '%Y-%m-%d')
        except ValueError:
            messagebox.showwarning('提示', '起始日期格式错误，应为: YYYY-MM-DD')
            return None, None
        
        try:
            if end_str:
                end_date = datetime.strptime(end_str, '%Y-%m-%d')
                end_date = end_date.replace(hour=23, minute=59, second=59)
        except ValueError:
            messagebox.showwarning('提示', '结束日期格式错误，应为: YYYY-MM-DD')
            return None, None
        
        return start_date, end_date
    
    def _start_search(self):
        search_path = self.path_var.get().strip()
        if not search_path:
            messagebox.showwarning('提示', '请选择搜索目录')
            return
        
        if not os.path.exists(search_path):
            messagebox.showerror('错误', f'目录不存在: {search_path}')
            return
        
        if self.search_worker and self.search_worker.is_running():
            messagebox.showwarning('提示', '已有搜索任务正在运行')
            return
        
        self._clear_results()
        
        extensions = self._parse_extensions()
        min_size = self._parse_size(self.min_size_var.get())
        max_size = self._parse_size(self.max_size_var.get())
        custom_start, custom_end = self._parse_custom_dates()
        
        if custom_start is None and custom_end is None and self.time_range_var.get() == '自定义':
            return
        
        self.search_btn.config(state='disabled')
        self.stop_btn.config(state='normal')
        self.progress_bar.start(10)
        self.search_start_time = time.time()
        self.status_var.set('正在搜索...')
        
        self.search_worker = SearchWorker(
            root_path=search_path,
            keyword=self.keyword_var.get().strip(),
            extensions=extensions,
            case_sensitive=self.case_sensitive_var.get(),
            recursive=self.recursive_var.get(),
            show_hidden=self.show_hidden_var.get(),
            min_size=min_size,
            max_size=max_size,
            size_unit=self.size_unit_var.get(),
            time_range=self.time_range_var.get(),
            custom_start=custom_start,
            custom_end=custom_end,
            on_result_found=self._on_result_found,
            on_progress=self._on_search_progress,
            on_complete=self._on_search_complete
        )
        
        self.search_worker.start()
        self._save_config()
    
    def _stop_search(self):
        if self.search_worker and self.search_worker.is_running():
            self.search_worker.stop()
            self.status_var.set('正在停止搜索...')
    
    def _on_result_found(self, file_info: dict):
        self.result_table.insert_item(file_info)
        count = self.result_table.get_result_count()
        self.count_var.set(f'已搜索: - | 匹配: {count} | 耗时: {time.time() - self.search_start_time:.2f}秒')
    
    def _on_search_progress(self, file_count: int, match_count: int, elapsed: float):
        self.count_var.set(f'已搜索: {file_count} | 匹配: {match_count} | 耗时: {elapsed:.2f}秒')
    
    def _on_search_complete(self, results: list, file_count: int, elapsed: float):
        self.progress_bar.stop()
        self.search_btn.config(state='normal')
        self.stop_btn.config(state='disabled')
        
        match_count = len(results)
        self.count_var.set(f'已搜索: {file_count} | 匹配: {match_count} | 耗时: {elapsed:.2f}秒')
        self.status_var.set(f'搜索完成 - 找到 {match_count} 个文件')
    
    def _clear_results(self):
        self.result_table.clear()
        self.count_var.set('已搜索: 0 | 匹配: 0 | 耗时: 0.00秒')
        self.status_var.set('就绪')
    
    def _on_result_double_click(self, event):
        self.result_table.open_file()
    
    def _export_results(self, format_type: str):
        if self.result_table.get_result_count() == 0:
            messagebox.showwarning('提示', '没有可导出的结果')
            return
        
        if format_type == 'txt':
            file_path = filedialog.asksaveasfilename(
                title='导出为TXT',
                defaultextension='.txt',
                filetypes=[('文本文件', '*.txt'), ('所有文件', '*.*')]
            )
            if file_path:
                self.result_table.export_to_txt(file_path)
        elif format_type == 'csv':
            file_path = filedialog.asksaveasfilename(
                title='导出为CSV',
                defaultextension='.csv',
                filetypes=[('CSV文件', '*.csv'), ('所有文件', '*.*')]
            )
            if file_path:
                self.result_table.export_to_csv(file_path)
    
    def _add_to_favorites(self):
        current_path = self.path_var.get().strip()
        if not current_path:
            messagebox.showwarning('提示', '请先选择或输入一个目录路径')
            return
        
        if not os.path.exists(current_path):
            messagebox.showerror('错误', f'目录不存在: {current_path}')
            return
        
        self.config_manager.add_favorite_path(current_path)
        self._update_favorites_menu()
        messagebox.showinfo('成功', f'已添加到常用路径: {current_path}')
    
    def _update_favorites_menu(self):
        self.favorites_menu.delete(0, 'end')
        
        favorites = self.config_manager.get_favorite_paths()
        if not favorites:
            self.favorites_menu.add_command(label='(暂无常用路径)', state='disabled')
        else:
            for path in favorites:
                if os.path.exists(path):
                    self.favorites_menu.add_command(
                        label=path,
                        command=lambda p=path: self.path_var.set(p)
                    )
            
            self.favorites_menu.add_separator()
            self.favorites_menu.add_command(
                label='清空常用路径',
                command=self._clear_favorites
            )
    
    def _clear_favorites(self):
        if messagebox.askyesno('确认', '确定要清空所有常用路径吗?'):
            for path in self.config_manager.get_favorite_paths():
                self.config_manager.remove_favorite_path(path)
            self._update_favorites_menu()
            messagebox.showinfo('成功', '已清空常用路径')
    
    def _on_closing(self):
        if self.search_worker and self.search_worker.is_running():
            if messagebox.askyesno('确认', '搜索任务正在进行，确定要退出吗?'):
                self.search_worker.stop()
                self.search_worker.join(timeout=2)
            else:
                return
        
        self._save_config()
        self.destroy()


def main():
    app = MainWindow()
    app.mainloop()


if __name__ == '__main__':
    main()
