import numpy as np
from google.genai import types
from app.ai.gemini import IntelligenceError, provider


def embed(settings, texts):
    contents = [types.Content(parts=[types.Part.from_text(text=text)]) for text in texts]
    with provider(settings) as models:
        result = models.embed_content(model=settings.embedding_model, contents=contents,
            config=types.EmbedContentConfig(output_dimensionality=settings.embedding_dim))
        vectors = np.asarray([entry.values for entry in result.embeddings or []], dtype="<f4")
        if vectors.shape != (len(texts), settings.embedding_dim) or not np.isfinite(vectors).all():
            raise IntelligenceError("Gemini returned incompatible embedding dimensions or values.", 502)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or (norms == 0).any():
            raise IntelligenceError("Gemini returned an invalid embedding.", 502)
        return vectors / norms
