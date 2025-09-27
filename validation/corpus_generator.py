#!/usr/bin/env python3
"""
10K Document Corpus Generator and Retrieval Testing
Validates EM@3 ≥0.70 on a 10k-doc corpus; P95 retrieval latency ≤1.5s
"""

import asyncio
import json
import logging
import random
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass, asdict
import hashlib
import string

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class Document:
    """Document structure for corpus"""
    id: str
    title: str
    content: str
    category: str
    tags: List[str]
    metadata: Dict[str, Any]
    created_at: str

@dataclass
class QueryResult:
    """Query result with relevance scoring"""
    document_id: str
    score: float
    rank: int
    retrieval_method: str

@dataclass
class RetrievalTest:
    """Retrieval test case"""
    query_id: str
    query: str
    expected_docs: List[str]  # Ground truth document IDs
    retrieved_docs: List[QueryResult]
    em_at_3: float
    latency_ms: float
    timestamp: str

class CorpusGenerator:
    """Generate diverse 10K document corpus"""

    def __init__(self, target_size: int = 10000):
        self.target_size = target_size
        self.documents: List[Document] = []

        # Content templates for different document types
        self.templates = {
            "technical": [
                "API documentation for {technology} framework",
                "Installation guide for {technology}",
                "Configuration tutorial for {technology}",
                "Troubleshooting common {technology} issues",
                "Performance optimization in {technology}",
                "Security best practices for {technology}",
                "Integration patterns with {technology}",
                "Testing strategies for {technology} applications"
            ],
            "business": [
                "Market analysis for {industry} sector",
                "Strategic planning in {industry}",
                "Financial projections for {industry} companies",
                "Regulatory compliance in {industry}",
                "Customer acquisition strategies in {industry}",
                "Risk management for {industry} businesses",
                "Digital transformation in {industry}",
                "Supply chain optimization in {industry}"
            ],
            "research": [
                "Literature review on {topic}",
                "Experimental methodology for {topic} studies",
                "Statistical analysis of {topic} data",
                "Case study: {topic} implementation",
                "Comparative analysis of {topic} approaches",
                "Meta-analysis of {topic} research",
                "Future directions in {topic} research",
                "Ethical considerations in {topic} studies"
            ],
            "educational": [
                "Introduction to {subject}",
                "Advanced concepts in {subject}",
                "Practical exercises for {subject}",
                "Assessment methods in {subject}",
                "Learning objectives for {subject}",
                "Curriculum design for {subject}",
                "Student engagement in {subject}",
                "Professional development in {subject}"
            ]
        }

        # Technology/domain terms
        self.tech_terms = [
            "Python", "JavaScript", "React", "Docker", "Kubernetes", "AWS", "Azure",
            "Machine Learning", "AI", "Blockchain", "DevOps", "Microservices",
            "GraphQL", "REST API", "Database", "MongoDB", "PostgreSQL", "Redis",
            "TensorFlow", "PyTorch", "Scikit-learn", "Pandas", "NumPy"
        ]

        self.industries = [
            "Healthcare", "Finance", "Technology", "Manufacturing", "Retail",
            "Education", "Government", "Energy", "Transportation", "Media",
            "Real Estate", "Telecommunications", "Agriculture", "Aerospace"
        ]

        self.subjects = [
            "Mathematics", "Physics", "Chemistry", "Biology", "Computer Science",
            "Psychology", "Economics", "History", "Literature", "Philosophy",
            "Engineering", "Medicine", "Law", "Business", "Art"
        ]

        self.topics = [
            "Climate Change", "Artificial Intelligence", "Quantum Computing",
            "Biotechnology", "Renewable Energy", "Space Exploration",
            "Social Media", "Cybersecurity", "Data Privacy", "Urban Planning"
        ]

    def generate_document_content(self, category: str, title: str) -> str:
        """Generate realistic document content"""
        paragraphs = []

        # Introduction paragraph
        intro_sentences = [
            f"This document provides comprehensive coverage of {title.lower()}.",
            f"The following analysis examines key aspects of {title.lower()}.",
            f"This guide offers practical insights into {title.lower()}.",
            f"Understanding {title.lower()} is essential for modern professionals."
        ]
        paragraphs.append(random.choice(intro_sentences))

        # Content paragraphs (3-8 paragraphs)
        num_paragraphs = random.randint(3, 8)
        for i in range(num_paragraphs):
            sentences = []
            sentence_count = random.randint(3, 6)

            for j in range(sentence_count):
                if category == "technical":
                    sentence_templates = [
                        f"Implementation requires careful consideration of {random.choice(self.tech_terms)} integration.",
                        f"Performance metrics show significant improvement when using {random.choice(self.tech_terms)}.",
                        f"The architecture supports scalable deployment across {random.choice(self.tech_terms)} environments.",
                        f"Security protocols must include {random.choice(self.tech_terms)} best practices.",
                        f"Testing frameworks should incorporate {random.choice(self.tech_terms)} validation."
                    ]
                elif category == "business":
                    sentence_templates = [
                        f"Market research indicates growing demand in the {random.choice(self.industries)} sector.",
                        f"Strategic initiatives focus on {random.choice(self.industries)} expansion opportunities.",
                        f"Financial analysis reveals key trends in {random.choice(self.industries)} markets.",
                        f"Competitive advantages emerge through {random.choice(self.industries)} innovation.",
                        f"Customer segments show distinct preferences in {random.choice(self.industries)} offerings."
                    ]
                elif category == "research":
                    sentence_templates = [
                        f"Studies demonstrate significant correlation in {random.choice(self.topics)} research.",
                        f"Methodology incorporates established protocols for {random.choice(self.topics)} analysis.",
                        f"Results indicate promising directions for {random.choice(self.topics)} applications.",
                        f"Statistical significance supports hypotheses regarding {random.choice(self.topics)}.",
                        f"Peer review validates findings related to {random.choice(self.topics)} outcomes."
                    ]
                else:  # educational
                    sentence_templates = [
                        f"Learning objectives emphasize practical application of {random.choice(self.subjects)} concepts.",
                        f"Assessment methods evaluate student understanding of {random.choice(self.subjects)} principles.",
                        f"Curriculum design integrates current {random.choice(self.subjects)} developments.",
                        f"Student engagement increases through interactive {random.choice(self.subjects)} activities.",
                        f"Professional development supports effective {random.choice(self.subjects)} instruction."
                    ]

                sentences.append(random.choice(sentence_templates))

            paragraphs.append(" ".join(sentences))

        # Conclusion paragraph
        conclusion_sentences = [
            f"In conclusion, {title.lower()} represents a critical area for future development.",
            f"The implications of {title.lower()} extend across multiple domains.",
            f"Continued research in {title.lower()} will yield significant benefits.",
            f"Best practices for {title.lower()} should be regularly updated and refined."
        ]
        paragraphs.append(random.choice(conclusion_sentences))

        return "\n\n".join(paragraphs)

    def generate_tags(self, category: str, title: str) -> List[str]:
        """Generate relevant tags for document"""
        base_tags = [category]

        if category == "technical":
            base_tags.extend(random.sample(self.tech_terms, random.randint(2, 4)))
        elif category == "business":
            base_tags.extend(random.sample(self.industries, random.randint(1, 3)))
        elif category == "research":
            base_tags.extend(random.sample(self.topics, random.randint(1, 3)))
        elif category == "educational":
            base_tags.extend(random.sample(self.subjects, random.randint(1, 2)))

        # Add some generic tags
        generic_tags = ["analysis", "guide", "overview", "best-practices", "tutorial",
                       "reference", "documentation", "methodology", "framework", "strategy"]
        base_tags.extend(random.sample(generic_tags, random.randint(1, 3)))

        return list(set(base_tags))  # Remove duplicates

    def generate_document(self, doc_id: int) -> Document:
        """Generate a single document"""
        category = random.choice(list(self.templates.keys()))
        template = random.choice(self.templates[category])

        # Select appropriate term based on category
        if category == "technical":
            term = random.choice(self.tech_terms)
        elif category == "business":
            term = random.choice(self.industries)
        elif category == "research":
            term = random.choice(self.topics)
        else:  # educational
            term = random.choice(self.subjects)

        title = template.format(technology=term, industry=term, topic=term, subject=term)
        content = self.generate_document_content(category, title)
        tags = self.generate_tags(category, title)

        created_at = datetime.now() - timedelta(days=random.randint(0, 365))

        document = Document(
            id=f"doc_{doc_id:06d}",
            title=title,
            content=content,
            category=category,
            tags=tags,
            metadata={
                "word_count": len(content.split()),
                "char_count": len(content),
                "complexity": random.choice(["basic", "intermediate", "advanced"]),
                "version": f"1.{random.randint(0, 9)}",
                "author": f"author_{random.randint(1, 100)}",
                "department": random.choice(["Engineering", "Research", "Marketing", "Education"])
            },
            created_at=created_at.isoformat()
        )

        return document

    def generate_corpus(self) -> List[Document]:
        """Generate the complete document corpus"""
        logger.info(f"📚 Generating {self.target_size} documents...")

        self.documents = []
        batch_size = 1000

        for batch_start in range(0, self.target_size, batch_size):
            batch_end = min(batch_start + batch_size, self.target_size)
            logger.info(f"  📄 Generating documents {batch_start} to {batch_end-1}...")

            for doc_id in range(batch_start, batch_end):
                document = self.generate_document(doc_id)
                self.documents.append(document)

        logger.info(f"✅ Generated {len(self.documents)} documents")

        # Generate statistics
        stats = self.generate_corpus_stats()
        logger.info(f"📊 Corpus statistics:")
        logger.info(f"  Categories: {stats['categories']}")
        logger.info(f"  Average words per doc: {stats['avg_words']:.1f}")
        logger.info(f"  Total unique tags: {stats['unique_tags']}")

        return self.documents

    def generate_corpus_stats(self) -> Dict[str, Any]:
        """Generate corpus statistics"""
        if not self.documents:
            return {}

        categories = {}
        total_words = 0
        all_tags = set()

        for doc in self.documents:
            cat = doc.category
            categories[cat] = categories.get(cat, 0) + 1
            total_words += doc.metadata.get("word_count", 0)
            all_tags.update(doc.tags)

        return {
            "total_documents": len(self.documents),
            "categories": categories,
            "avg_words": total_words / len(self.documents) if self.documents else 0,
            "total_words": total_words,
            "unique_tags": len(all_tags),
            "all_tags": sorted(list(all_tags))
        }

    def save_corpus(self, filepath: str = "validation/corpus_10k.json"):
        """Save corpus to file"""
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)

        corpus_data = {
            "metadata": {
                "generated_at": datetime.now().isoformat(),
                "document_count": len(self.documents),
                "generator_version": "1.0.0"
            },
            "statistics": self.generate_corpus_stats(),
            "documents": [asdict(doc) for doc in self.documents]
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(corpus_data, f, indent=2, ensure_ascii=False)

        logger.info(f"💾 Corpus saved to {filepath}")
        return filepath

class RetrievalTester:
    """Test retrieval performance on the corpus"""

    def __init__(self, corpus_file: str):
        self.corpus_file = corpus_file
        self.documents: List[Document] = []
        self.test_results: List[RetrievalTest] = []

    def load_corpus(self):
        """Load corpus from file"""
        logger.info(f"📖 Loading corpus from {self.corpus_file}...")

        with open(self.corpus_file, 'r', encoding='utf-8') as f:
            corpus_data = json.load(f)

        self.documents = [
            Document(**doc_data) for doc_data in corpus_data["documents"]
        ]

        logger.info(f"✅ Loaded {len(self.documents)} documents")

    def generate_test_queries(self, num_queries: int = 100) -> List[Tuple[str, str, List[str]]]:
        """Generate test queries with ground truth"""
        logger.info(f"🔍 Generating {num_queries} test queries...")

        queries = []

        # Sample documents to create queries from
        sample_docs = random.sample(self.documents, min(num_queries, len(self.documents)))

        for i, doc in enumerate(sample_docs):
            # Create query based on document content
            query_templates = [
                f"{doc.category} {random.choice(doc.tags)}",
                f"how to {doc.title.split()[0].lower()} {random.choice(doc.tags)}",
                f"{random.choice(doc.tags)} documentation",
                f"{doc.category} best practices",
                f"{random.choice(doc.tags)} tutorial"
            ]

            query = random.choice(query_templates)

            # Find related documents (ground truth)
            related_docs = []
            for other_doc in self.documents:
                if other_doc.id == doc.id:
                    related_docs.append(other_doc.id)
                elif (other_doc.category == doc.category or
                      len(set(other_doc.tags) & set(doc.tags)) >= 2):
                    related_docs.append(other_doc.id)

            # Limit to top 10 most relevant
            related_docs = related_docs[:10]

            query_id = f"query_{i:03d}"
            queries.append((query_id, query, related_docs))

        logger.info(f"✅ Generated {len(queries)} test queries")
        return queries

    def simulate_bm25_search(self, query: str, top_k: int = 10) -> List[QueryResult]:
        """Simulate BM25 full-text search"""
        query_terms = query.lower().split()
        results = []

        for doc in self.documents:
            # Simple scoring based on term frequency
            doc_text = (doc.title + " " + doc.content + " " + " ".join(doc.tags)).lower()
            score = 0.0

            for term in query_terms:
                if term in doc_text:
                    # Simple TF-IDF approximation
                    tf = doc_text.count(term)
                    score += tf * 0.1

            if score > 0:
                results.append(QueryResult(
                    document_id=doc.id,
                    score=score,
                    rank=0,  # Will be set after sorting
                    retrieval_method="bm25"
                ))

        # Sort by score and assign ranks
        results.sort(key=lambda x: x.score, reverse=True)
        for i, result in enumerate(results[:top_k]):
            result.rank = i + 1

        return results[:top_k]

    def simulate_vector_search(self, query: str, top_k: int = 10) -> List[QueryResult]:
        """Simulate vector similarity search"""
        # Simple simulation using string similarity
        import difflib

        query_normalized = query.lower()
        results = []

        for doc in self.documents:
            # Combine doc fields for similarity
            doc_text = (doc.title + " " + " ".join(doc.tags)).lower()

            # Use difflib for simple similarity
            similarity = difflib.SequenceMatcher(None, query_normalized, doc_text).ratio()

            # Add some randomness to simulate embedding similarity
            similarity += random.uniform(-0.1, 0.1)
            similarity = max(0.0, min(1.0, similarity))

            if similarity > 0.1:  # Threshold
                results.append(QueryResult(
                    document_id=doc.id,
                    score=similarity,
                    rank=0,
                    retrieval_method="vector"
                ))

        # Sort and rank
        results.sort(key=lambda x: x.score, reverse=True)
        for i, result in enumerate(results[:top_k]):
            result.rank = i + 1

        return results[:top_k]

    def calculate_em_at_3(self, retrieved_docs: List[QueryResult], ground_truth: List[str]) -> float:
        """Calculate Exact Match at 3 (EM@3)"""
        if not ground_truth:
            return 0.0

        # Get top 3 retrieved document IDs
        top_3_ids = [doc.document_id for doc in retrieved_docs[:3]]

        # Check how many ground truth docs are in top 3
        matches = len(set(top_3_ids) & set(ground_truth))

        # EM@3 is the fraction of ground truth docs found in top 3
        return matches / min(3, len(ground_truth))

    async def test_retrieval_latency(self, query: str) -> Tuple[List[QueryResult], float]:
        """Test retrieval latency"""
        start_time = time.perf_counter()

        # Simulate hybrid search (BM25 + Vector)
        bm25_results = self.simulate_bm25_search(query, 5)
        vector_results = self.simulate_vector_search(query, 5)

        # Combine results (simple fusion)
        combined_results = {}

        for result in bm25_results:
            combined_results[result.document_id] = result.score * 0.6

        for result in vector_results:
            doc_id = result.document_id
            if doc_id in combined_results:
                combined_results[doc_id] += result.score * 0.4
            else:
                combined_results[doc_id] = result.score * 0.4

        # Create final ranked results
        final_results = []
        for doc_id, score in sorted(combined_results.items(), key=lambda x: x[1], reverse=True):
            final_results.append(QueryResult(
                document_id=doc_id,
                score=score,
                rank=len(final_results) + 1,
                retrieval_method="hybrid"
            ))

        end_time = time.perf_counter()
        latency_ms = (end_time - start_time) * 1000

        return final_results[:10], latency_ms

    async def run_retrieval_tests(self, num_queries: int = 100) -> Dict[str, Any]:
        """Run comprehensive retrieval tests"""
        logger.info(f"🧪 Running retrieval tests on {len(self.documents)} documents...")

        test_queries = self.generate_test_queries(num_queries)
        self.test_results = []

        for query_id, query, ground_truth in test_queries:
            retrieved_docs, latency_ms = await self.test_retrieval_latency(query)
            em_at_3 = self.calculate_em_at_3(retrieved_docs, ground_truth)

            test_result = RetrievalTest(
                query_id=query_id,
                query=query,
                expected_docs=ground_truth,
                retrieved_docs=retrieved_docs,
                em_at_3=em_at_3,
                latency_ms=latency_ms,
                timestamp=datetime.now().isoformat()
            )

            self.test_results.append(test_result)

        # Calculate aggregate statistics
        em_scores = [test.em_at_3 for test in self.test_results]
        latencies = [test.latency_ms for test in self.test_results]

        latencies.sort()
        p95_index = int(0.95 * len(latencies))
        p95_latency = latencies[p95_index] if latencies else 0.0

        results = {
            "test_metadata": {
                "corpus_size": len(self.documents),
                "num_queries": len(test_queries),
                "timestamp": datetime.now().isoformat()
            },
            "performance_metrics": {
                "mean_em_at_3": sum(em_scores) / len(em_scores) if em_scores else 0.0,
                "median_em_at_3": sorted(em_scores)[len(em_scores)//2] if em_scores else 0.0,
                "mean_latency_ms": sum(latencies) / len(latencies) if latencies else 0.0,
                "p95_latency_ms": p95_latency,
                "p99_latency_ms": latencies[int(0.99 * len(latencies))] if latencies else 0.0
            },
            "validation_results": {
                "em_at_3_target": 0.70,
                "em_at_3_achieved": sum(em_scores) / len(em_scores) if em_scores else 0.0,
                "em_at_3_passed": (sum(em_scores) / len(em_scores) if em_scores else 0.0) >= 0.70,
                "latency_target_ms": 1500.0,
                "latency_achieved_ms": p95_latency,
                "latency_passed": p95_latency <= 1500.0
            },
            "detailed_results": [asdict(test) for test in self.test_results]
        }

        # Log results
        logger.info("📊 RETRIEVAL TEST RESULTS:")
        logger.info(f"  📈 Mean EM@3: {results['performance_metrics']['mean_em_at_3']:.3f}")
        logger.info(f"  ⏱️  P95 Latency: {results['performance_metrics']['p95_latency_ms']:.1f}ms")

        em_status = "✅" if results['validation_results']['em_at_3_passed'] else "❌"
        latency_status = "✅" if results['validation_results']['latency_passed'] else "❌"

        logger.info(f"  {em_status} EM@3 ≥0.70: {results['validation_results']['em_at_3_achieved']:.3f}")
        logger.info(f"  {latency_status} P95 ≤1.5s: {results['validation_results']['latency_achieved_ms']:.1f}ms")

        if results['validation_results']['em_at_3_passed'] and results['validation_results']['latency_passed']:
            logger.info("🎉 Retrieval tests PASSED!")
        else:
            logger.error("💥 Retrieval tests FAILED!")

        return results

async def main():
    """Main entry point"""
    # Generate corpus
    generator = CorpusGenerator(target_size=10000)
    corpus = generator.generate_corpus()
    corpus_file = generator.save_corpus()

    # Test retrieval
    tester = RetrievalTester(corpus_file)
    tester.load_corpus()
    results = await tester.run_retrieval_tests(100)

    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = f"validation/retrieval_test_results_{timestamp}.json"

    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, default=str)

    logger.info(f"💾 Results saved to {results_file}")
    return results

if __name__ == "__main__":
    asyncio.run(main())