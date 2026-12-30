import json
from pathlib import Path

class LangUtils():
    """  """
    
    def __init__(self, language : str ="en", language_folder : str = None, default_language : str = "en"):
        self.language = language
        self._language_folder = language_folder
        self._default_language = default_language
        self._translations = {}
        self.set_language(language)

    def set_language(self, language):
        path = Path(self._language_folder) / f"{language}.json"
        with open(path, encoding='utf-8') as file:
            self._translations = json.load(file)
            self.language = language

    def t(self, key):
        if len(self._translations) is None:
            return key              
        if self.language == self._default_language:
            return key
        return self._translations.get(self.language).get(key, key)
    

L = LangUtils()