import os
import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Dict, Any, Optional
import subprocess
import platform


class ResultTable:
    
    def __init__(self, parent: tk.Widget, on_double_click: callable = None):
        self.parent = parent
        self.on_double_click = on_double_click
        self.results: List[Dict[str, Any]] = []
        self.sort_column = None
        self.sort_reverse = False
        
        self._create_widgets()
        self._bind_events()
    
    def _create_widgets(self):
        columns = ('name', 'path', 'size', 'modify_time', 'type')
        self.tree = ttk.Treeview(self.parent, columns=columns, show='headings', height=20)
        
        self.tree.heading('name', text='文件名', anchor='w')
        self.tree.heading('path', text='路径', anchor='w')
        self.tree.heading('size', text='大小', anchor='e')
        self.tree.heading('modify_time', text='修改时间', anchor='center')
        self.tree.heading('type', text='类型', anchor='center')
        
        self.tree.column('name', width=250, minwidth=150)
        self.tree.column('path', width=350, minwidth=200)
        self.tree.column('size', width=100, minwidth=80, anchor='e')
        self.tree.column('modify_time', width=150, minwidth=120, anchor='center')
        self.tree.column('type', width=100, minwidth=80, anchor='center')
        
        self.v_scrollbar = ttk.Scrollbar(self.parent, orient='vertical', command=self.tree.yview)
        self.h_scrollbar = ttk.Scrollbar(self.parent, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=self.v_scrollbar.set, xscrollcommand=self.h_scrollbar.set)
        
        self.tree.grid(row=0, column=0, sticky='nsew')
        self.v_scrollbar.grid(row=0, column=1, sticky='ns')
        self.h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        self.parent.grid_rowconfigure(0, weight=1)
        self.parent.grid_columnconfigure(0, weight=1)
        
        self.context_menu = tk.Menu(self.parent, tearoff=0)
        self.context_menu.add_command(label='打开文件', command=self.open_file)
        self.context_menu.add_command(label='打开所在文件夹', command=self.open_folder)
        self.context_menu.add_separator()
        self.context_menu.add_command(label='复制文件路径', command=self.copy_path)
        self.context_menu.add_command(label='复制选中行信息', command=self.copy_selected_info)
    
    def _bind_events(self):
        self.tree.bind('<Double-1>', self._on_double_click)
        self.tree.bind('<Button-3>', self._show_context_menu)
        
        for col in ('name', 'path', 'size', 'modify_time', 'type'):
            self.tree.heading(col, text=self.tree.heading(col)['text'], 
                            command=lambda c=col: self.sort_by_column(c))
    
    def _on_double_click(self, event):
        if self.on_double_click:
            self.on_double_click(event)
        else:
            self.open_file()
    
    def _show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)
    
    def insert_item(self, file_info: Dict[str, Any]):
        self.results.append(file_info)
        self.tree.insert('', 'end', values=(
            file_info['name'],
            file_info['path'],
            file_info['size_str'],
            file_info['modify_time_str'],
            file_info['type']
        ), tags=(file_info['full_path'],))
    
    def insert_items(self, items: List[Dict[str, Any]]):
        for item in items:
            self.insert_item(item)
    
    def sort_by_column(self, column: str):
        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = False
        
        def get_sort_key(item: Dict[str, Any]):
            if column == 'name':
                return item['name'].lower()
            elif column == 'path':
                return item['path'].lower()
            elif column == 'size':
                return item['size']
            elif column == 'modify_time':
                return item['modify_time']
            elif column == 'type':
                return item['type']
            return ''
        
        self.results.sort(key=get_sort_key, reverse=self.sort_reverse)
        
        self._refresh_display()
    
    def _refresh_display(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        for file_info in self.results:
            self.tree.insert('', 'end', values=(
                file_info['name'],
                file_info['path'],
                file_info['size_str'],
                file_info['modify_time_str'],
                file_info['type']
            ), tags=(file_info['full_path'],))
    
    def clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.results.clear()
        self.sort_column = None
        self.sort_reverse = False
    
    def get_selected_file(self) -> Optional[Dict[str, Any]]:
        selection = self.tree.selection()
        if not selection:
            return None
        
        item = selection[0]
        index = self.tree.index(item)
        if 0 <= index < len(self.results):
            return self.results[index]
        return None
    
    def get_selected_files(self) -> List[Dict[str, Any]]:
        selection = self.tree.selection()
        files = []
        for item in selection:
            index = self.tree.index(item)
            if 0 <= index < len(self.results):
                files.append(self.results[index])
        return files
    
    def open_file(self):
        file_info = self.get_selected_file()
        if not file_info:
            messagebox.showwarning('提示', '请先选择一个文件')
            return
        
        file_path = file_info['full_path']
        if not os.path.exists(file_path):
            messagebox.showerror('错误', f'文件不存在: {file_path}')
            return
        
        try:
            if platform.system() == 'Windows':
                os.startfile(file_path)
            elif platform.system() == 'Darwin':
                subprocess.run(['open', file_path])
            else:
                subprocess.run(['xdg-open', file_path])
        except Exception as e:
            messagebox.showerror('错误', f'无法打开文件: {e}')
    
    def open_folder(self):
        file_info = self.get_selected_file()
        if not file_info:
            messagebox.showwarning('提示', '请先选择一个文件')
            return
        
        folder_path = file_info['path']
        if not os.path.exists(folder_path):
            messagebox.showerror('错误', f'文件夹不存在: {folder_path}')
            return
        
        try:
            if platform.system() == 'Windows':
                subprocess.run(['explorer', folder_path])
            elif platform.system() == 'Darwin':
                subprocess.run(['open', folder_path])
            else:
                subprocess.run(['xdg-open', folder_path])
        except Exception as e:
            messagebox.showerror('错误', f'无法打开文件夹: {e}')
    
    def copy_path(self):
        file_info = self.get_selected_file()
        if not file_info:
            messagebox.showwarning('提示', '请先选择一个文件')
            return
        
        try:
            self.parent.clipboard_clear()
            self.parent.clipboard_append(file_info['full_path'])
            messagebox.showinfo('成功', '文件路径已复制到剪贴板')
        except Exception as e:
            messagebox.showerror('错误', f'复制失败: {e}')
    
    def copy_selected_info(self):
        files = self.get_selected_files()
        if not files:
            messagebox.showwarning('提示', '请先选择文件')
            return
        
        info_lines = []
        for file_info in files:
            info_lines.append(f"{file_info['name']}\t{file_info['path']}\t"
                            f"{file_info['size_str']}\t{file_info['modify_time_str']}\t"
                            f"{file_info['type']}")
        
        try:
            self.parent.clipboard_clear()
            self.parent.clipboard_append('\n'.join(info_lines))
            messagebox.showinfo('成功', f'已复制 {len(files)} 条信息到剪贴板')
        except Exception as e:
            messagebox.showerror('错误', f'复制失败: {e}')
    
    def export_to_txt(self, file_path: str):
        if not self.results:
            messagebox.showwarning('提示', '没有可导出的结果')
            return
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write('文件名\t路径\t大小\t修改时间\t类型\n')
                f.write('=' * 120 + '\n')
                for file_info in self.results:
                    f.write(f"{file_info['name']}\t{file_info['path']}\t"
                           f"{file_info['size_str']}\t{file_info['modify_time_str']}\t"
                           f"{file_info['type']}\n")
            messagebox.showinfo('成功', f'结果已导出到: {file_path}')
        except Exception as e:
            messagebox.showerror('错误', f'导出失败: {e}')
    
    def export_to_csv(self, file_path: str):
        if not self.results:
            messagebox.showwarning('提示', '没有可导出的结果')
            return
        
        try:
            with open(file_path, 'w', encoding='utf-8-sig') as f:
                f.write('文件名,路径,大小,修改时间,类型\n')
                for file_info in self.results:
                    f.write(f"{file_info['name']},{file_info['path']},"
                           f"{file_info['size_str']},{file_info['modify_time_str']},"
                           f"{file_info['type']}\n")
            messagebox.showinfo('成功', f'结果已导出到: {file_path}')
        except Exception as e:
            messagebox.showerror('错误', f'导出失败: {e}')
    
    def get_result_count(self) -> int:
        return len(self.results)
