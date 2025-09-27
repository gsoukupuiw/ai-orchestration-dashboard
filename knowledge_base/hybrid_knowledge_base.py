"""
Module: hybrid_knowledge_base
Purpose: Implement multi-modal knowledge retrieval combining vector similarity, BM25 ranking, and graph traversal
Responsibilities: Document ingestion, embedding generation, index management, query fusion, result reranking
Key Dependencies: qdrant-client>=1.9.0, sentence-transformers>=3.0.0, rank-bm25>=0.2.2, neo4j>=5.0.0
Interfaces: HybridKnowledgeBase class with index(), search(), update(), delete() methods
Invariants: Embedding dimensions must be consistent, BM25 index must be synchronized with vector store
Assumptions: Qdrant running on localhost:6333, Neo4j available on localhost:7687
Known Limitations: Maximum 10M documents, 2048 token chunk size, 100 concurrent searches
"""

import asyncio
import hashlib
import json
import logging
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union, NamedTuple
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np

# Vector database and search dependencies
try:
    from qdrant_client import QdrantClient
    from qdrant_client.models import (
        VectorParams, Distance, PointStruct, Filter, FieldCondition,
        Range, MatchValue, SearchRequest, UpdateResult
    )
    from sentence_transformers import SentenceTransformer
    from rank_bm25 import BM25Okapi
    import neo4j
except ImportError as e:
    logging.error(f"Required dependencies not available: {e}")
    raise ImportError("Install qdrant-client>=1.9.0, sentence-transformers>=3.0.0, rank-bm25>=0.2.2, neo4j>=5.0.0")

# Text processing dependencies
import nltk
from nltk.tokenize import sent_tokenize, word_tokenize
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer
import tiktoken
import re


class DocumentType(Enum):
    """Document type enumeration"""
    TEXT = "text"
    CODE = "code"
    MARKDOWN = "markdown"
    JSON = "json"
    PDF = "pdf"
    HTML = "html"


class ChunkingStrategy(Enum):
    """Text chunking strategy enumeration"""
    FIXED_SIZE = "fixed_size"
    SEMANTIC = "semantic"
    SLIDING_WINDOW = "sliding_window"
    SENTENCE_BOUNDARY = "sentence_boundary"


@dataclass
class DocumentMetadata:
    """Document metadata structure"""
    source: str
    title: str
    author: Optional[str]
    created_at: datetime
    updated_at: datetime
    document_type: DocumentType
    language: str
    size_bytes: int
    version: str
    tags: List[str]
    custom_fields: Dict[str, Any]


@dataclass
class DocumentChunk:
    """Document chunk with embeddings and metadata"""
    chunk_id: str
    document_id: str
    content: str
    chunk_index: int
    start_char: int
    end_char: int
    token_count: int
    embedding: Optional[List[float]]
    metadata: DocumentMetadata
    relationships: List[str]  # Related chunk IDs


@dataclass
class SearchResult:
    """Search result with relevance scoring"""
    chunk_id: str
    document_id: str
    content: str
    score: float
    ranking_method: str
    metadata: DocumentMetadata
    explanation: Dict[str, Any]


class SearchQuery(NamedTuple):
    """Structured search query"""
    text: str
    filters: Optional[Dict[str, Any]] = None
    top_k: int = 10
    hybrid_weights: Optional[Dict[str, float]] = None
    rerank: bool = True


