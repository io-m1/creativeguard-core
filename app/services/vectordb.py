"""
Vector database service for semantic similarity search at scale.
Integrates Pinecone/Weaviate for efficient nearest-neighbor search.
"""

import json
import logging
import os
from typing import Optional, List, Dict, Tuple
from dataclasses import dataclass

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class VectorSearchResult:
    """Result from vector similarity search."""
    registration_id: str
    similarity: float
    metadata: Dict


class VectorDBService:
    """
    Vector database service for semantic similarity search.
    Supports Pinecone, Weaviate, or in-memory for testing.
    """

    def __init__(self, provider: str = "memory", **kwargs):
        """
        Initialize vector DB service.
        
        Args:
            provider: 'pinecone', 'weaviate', or 'memory'
            **kwargs: Provider-specific configuration
        """
        self.provider = provider
        self.config = kwargs
        self._client = None
        self._initialize_client()

    def _initialize_client(self):
        """Initialize vector DB client based on provider."""
        if self.provider == "pinecone":
            self._init_pinecone()
        elif self.provider == "weaviate":
            self._init_weaviate()
        elif self.provider == "memory":
            self._init_memory()
        else:
            raise ValueError(f"Unknown provider: {self.provider}")

    def _init_pinecone(self):
        """Initialize Pinecone client."""
        try:
            import pinecone
            
            api_key = self.config.get("api_key", os.getenv("PINECONE_API_KEY"))
            environment = self.config.get("environment", os.getenv("PINECONE_ENV"))
            index_name = self.config.get("index_name", "creativeguard-registrations")
            
            pinecone.init(api_key=api_key, environment=environment)
            self._client = pinecone.Index(index_name)
            
            logger.info(f"Initialized Pinecone client with index {index_name}")
        except ImportError:
            logger.warning("pinecone not installed; falling back to memory")
            self._init_memory()

    def _init_weaviate(self):
        """Initialize Weaviate client."""
        try:
            import weaviate
            
            url = self.config.get("url", "http://localhost:8080")
            api_key = self.config.get("api_key")
            
            self._client = weaviate.Client(
                url=url,
                auth_client_secret=weaviate.AuthApiKey(api_key) if api_key else None,
            )
            
            logger.info(f"Initialized Weaviate client at {url}")
        except ImportError:
            logger.warning("weaviate not installed; falling back to memory")
            self._init_memory()

    def _init_memory(self):
        """Initialize in-memory vector store for development/testing."""
        self._client = {
            "embeddings": {},  # id -> embedding
            "metadata": {},    # id -> metadata
        }
        logger.info("Initialized in-memory vector store")

    def index_embedding(
        self,
        registration_id: str,
        embedding: List[float],
        metadata: Dict,
    ) -> bool:
        """
        Index a new embedding with metadata.
        
        Args:
            registration_id: Unique registration ID
            embedding: CLIP embedding vector
            metadata: Associated metadata (creator_id, platform_id, etc)
            
        Returns:
            Success status
        """
        try:
            if self.provider == "pinecone":
                self._client.upsert(
                    vectors=[
                        (
                            registration_id,
                            embedding,
                            metadata,
                        )
                    ]
                )
            elif self.provider == "weaviate":
                self._client.data_object.create(
                    data_object=metadata,
                    class_name="Registration",
                    uuid=registration_id,
                    vector=embedding,
                )
            elif self.provider == "memory":
                self._client["embeddings"][registration_id] = np.array(embedding)
                self._client["metadata"][registration_id] = metadata
            
            logger.debug(f"Indexed embedding for {registration_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to index embedding: {e}")
            return False

    def search_similar(
        self,
        embedding: List[float],
        top_k: int = 10,
        threshold: float = 0.85,
        filter_criteria: Optional[Dict] = None,
    ) -> List[VectorSearchResult]:
        """
        Search for similar embeddings.
        
        Args:
            embedding: Query CLIP embedding vector
            top_k: Number of results to return
            threshold: Minimum similarity score
            filter_criteria: Optional filters (platform_id, creator_id, etc)
            
        Returns:
            List of similar registrations with similarity scores
        """
        try:
            if self.provider == "pinecone":
                return self._search_pinecone(embedding, top_k, threshold, filter_criteria)
            elif self.provider == "weaviate":
                return self._search_weaviate(embedding, top_k, threshold, filter_criteria)
            elif self.provider == "memory":
                return self._search_memory(embedding, top_k, threshold, filter_criteria)
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    def _search_pinecone(
        self,
        embedding: List[float],
        top_k: int,
        threshold: float,
        filter_criteria: Optional[Dict],
    ) -> List[VectorSearchResult]:
        """Search using Pinecone."""
        results = self._client.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
            filter=filter_criteria,
        )
        
        output = []
        for match in results["matches"]:
            if match["score"] >= threshold:
                output.append(VectorSearchResult(
                    registration_id=match["id"],
                    similarity=match["score"],
                    metadata=match.get("metadata", {}),
                ))
        return output

    def _search_weaviate(
        self,
        embedding: List[float],
        top_k: int,
        threshold: float,
        filter_criteria: Optional[Dict],
    ) -> List[VectorSearchResult]:
        """Search using Weaviate."""
        results = self._client.query.get(
            "Registration",
            ["_additional {distance}"]
        ).with_near_vector(
            {"vector": embedding}
        ).with_limit(top_k).do()
        
        output = []
        for obj in results.get("data", {}).get("Get", {}).get("Registration", []):
            distance = obj.get("_additional", {}).get("distance", 1.0)
            # Convert distance to similarity (1 - distance for cosine)
            similarity = 1 - distance
            
            if similarity >= threshold:
                output.append(VectorSearchResult(
                    registration_id=obj.get("_id", ""),
                    similarity=similarity,
                    metadata=obj,
                ))
        return output

    def _search_memory(
        self,
        embedding: List[float],
        top_k: int,
        threshold: float,
        filter_criteria: Optional[Dict],
    ) -> List[VectorSearchResult]:
        """Search using in-memory store."""
        embedding_array = np.array(embedding)
        similarities = []
        
        for reg_id, stored_embedding in self._client["embeddings"].items():
            # Cosine similarity
            similarity = np.dot(embedding_array, stored_embedding) / (
                np.linalg.norm(embedding_array) * np.linalg.norm(stored_embedding)
            )
            
            metadata = self._client["metadata"].get(reg_id, {})
            
            # Apply filters if provided
            if filter_criteria:
                matches_filter = all(
                    metadata.get(k) == v for k, v in filter_criteria.items()
                )
                if not matches_filter:
                    continue
            
            if similarity >= threshold:
                similarities.append(VectorSearchResult(
                    registration_id=reg_id,
                    similarity=float(similarity),
                    metadata=metadata,
                ))
        
        # Sort by similarity descending
        similarities.sort(key=lambda x: x.similarity, reverse=True)
        return similarities[:top_k]

    def delete_embedding(self, registration_id: str) -> bool:
        """
        Delete an embedding (for registration removal).
        
        Args:
            registration_id: ID to delete
            
        Returns:
            Success status
        """
        try:
            if self.provider == "pinecone":
                self._client.delete(ids=[registration_id])
            elif self.provider == "weaviate":
                self._client.data_object.delete(uuid=registration_id)
            elif self.provider == "memory":
                self._client["embeddings"].pop(registration_id, None)
                self._client["metadata"].pop(registration_id, None)
            
            logger.debug(f"Deleted embedding for {registration_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete embedding: {e}")
            return False

    def get_stats(self) -> Dict:
        """Get vector database statistics."""
        if self.provider == "pinecone":
            stats = self._client.describe_index_stats()
            return {
                "total_vectors": stats.get("total_vector_count", 0),
                "namespaces": stats.get("namespaces", {}),
            }
        elif self.provider == "memory":
            return {
                "total_vectors": len(self._client["embeddings"]),
                "provider": "memory",
            }
        else:
            return {"provider": self.provider}

    def health_check(self) -> bool:
        """Check vector DB health."""
        try:
            if self.provider == "pinecone":
                self._client.describe_index_stats()
            elif self.provider == "weaviate":
                self._client.schema.get()
            elif self.provider == "memory":
                pass  # Always healthy
            
            return True
        except Exception as e:
            logger.error(f"Vector DB health check failed: {e}")
            return False
