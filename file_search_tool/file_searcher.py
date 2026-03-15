import os
import stat
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta


class FileSearcher:
    
    @staticmethod
    def get_file_info(file_path: str) -> Dict[str, Any]:
        try:
            stat_info = os.stat(file_path)
            return {
                'name': os.path.basename(file_path),
                'path': os.path.dirname(file_path),
                'full_path': file_path,
                'size': stat_info.st_size,
                'size_str': FileSearcher.format_size(stat_info.st_size),
                'modify_time': stat_info.st_mtime,
                'modify_time_str': FileSearcher.format_time(stat_info.st_mtime),
                'extension': os.path.splitext(file_path)[1].lower(),
                'type': FileSearcher.get_file_type(file_path)
            }
        except (OSError, IOError) as e:
            return None
    
    @staticmethod
    def format_size(size_bytes: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} PB"
    
    @staticmethod
    def format_time(timestamp: float) -> str:
        dt = datetime.fromtimestamp(timestamp)
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    
    @staticmethod
    def get_file_type(file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        type_map = {
            '.txt': '文本文件',
            '.pdf': 'PDF文档',
            '.doc': 'Word文档',
            '.docx': 'Word文档',
            '.xls': 'Excel表格',
            '.xlsx': 'Excel表格',
            '.ppt': 'PowerPoint',
            '.pptx': 'PowerPoint',
            '.jpg': '图片',
            '.jpeg': '图片',
            '.png': '图片',
            '.gif': '图片',
            '.bmp': '图片',
            '.mp3': '音频',
            '.wav': '音频',
            '.mp4': '视频',
            '.avi': '视频',
            '.mkv': '视频',
            '.zip': '压缩文件',
            '.rar': '压缩文件',
            '.7z': '压缩文件',
            '.py': 'Python文件',
            '.js': 'JavaScript文件',
            '.html': 'HTML文件',
            '.css': 'CSS文件',
            '.java': 'Java文件',
            '.c': 'C文件',
            '.cpp': 'C++文件',
            '.exe': '可执行文件',
            '.msi': '安装包',
        }
        return type_map.get(ext, '其他文件')
    
    @staticmethod
    def is_match_name(filename: str, keyword: str, case_sensitive: bool = False) -> bool:
        if not keyword:
            return True
        if not case_sensitive:
            filename = filename.lower()
            keyword = keyword.lower()
        return keyword in filename
    
    @staticmethod
    def is_match_extension(filename: str, extensions: List[str]) -> bool:
        if not extensions:
            return True
        ext = os.path.splitext(filename)[1].lower()
        return ext in [e.lower() if e.startswith('.') else f'.{e.lower()}' for e in extensions]
    
    @staticmethod
    def is_match_size(size_bytes: int, min_size: Optional[float] = None, 
                      max_size: Optional[float] = None, unit: str = 'KB') -> bool:
        if min_size is None and max_size is None:
            return True
        
        unit_multiplier = {'B': 1, 'KB': 1024, 'MB': 1024**2, 'GB': 1024**3}
        multiplier = unit_multiplier.get(unit, 1024)
        
        if min_size is not None:
            min_bytes = min_size * multiplier
            if size_bytes < min_bytes:
                return False
        
        if max_size is not None:
            max_bytes = max_size * multiplier
            if size_bytes > max_bytes:
                return False
        
        return True
    
    @staticmethod
    def is_match_time(modify_time: float, time_range: str, 
                      custom_start: Optional[datetime] = None,
                      custom_end: Optional[datetime] = None) -> bool:
        if not time_range or time_range == '全部':
            return True
        
        now = datetime.now()
        
        if time_range == '今天':
            start_time = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_range == '最近1天':
            start_time = now - timedelta(days=1)
        elif time_range == '最近7天':
            start_time = now - timedelta(days=7)
        elif time_range == '最近30天':
            start_time = now - timedelta(days=30)
        elif time_range == '最近90天':
            start_time = now - timedelta(days=90)
        elif time_range == '自定义' and custom_start:
            start_time = custom_start
        else:
            return True
        
        file_time = datetime.fromtimestamp(modify_time)
        
        if time_range == '自定义' and custom_end:
            return start_time <= file_time <= custom_end
        
        return file_time >= start_time
    
    @staticmethod
    def is_hidden_file(file_path: str) -> bool:
        try:
            if os.name == 'nt':
                attrs = os.stat(file_path).st_file_attributes
                return attrs & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM)
            else:
                return os.path.basename(file_path).startswith('.')
        except (OSError, IOError):
            return False
    
    @staticmethod
    def scan_directory(root_path: str, keyword: str = '', 
                       extensions: List[str] = None,
                       case_sensitive: bool = False,
                       recursive: bool = True,
                       show_hidden: bool = False,
                       min_size: Optional[float] = None,
                       max_size: Optional[float] = None,
                       size_unit: str = 'KB',
                       time_range: str = '全部',
                       custom_start: Optional[datetime] = None,
                       custom_end: Optional[datetime] = None,
                       callback=None,
                       stop_flag=None) -> List[Dict[str, Any]]:
        results = []
        
        if not os.path.exists(root_path):
            return results
        
        def should_stop():
            return stop_flag is not None and stop_flag.is_set()
        
        def process_file(file_path: str):
            if should_stop():
                return
            
            if not show_hidden and FileSearcher.is_hidden_file(file_path):
                return
            
            file_info = FileSearcher.get_file_info(file_path)
            if file_info is None:
                return
            
            if not FileSearcher.is_match_name(file_info['name'], keyword, case_sensitive):
                return
            
            if not FileSearcher.is_match_extension(file_info['name'], extensions):
                return
            
            if not FileSearcher.is_match_size(file_info['size'], min_size, max_size, size_unit):
                return
            
            if not FileSearcher.is_match_time(file_info['modify_time'], time_range, 
                                              custom_start, custom_end):
                return
            
            results.append(file_info)
            
            if callback:
                callback(file_info)
        
        try:
            if recursive:
                for root, dirs, files in os.walk(root_path):
                    if should_stop():
                        break
                    
                    if not show_hidden:
                        dirs[:] = [d for d in dirs if not FileSearcher.is_hidden_file(os.path.join(root, d))]
                    
                    for file in files:
                        if should_stop():
                            break
                        file_path = os.path.join(root, file)
                        process_file(file_path)
            else:
                for item in os.listdir(root_path):
                    if should_stop():
                        break
                    item_path = os.path.join(root_path, item)
                    if os.path.isfile(item_path):
                        process_file(item_path)
        
        except (PermissionError, OSError) as e:
            print(f"访问目录失败: {e}")
        
        return results