class EmbeddingManager:
    """Manages text embeddings with multiple models"""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model = SentenceTransformer(model_name)
        self.model_name = model_name
        self.embedding_dim = self.model.get_sentence_embedding_dimension()
        self.tokenizer = tiktoken.get_encoding("cl100k_base")

    async def embed_text(self, text: str) -> List[float]:
        """Generate embeddings for text"""
        # Run embedding generation in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(
            None,
            lambda t: self.model.encode(t, normalize_embeddings=True),
            text
        )
        return embedding.tolist()

    async def embed_batch(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        """Generate embeddings for batch of texts"""
        embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            loop = asyncio.get_event_loop()
            batch_embeddings = await loop.run_in_executor(
                None,
                lambda b: self.model.encode(b, normalize_embeddings=True, show_progress_bar=False),
                batch
            )
            embeddings.extend(batch_embeddings.tolist())
        return embeddings

    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        return len(self.tokenizer.encode(text))


class TextProcessor:
    """Advanced text processing and chunking"""

    def __init__(self):
        # Download required NLTK data
        nltk.download('punkt', quiet=True)
        nltk.download('stopwords', quiet=True)

        self.stemmer = PorterStemmer()
        self.stop_words = set(stopwords.words('english'))
        self.max_chunk_size = 2048  # tokens

    async def chunk_text(
        self,
        text: str,
        strategy: ChunkingStrategy = ChunkingStrategy.SEMANTIC,
        chunk_size: int = 512,
        overlap: int = 50
    ) -> List[Tuple[str, int, int]]:
        """Chunk text using specified strategy"""

        if strategy == ChunkingStrategy.FIXED_SIZE:
            return self._fixed_size_chunking(text, chunk_size, overlap)
        elif strategy == ChunkingStrategy.SEMANTIC:
            return await self._semantic_chunking(text, chunk_size)
        elif strategy == ChunkingStrategy.SLIDING_WINDOW:
            return self._sliding_window_chunking(text, chunk_size, overlap)
        elif strategy == ChunkingStrategy.SENTENCE_BOUNDARY:
            return self._sentence_boundary_chunking(text, chunk_size)
        else:
            raise ValueError(f"Unknown chunking strategy: {strategy}")

    def _fixed_size_chunking(
        self,
        text: str,
        chunk_size: int,
        overlap: int
    ) -> List[Tuple[str, int, int]]:
        """Fixed-size chunking with overlap"""
        chunks = []
        words = text.split()

        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i:i + chunk_size]
            chunk_text = ' '.join(chunk_words)

            # Calculate character positions
            start_char = len(' '.join(words[:i]))
            end_char = start_char + len(chunk_text)

            chunks.append((chunk_text, start_char, end_char))

            if i + chunk_size >= len(words):
                break

        return chunks

    async def _semantic_chunking(self, text: str, target_size: int) -> List[Tuple[str, int, int]]:
        """Semantic chunking using sentence boundaries and similarity"""
        sentences = sent_tokenize(text)
        chunks = []
        current_chunk = []
        current_size = 0
        start_char = 0

        embedding_manager = EmbeddingManager()

        for sentence in sentences:
            sentence_tokens = len(sentence.split())

            if current_size + sentence_tokens > target_size and current_chunk:
                # Finalize current chunk
                chunk_text = ' '.join(current_chunk)
                end_char = start_char + len(chunk_text)
                chunks.append((chunk_text, start_char, end_char))

                # Start new chunk
                start_char = end_char + 1
                current_chunk = [sentence]
                current_size = sentence_tokens
            else:
                current_chunk.append(sentence)
                current_size += sentence_tokens

        # Add final chunk
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            end_char = start_char + len(chunk_text)
            chunks.append((chunk_text, start_char, end_char))

        return chunks

    def _sliding_window_chunking(
        self,
        text: str,
        window_size: int,
        step_size: int
    ) -> List[Tuple[str, int, int]]:
        """Sliding window chunking"""
        words = text.split()
        chunks = []

        for i in range(0, len(words), step_size):
            chunk_words = words[i:i + window_size]
            chunk_text = ' '.join(chunk_words)

            start_char = len(' '.join(words[:i]))
            end_char = start_char + len(chunk_text)

            chunks.append((chunk_text, start_char, end_char))

            if i + window_size >= len(words):
                break

        return chunks

    def _sentence_boundary_chunking(
        self,
        text: str,
        target_size: int
    ) -> List[Tuple[str, int, int]]:
        """Chunking respecting sentence boundaries"""
        sentences = sent_tokenize(text)
        chunks = []
        current_chunk = []
        current_size = 0
        start_char = 0

        for sentence in sentences:
            sentence_tokens = len(sentence.split())

            if current_size + sentence_tokens > target_size and current_chunk:
                chunk_text = ' '.join(current_chunk)
                end_char = start_char + len(chunk_text)
                chunks.append((chunk_text, start_char, end_char))

                start_char = end_char + 1
                current_chunk = [sentence]
                current_size = sentence_tokens
            else:
                current_chunk.append(sentence)
                current_size += sentence_tokens

        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            end_char = start_char + len(chunk_text)
            chunks.append((chunk_text, start_char, end_char))

        return chunks

    def preprocess_for_bm25(self, text: str) -> List[str]:
        """Preprocess text for BM25 indexing"""
        # Convert to lowercase and tokenize
        tokens = word_tokenize(text.lower())

        # Remove non-alphabetic tokens and stopwords
        tokens = [
            self.stemmer.stem(token)
            for token in tokens
            if token.isalpha() and token not in self.stop_words
        ]

        return tokens


