import threading
import time
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime
from .file_searcher import FileSearcher


class SearchWorker(threading.Thread):
    
    def __init__(self, root_path: str, keyword: str = '',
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
                 on_result_found: Callable = None,
                 on_progress: Callable = None,
                 on_complete: Callable = None):
        super().__init__(daemon=True)
        self.root_path = root_path
        self.keyword = keyword
        self.extensions = extensions or []
        self.case_sensitive = case_sensitive
        self.recursive = recursive
        self.show_hidden = show_hidden
        self.min_size = min_size
        self.max_size = max_size
        self.size_unit = size_unit
        self.time_range = time_range
        self.custom_start = custom_start
        self.custom_end = custom_end
        self.on_result_found = on_result_found
        self.on_progress = on_progress
        self.on_complete = on_complete
        
        self._stop_event = threading.Event()
        self._file_count = 0
        self._match_count = 0
        self._start_time = None
        self._is_running = False
    
    def run(self):
        self._is_running = True
        self._start_time = time.time()
        results = []
        
        def result_callback(file_info: Dict[str, Any]):
            self._match_count += 1
            if self.on_result_found:
                self.on_result_found(file_info)
        
        def progress_callback(file_info: Dict[str, Any]):
            self._file_count += 1
            if self.on_progress and self._file_count % 10 == 0:
                elapsed = time.time() - self._start_time
                self.on_progress(self._file_count, self._match_count, elapsed)
        
        try:
            results = FileSearcher.scan_directory(
                self.root_path,
                keyword=self.keyword,
                extensions=self.extensions,
                case_sensitive=self.case_sensitive,
                recursive=self.recursive,
                show_hidden=self.show_hidden,
                min_size=self.min_size,
                max_size=self.max_size,
                size_unit=self.size_unit,
                time_range=self.time_range,
                custom_start=self.custom_start,
                custom_end=self.custom_end,
                callback=result_callback,
                stop_flag=self._stop_event
            )
        except Exception as e:
            print(f"搜索出错: {e}")
        
        finally:
            self._is_running = False
            elapsed = time.time() - self._start_time
            if self.on_complete:
                self.on_complete(results, self._file_count, elapsed)
    
    def stop(self):
        self._stop_event.set()
    
    def is_running(self) -> bool:
        return self._is_running and not self._stop_event.is_set()
    
    def get_statistics(self) -> Dict[str, Any]:
        elapsed = time.time() - self._start_time if self._start_time else 0
        return {
            'file_count': self._file_count,
            'match_count': self._match_count,
            'elapsed_time': elapsed
        }
