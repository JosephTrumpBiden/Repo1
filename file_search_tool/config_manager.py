import os
import json
from pathlib import Path
from typing import Optional, List, Dict, Any


class ConfigManager:
    DEFAULT_CONFIG = {
        'last_search_path': '',
        'favorite_paths': [],
        'window_geometry': '1000x700',
        'case_sensitive': False,
        'recursive_search': True,
        'show_hidden_files': False
    }
    
    def __init__(self, config_file: str = 'file_search_config.json'):
        self.config_file = config_file
        self.config: Dict[str, Any] = {}
        self.load_config()
    
    def load_config(self) -> None:
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
                for key, value in self.DEFAULT_CONFIG.items():
                    if key not in self.config:
                        self.config[key] = value
            except (json.JSONDecodeError, IOError):
                self.config = self.DEFAULT_CONFIG.copy()
        else:
            self.config = self.DEFAULT_CONFIG.copy()
    
    def save_config(self) -> None:
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except IOError as e:
            print(f"保存配置失败: {e}")
    
    def get_last_path(self) -> str:
        return self.config.get('last_search_path', '')
    
    def set_last_path(self, path: str) -> None:
        self.config['last_search_path'] = path
        self.save_config()
    
    def get_favorite_paths(self) -> List[str]:
        return self.config.get('favorite_paths', [])
    
    def add_favorite_path(self, path: str) -> None:
        if path not in self.config['favorite_paths']:
            self.config['favorite_paths'].append(path)
            self.save_config()
    
    def remove_favorite_path(self, path: str) -> None:
        if path in self.config['favorite_paths']:
            self.config['favorite_paths'].remove(path)
            self.save_config()
    
    def get(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        self.config[key] = value
        self.save_config()