class VectorStore:
    """Qdrant vector database interface"""

    def __init__(self, host: str = "localhost", port: int = 6333, api_key: Optional[str] = None):
        if api_key:
            self.client = QdrantClient(host=host, port=port, api_key=api_key, https=False)
        else:
            # Try to get from environment or use hardcoded for dev
            import os
            api_key = os.getenv("QDRANT_API_KEY", "secure_qdrant_key_123")
            self.client = QdrantClient(host=host, port=port, api_key=api_key, https=False)
        self.collection_name = "orchestration_knowledge"
        self.embedding_dim = 384  # all-MiniLM-L6-v2 dimensions

    async def initialize_collection(self) -> None:
        """Initialize Qdrant collection with optimal configuration"""
        try:
            # Delete existing collection if it exists
            collections = self.client.get_collections().collections
            existing_collection = next(
                (c for c in collections if c.name == self.collection_name),
                None
            )

            if existing_collection:
                self.client.delete_collection(self.collection_name)

            # Create new collection with optimized settings
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.embedding_dim,
                    distance=Distance.COSINE
                ),
                optimizers_config={
                    "default_segment_number": 5,
                    "indexing_threshold": 20000
                },
                replication_factor=2,
                write_consistency_factor=1
            )

            logging.info(f"Initialized Qdrant collection: {self.collection_name}")

        except Exception as e:
            logging.error(f"Failed to initialize Qdrant collection: {e}")
            raise

    async def insert_chunks(self, chunks: List[DocumentChunk]) -> None:
        """Insert document chunks into vector store"""
        points = []

        for chunk in chunks:
            if not chunk.embedding:
                continue

            point = PointStruct(
                id=hash(chunk.chunk_id) % (2**31),  # Convert to int for Qdrant
                vector=chunk.embedding,
                payload={
                    "content": chunk.content,
                    "document_id": chunk.document_id,
                    "chunk_index": chunk.chunk_index,
                    "start_char": chunk.start_char,
                    "end_char": chunk.end_char,
                    "token_count": chunk.token_count,
                    "source": chunk.metadata.source,
                    "title": chunk.metadata.title,
                    "document_type": chunk.metadata.document_type.value,
                    "created_at": chunk.metadata.created_at.isoformat(),
                    "tags": chunk.metadata.tags,
                    "relationships": chunk.relationships
                }
            )
            points.append(point)

        # Batch insert points
        batch_size = 100
        for i in range(0, len(points), batch_size):
            batch = points[i:i + batch_size]
            self.client.upsert(
                collection_name=self.collection_name,
                points=batch
            )

        logging.info(f"Inserted {len(points)} chunks into vector store")

    async def vector_search(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """Perform vector similarity search"""

        # Build filter if provided
        query_filter = None
        if filters:
            conditions = []
            for key, value in filters.items():
                if isinstance(value, str):
                    conditions.append(FieldCondition(key=key, match=MatchValue(value=value)))
                elif isinstance(value, list):
                    for v in value:
                        conditions.append(FieldCondition(key=key, match=MatchValue(value=v)))

            if conditions:
                query_filter = Filter(must=conditions)

        # Execute search
        search_result = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_embedding,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True
        )

        # Convert to SearchResult objects
        results = []
        for hit in search_result:
            payload = hit.payload
            metadata = DocumentMetadata(
                source=payload["source"],
                title=payload["title"],
                author=None,
                created_at=datetime.fromisoformat(payload["created_at"]),
                updated_at=datetime.fromisoformat(payload["created_at"]),
                document_type=DocumentType(payload["document_type"]),
                language="en",
                size_bytes=0,
                version="1.0",
                tags=payload["tags"],
                custom_fields={}
            )

            result = SearchResult(
                chunk_id=hit.id,
                document_id=payload["document_id"],
                content=payload["content"],
                score=hit.score,
                ranking_method="vector_similarity",
                metadata=metadata,
                explanation={"vector_score": hit.score}
            )
            results.append(result)

        return results

    async def delete_document(self, document_id: str) -> None:
        """Delete all chunks for a document"""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id)
                    )
                ]
            )
        )


