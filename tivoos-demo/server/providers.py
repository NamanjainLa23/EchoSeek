# Local (active)
from server.local_client import OllamaLLM as LLM
from server.embeddings.local_embedder import EmbeddingGenerator

# AWS (uncomment these two and comment the two above)
# from server.bedrock_client import AnthropicModel as LLM
# from server.embeddings.titan_embedder import EmbeddingGenerator