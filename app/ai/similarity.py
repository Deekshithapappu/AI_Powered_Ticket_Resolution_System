from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.models.knowledge import ResolvedKnowledgeBase
from typing import List, Dict, Any

async def get_similar_tickets(
    db: AsyncSession, 
    title: str, 
    description: str, 
    limit: int = 3
) -> List[Dict[str, Any]]:
    """Retrieves similar resolved tickets from knowledge base using TF-IDF and Cosine Similarity."""
    # Query all records from ResolvedKnowledgeBase
    query = select(ResolvedKnowledgeBase)
    result = await db.execute(query)
    kb_records = result.scalars().all()
    
    if not kb_records:
        return []
        
    # Prepare documents for TF-IDF vectorization
    corpus = [f"{record.title} {record.description}" for record in kb_records]
    
    try:
        # Vectorize corpus
        vectorizer = TfidfVectorizer(stop_words='english')
        tfidf_matrix = vectorizer.fit_transform(corpus)
        
        # Vectorize input query
        query_text = f"{title} {description}"
        query_vector = vectorizer.transform([query_text])
        
        # Calculate similarity scores
        similarity_scores = cosine_similarity(query_vector, tfidf_matrix)[0]
        
        # Zip scores with records
        ranked_records = []
        for score, record in zip(similarity_scores, kb_records):
            ranked_records.append({
                "ticket_id": record.ticket_id,
                "title": record.title,
                "description": record.description,
                "resolution": record.resolution,
                "similarity_score": float(score)
            })
            
        # Sort by score descending and return top limit
        ranked_records.sort(key=lambda x: x["similarity_score"], reverse=True)
        return ranked_records[:limit]
        
    except Exception as e:
        # If vectorization fails (e.g. empty dictionary or vocabulary), fallback
        return [
            {
                "ticket_id": record.ticket_id,
                "title": record.title,
                "description": record.description,
                "resolution": record.resolution,
                "similarity_score": 0.0
            }
            for record in kb_records[:limit]
        ]