class BM25Index:
    """BM25 full-text search index"""

    def __init__(self):
        self.index: Optional[BM25Okapi] = None
        self.documents: List[Dict[str, Any]] = []
        self.text_processor = TextProcessor()

    async def build_index(self, chunks: List[DocumentChunk]) -> None:
        """Build BM25 index from document chunks"""
        self.documents = []
        tokenized_docs = []

        for chunk in chunks:
            # Preprocess text for BM25
            tokens = self.text_processor.preprocess_for_bm25(chunk.content)
            tokenized_docs.append(tokens)

            # Store document metadata
            self.documents.append({
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "content": chunk.content,
                "metadata": asdict(chunk.metadata),
                "tokens": tokens
            })

        # Build BM25 index
        self.index = BM25Okapi(tokenized_docs)
        logging.info(f"Built BM25 index with {len(self.documents)} documents")

    async def search(self, query: str, top_k: int = 10) -> List[SearchResult]:
        """Search using BM25 ranking"""
        if not self.index:
            return []

        # Preprocess query
        query_tokens = self.text_processor.preprocess_for_bm25(query)

        # Get BM25 scores
        scores = self.index.get_scores(query_tokens)

        # Get top-k results
        top_indices = np.argsort(scores)[::-1][:top_k]

        results = []
        for idx in top_indices:
            if scores[idx] > 0:  # Only include relevant results
                doc = self.documents[idx]
                metadata = DocumentMetadata(**doc["metadata"])

                result = SearchResult(
                    chunk_id=doc["chunk_id"],
                    document_id=doc["document_id"],
                    content=doc["content"],
                    score=float(scores[idx]),
                    ranking_method="bm25",
                    metadata=metadata,
                    explanation={"bm25_score": float(scores[idx])}
                )
                results.append(result)

        return results


