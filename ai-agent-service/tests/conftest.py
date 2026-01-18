import sys
from types import ModuleType
from unittest.mock import Mock

# Provide a lightweight mock of chromadb and chromadb.config.Settings so
# tests can import ai-agent main without installing chromadb.
chromadb = ModuleType("chromadb")

class _DummyCollection:
    def __init__(self):
        # default behaviors used by tests
        self._count = 0
        self._documents = [[]]

    def count(self):
        return self._count

    def query(self, *args, **kwargs):
        return {'documents': self._documents, 'metadatas': [[]], 'distances': [[]]}

    # Allow tests to set return values
    def set_documents(self, docs):
        self._documents = docs

class PersistentClient:
    def __init__(self, path=None, settings=None):
        self._collection = _DummyCollection()

    def get_or_create_collection(self, name, metadata=None):
        return self._collection

chromadb.PersistentClient = PersistentClient

config = ModuleType("chromadb.config")
def Settings(**kwargs):
    return kwargs

config.Settings = Settings

# Insert into sys.modules so import chromadb works in ai-agent-service.main
sys.modules['chromadb'] = chromadb
sys.modules['chromadb.config'] = config

# Mock langchain_openai (OpenAIEmbeddings, ChatOpenAI) to avoid installing heavy deps
langchain_openai = ModuleType("langchain_openai")

class OpenAIEmbeddings:
    def __init__(self, *args, **kwargs):
        pass
    def embed_query(self, text):
        # return a simple deterministic small embedding
        return [0.0]

class ChatOpenAI:
    def __init__(self, *args, **kwargs):
        pass
    async def ainvoke(self, prompt):
        class _Resp:
            def __init__(self, content):
                self.content = content
            def __str__(self):
                return self.content
        return _Resp("MOCK LLM RESPONSE")

langchain_openai.OpenAIEmbeddings = OpenAIEmbeddings
langchain_openai.ChatOpenAI = ChatOpenAI
sys.modules['langchain_openai'] = langchain_openai

# Minimal mocks for langchain.text_splitter and langchain.schema
from types import ModuleType as _ModuleType
langchain = _ModuleType('langchain')
text_splitter = _ModuleType('langchain.text_splitter')
schema = _ModuleType('langchain.schema')

class RecursiveCharacterTextSplitter:
    def __init__(self, *args, **kwargs):
        pass

class Document:
    def __init__(self, page_content, metadata=None):
        self.page_content = page_content
        self.metadata = metadata or {}

text_splitter.RecursiveCharacterTextSplitter = RecursiveCharacterTextSplitter
schema.Document = Document

sys.modules['langchain'] = langchain
sys.modules['langchain.text_splitter'] = text_splitter
sys.modules['langchain.schema'] = schema
