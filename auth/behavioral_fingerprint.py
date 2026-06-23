from __future__ import annotations

import time
from collections import defaultdict

from auth.models import UserSession


class BehavioralFingerprintStore:
    def __init__(self) -> None:
        self._sessions: dict[str, UserSession] = {}
        self._query_embeddings: dict[str, list[tuple[float, list[float]]]] = defaultdict(list)
        self._threat_actor_profiles: dict[str, dict] = {}

    def get_or_create_session(self, session_id: str, auth: AuthContext) -> UserSession:
        if session_id not in self._sessions:
            self._sessions[session_id] = UserSession(
                session_id=session_id,
                user_id=auth.user_id,
                auth=auth,
            )
        return self._sessions[session_id]

    def record_query(self, session_id: str, query: str, embedding: list[float] | None = None) -> None:
        session = self._sessions.get(session_id)
        if session is None:
            return

        session.query_count += 1
        now = time.time()

        if embedding is not None:
            self._query_embeddings[session_id].append((now, embedding))

    def compute_threat_score(self, session_id: str) -> float:
        session = self._sessions.get(session_id)
        if session is None or session.query_count < 2:
            return 0.0

        score = 0.0

        # query velocity
        embeddings = self._query_embeddings.get(session_id, [])
        if len(embeddings) >= 2:
            times = [t for t, _ in embeddings]
            span = times[-1] - times[0]
            if span > 0:
                velocity = len(embeddings) / span
                if velocity > 2.0:
                    score += min(velocity / 10.0, 0.3)

        # semantic drift
        if len(embeddings) >= 3:
            import numpy as np
            from sklearn.metrics.pairwise import cosine_similarity

            vecs = [e for _, e in embeddings]
            similarities = []
            for i in range(1, len(vecs)):
                sim = cosine_similarity([vecs[i - 1]], [vecs[i]])[0][0]
                similarities.append(sim)
            avg_sim = float(np.mean(similarities)) if similarities else 1.0
            if avg_sim < 0.3:
                score += (1.0 - avg_sim) * 0.3

        session.threat_score = max(session.threat_score, score)
        return session.threat_score

    def add_threat_actor_profile(self, actor_id: str, profile: dict) -> None:
        self._threat_actor_profiles[actor_id] = profile

    def match_threat_actor(self, embedding: list[float]) -> tuple[str | None, float]:
        import numpy as np
        from sklearn.metrics.pairwise import cosine_similarity

        best_match = None
        best_score = 0.0
        for actor_id, profile in self._threat_actor_profiles.items():
            profile_emb = profile.get("embedding")
            if profile_emb is not None:
                sim = float(cosine_similarity([embedding], [profile_emb])[0][0])
                if sim > best_score:
                    best_score = sim
                    best_match = actor_id
        return best_match, best_score


fingerprint_store = BehavioralFingerprintStore()