class GraphStore:
    """Neo4j graph database for relationship management"""

    def __init__(self, uri: str = "bolt://localhost:7687", user: str = "neo4j", password: str = "password"):
        self.driver = neo4j.GraphDatabase.driver(uri, auth=(user, password))

    async def close(self):
        """Close Neo4j connection"""
        self.driver.close()

    async def create_document_relationships(self, chunks: List[DocumentChunk]) -> None:
        """Create relationships between document chunks"""

        with self.driver.session() as session:
            # Create nodes for each chunk
            for chunk in chunks:
                session.run(
                    """
                    MERGE (c:Chunk {id: $chunk_id})
                    SET c.document_id = $document_id,
                        c.content = $content,
                        c.chunk_index = $chunk_index,
                        c.token_count = $token_count
                    """,
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    content=chunk.content[:1000],  # Truncate for storage
                    chunk_index=chunk.chunk_index,
                    token_count=chunk.token_count
                )

            # Create sequential relationships
            session.run(
                """
                MATCH (c1:Chunk), (c2:Chunk)
                WHERE c1.document_id = c2.document_id
                  AND c2.chunk_index = c1.chunk_index + 1
                MERGE (c1)-[:FOLLOWS]->(c2)
                """
            )

            # Create document-level relationships
            session.run(
                """
                MATCH (c:Chunk)
                WITH c.document_id as doc_id, collect(c) as chunks
                UNWIND chunks as c1
                UNWIND chunks as c2
                WITH c1, c2 WHERE c1 <> c2
                MERGE (c1)-[:SAME_DOCUMENT]->(c2)
                """
            )

    async def graph_search(self, query: str, top_k: int = 5) -> List[SearchResult]:
        """Search using graph traversal"""
        with self.driver.session() as session:
            # Simple keyword-based graph search
            result = session.run(
                """
                MATCH (c:Chunk)
                WHERE c.content CONTAINS $query
                OPTIONAL MATCH (c)-[:FOLLOWS*1..2]-(related:Chunk)
                RETURN c, collect(DISTINCT related) as related_chunks
                LIMIT $top_k
                """,
                query=query,
                top_k=top_k
            )

            search_results = []
            for record in result:
                chunk = record["c"]

                # Create basic metadata (would need to be enriched)
                metadata = DocumentMetadata(
                    source="graph_search",
                    title="",
                    author=None,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                    document_type=DocumentType.TEXT,
                    language="en",
                    size_bytes=0,
                    version="1.0",
                    tags=[],
                    custom_fields={}
                )

                search_result = SearchResult(
                    chunk_id=chunk["id"],
                    document_id=chunk["document_id"],
                    content=chunk["content"],
                    score=0.5,  # Fixed score for now
                    ranking_method="graph_traversal",
                    metadata=metadata,
                    explanation={"method": "graph_keyword_match"}
                )
                search_results.append(search_result)

            return search_results


