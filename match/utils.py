import json
import os
from django.conf import settings

class DataLoader:
    _instance = None
    _data = None
    _by_id = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DataLoader, cls).__new__(cls)
        return cls._instance

    def load_data(self):
        if self._data is not None:
            return self._data
        
        file_path = os.path.join(settings.BASE_DIR, 'complete_zurich_places_classified.json')
        with open(file_path, 'r', encoding='utf-8') as f:
            self._data = json.load(f)
            self._by_id = {item['identifier']: item for item in self._data}
        return self._data

    @property
    def restaurants(self):
        if self._data is None:
            self.load_data()
        return self._data

    def get_by_id(self, identifier):
        if self._by_id is None:
            self.load_data()
        return self._by_id.get(identifier)

data_loader = DataLoader()
