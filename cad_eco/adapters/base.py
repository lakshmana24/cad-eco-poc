from abc import ABC, abstractmethod
from typing import Dict, Any, List

class CADAdapter(ABC):
    @abstractmethod
    def read_parameter(self, file_path: str, parameter_name: str) -> float:
        pass
        
    @abstractmethod
    def set_parameter(self, file_path: str, parameter_name: str, value: float) -> Dict[str, Any]:
        pass
        
    @abstractmethod
    def rebuild(self, file_path: str) -> Dict[str, Any]:
        pass
        
    @abstractmethod
    def get_references(self, file_path: str) -> List[str]:
        pass
        
    @abstractmethod
    def export_preview(self, file_path: str, out_png_path: str) -> str:
        pass