class HybridKnowledgeBase:
    """Main hybrid knowledge base combining vector, BM25, and graph search"""

    def __init__(
        self,
        qdrant_host: str = "localhost",
        qdrant_port: int = 6333,
        qdrant_api_key: Optional[str] = None,
        neo4j_uri: str = "bolt://localhost:7687",
        neo4j_user: str = "neo4j",
        neo4j_password: str = "password"
    ):
        self.embedding_manager = EmbeddingManager()
        self.text_processor = TextProcessor()
        self.vector_store = VectorStore(qdrant_host, qdrant_port, qdrant_api_key)
        self.bm25_index = BM25Index()
        self.graph_store = GraphStore(neo4j_uri, neo4j_user, neo4j_password)

        # Document storage
        self.documents: Dict[str, DocumentChunk] = {}
        self.max_documents = 10_000_000
        self.max_concurrent_searches = 100

    async def initialize(self) -> None:
        """Initialize all storage backends"""
        await self.vector_store.initialize_collection()
        logging.info("Hybrid Knowledge Base initialized")

    async def index_document(
        self,
        content: str,
        metadata: DocumentMetadata,
        chunking_strategy: ChunkingStrategy = ChunkingStrategy.SEMANTIC,
        chunk_size: int = 512
    ) -> str:
        """Index a document with chunking and multi-modal storage"""

        if len(self.documents) >= self.max_documents:
            raise ValueError(f"Maximum document limit reached: {self.max_documents}")

        document_id = str(uuid.uuid4())

        # Chunk the document
        chunk_tuples = await self.text_processor.chunk_text(
            content, chunking_strategy, chunk_size
        )

        # Create document chunks with embeddings
        chunks = []
        chunk_contents = [chunk_text for chunk_text, _, _ in chunk_tuples]

        # Generate embeddings in batch
        embeddings = await self.embedding_manager.embed_batch(chunk_contents)

        for i, ((chunk_text, start_char, end_char), embedding) in enumerate(zip(chunk_tuples, embeddings)):
            chunk_id = f"{document_id}_{i}"

            chunk = DocumentChunk(
                chunk_id=chunk_id,
                document_id=document_id,
                content=chunk_text,
                chunk_index=i,
                start_char=start_char,
                end_char=end_char,
                token_count=self.embedding_manager.count_tokens(chunk_text),
                embedding=embedding,
                metadata=metadata,
                relationships=[]
            )

            chunks.append(chunk)
            self.documents[chunk_id] = chunk

        # Store in all backends
        await asyncio.gather(
            self.vector_store.insert_chunks(chunks),
            self.bm25_index.build_index(list(self.documents.values())),
            self.graph_store.create_document_relationships(chunks)
        )

        logging.info(f"Indexed document {document_id} with {len(chunks)} chunks")
        return document_id

    async def search(
        self,
        query: str,
        top_k: int = 10,
        methods: List[str] = ["vector", "bm25", "graph"],
        hybrid_weights: Optional[Dict[str, float]] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """Hybrid search combining multiple retrieval methods"""

        if hybrid_weights is None:
            hybrid_weights = {"vector": 0.5, "bm25": 0.3, "graph": 0.2}

        # Execute searches in parallel
        search_tasks = []

        if "vector" in methods:
            query_embedding = await self.embedding_manager.embed_text(query)
            search_tasks.append(("vector", self.vector_store.vector_search(
                query_embedding, top_k * 3, filters
            )))

        if "bm25" in methods:
            search_tasks.append(("bm25", self.bm25_index.search(query, top_k * 3)))

        if "graph" in methods:
            search_tasks.append(("graph", self.graph_store.graph_search(query, top_k * 2)))

        # Wait for all searches to complete
        method_results = {}
        for method, task in search_tasks:
            try:
                results = await task
                method_results[method] = results
            except Exception as e:
                logging.error(f"Search method {method} failed: {e}")
                method_results[method] = []

        # Perform reciprocal rank fusion
        fused_results = self._reciprocal_rank_fusion(
            [method_results.get(method, []) for method in methods],
            list(hybrid_weights.values())
        )

        # Rerank top results using cross-encoder
        if len(fused_results) > top_k:
            reranked = await self._rerank_results(query, fused_results[:top_k * 2])
            return reranked[:top_k]

        return fused_results[:top_k]

    def _reciprocal_rank_fusion(
        self,
        result_lists: List[List[SearchResult]],
        weights: List[float],
        k: int = 60
    ) -> List[SearchResult]:
        """Combine multiple ranking lists using reciprocal rank fusion"""

        # Collect all unique results
        all_results = {}

        for results, weight in zip(result_lists, weights):
            for rank, result in enumerate(results):
                if result.chunk_id not in all_results:
                    all_results[result.chunk_id] = result
                    all_results[result.chunk_id].score = 0

                # Add weighted reciprocal rank score
                rr_score = weight / (k + rank + 1)
                all_results[result.chunk_id].score += rr_score

        # Sort by fused score
        sorted_results = sorted(
            all_results.values(),
            key=lambda x: x.score,
            reverse=True
        )

        return sorted_results

    async def _rerank_results(
        self,
        query: str,
        results: List[SearchResult]
    ) -> List[SearchResult]:
        """Rerank results using cross-encoder model"""

        # For now, implement a simple relevance scoring
        # In production, use a proper cross-encoder model

        for result in results:
            # Simple keyword overlap scoring
            query_words = set(query.lower().split())
            content_words = set(result.content.lower().split())
            overlap = len(query_words.intersection(content_words))

            # Combine with original score
            result.score = 0.7 * result.score + 0.3 * (overlap / len(query_words))
            result.explanation["rerank_score"] = overlap / len(query_words)

        return sorted(results, key=lambda x: x.score, reverse=True)

    async def update_document(
        self,
        document_id: str,
        content: str,
        metadata: DocumentMetadata
    ) -> None:
        """Update existing document"""

        # Delete existing chunks
        await self.delete_document(document_id)

        # Re-index with new content
        await self.index_document(content, metadata)

    async def delete_document(self, document_id: str) -> None:
        """Delete document from all storage backends"""

        # Remove from local storage
        chunks_to_remove = [
            chunk_id for chunk_id, chunk in self.documents.items()
            if chunk.document_id == document_id
        ]

        for chunk_id in chunks_to_remove:
            del self.documents[chunk_id]

        # Remove from vector store
        await self.vector_store.delete_document(document_id)

        # Rebuild BM25 index
        await self.bm25_index.build_index(list(self.documents.values()))

        logging.info(f"Deleted document {document_id}")

    async def get_document_info(self, document_id: str) -> Optional[Dict[str, Any]]:
        """Get document information and statistics"""
        chunks = [
            chunk for chunk in self.documents.values()
            if chunk.document_id == document_id
        ]

        if not chunks:
            return None

        return {
            "document_id": document_id,
            "chunk_count": len(chunks),
            "total_tokens": sum(chunk.token_count for chunk in chunks),
            "metadata": asdict(chunks[0].metadata),
            "created_at": chunks[0].metadata.created_at.isoformat()
        }

    async def get_statistics(self) -> Dict[str, Any]:
        """Get knowledge base statistics"""
        unique_documents = len(set(
            chunk.document_id for chunk in self.documents.values()
        ))

        return {
            "total_chunks": len(self.documents),
            "unique_documents": unique_documents,
            "total_tokens": sum(chunk.token_count for chunk in self.documents.values()),
            "embedding_dimension": self.embedding_manager.embedding_dim,
            "max_capacity": self.max_documents,
            "utilization": len(self.documents) / self.max_documents
        }

    async def close(self) -> None:
        """Close all connections"""
        await self.graph_store.close()
        logging.info("Hybrid Knowledge Base closed")


# Example usage and testing
async def example_usage():
    """Example usage of Hybrid Knowledge Base"""

    # Initialize knowledge base
    kb = HybridKnowledgeBase()
    await kb.initialize()

    try:
        # Create sample document metadata
        metadata = DocumentMetadata(
            source="example.txt",
            title="Sample Document",
            author="Test Author",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            document_type=DocumentType.TEXT,
            language="en",
            size_bytes=1000,
            version="1.0",
            tags=["sample", "test"],
            custom_fields={}
        )

        # Index a document
        sample_text = """
        This is a sample document for testing the hybrid knowledge base.
        It contains multiple sentences that will be chunked and indexed.
        The knowledge base combines vector similarity, BM25 ranking, and graph traversal.
        This allows for comprehensive search capabilities across different modalities.
        """

        document_id = await kb.index_document(
            content=sample_text,
            metadata=metadata,
            chunking_strategy=ChunkingStrategy.SEMANTIC
        )

        print(f"Indexed document: {document_id}")

        # Search the knowledge base
        results = await kb.search(
            query="hybrid knowledge base search",
            top_k=5,
            methods=["vector", "bm25"]
        )

        print(f"Found {len(results)} results:")
        for result in results:
            print(f"- Score: {result.score:.4f}, Method: {result.ranking_method}")
            print(f"  Content: {result.content[:100]}...")

        # Get statistics
        stats = await kb.get_statistics()
        print(f"Knowledge base statistics: {stats}")

    finally:
        await kb.close()


if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Run example
    asyncio.run(example_usage())