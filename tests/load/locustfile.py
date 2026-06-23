from locust import HttpUser, task, between, tag
import json
import uuid


class ChatbotUser(HttpUser):
    wait_time = between(2, 5)
    seen_sessions = set()

    def on_start(self):
        self.session_id = str(uuid.uuid4())
        self.token = ""

    @tag("health")
    @task(5)
    def health_check(self):
        with self.client.get("/health", name="/health", catch_response=True) as resp:
            if resp.status_code != 200:
                resp.failure(f"Health check failed: {resp.status_code}")

    @tag("chat")
    @task(10)
    def chat_simple(self):
        queries = [
            "What is the Q3 budget?",
            "Show me revenue data",
            "Summarize the latest report",
            "Who are the key stakeholders?",
            "What departments are involved?",
        ]
        query = queries[self.session_id.__hash__() % len(queries)]
        with self.client.post(
            "/chat",
            json={"query": query, "session_id": self.session_id, "stream": False},
            name="/chat",
            catch_response=True,
        ) as resp:
            if resp.status_code == 200:
                data = resp.json()
                if "answer" not in data:
                    resp.failure("Missing 'answer' in response")
            elif resp.status_code == 403:
                resp.success()
            elif resp.status_code == 429:
                resp.success()
            else:
                resp.failure(f"Unexpected status: {resp.status_code}")

    @tag("chat-stream")
    @task(3)
    def chat_stream(self):
        with self.client.post(
            "/chat/stream",
            json={"query": "Tell me about the project timeline", "session_id": self.session_id, "stream": True},
            name="/chat/stream",
            catch_response=True,
            stream=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"Stream failed: {resp.status_code}")
                return

            has_final = False
            for line in resp.iter_lines():
                if line.startswith("data: "):
                    try:
                        data = json.loads(line[6:])
                        if data.get("type") == "final":
                            has_final = True
                    except json.JSONDecodeError:
                        continue

            if not has_final:
                resp.failure("Stream ended without final event")

    @tag("documents")
    @task(2)
    def list_documents(self):
        with self.client.get("/documents", name="/documents", catch_response=True) as resp:
            if resp.status_code == 200:
                data = resp.json()
                if "documents" not in data:
                    resp.failure("Missing 'documents' in response")

    @tag("metrics")
    @task(2)
    def get_metrics(self):
        with self.client.get("/admin/metrics", name="/admin/metrics", catch_response=True) as resp:
            if resp.status_code != 200:
                resp.failure(f"Metrics failed: {resp.status_code}")

    @tag("feedback")
    @task(3)
    def submit_feedback(self):
        with self.client.post(
            "/feedback",
            json={
                "session_id": self.session_id,
                "query": "test query",
                "answer": "test answer",
                "rating": 5,
                "comment": "Great response",
            },
            name="/feedback",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"Feedback failed: {resp.status_code}")
            else:
                data = resp.json()
                if data.get("status") != "recorded":
                    resp.failure("Feedback not recorded")
