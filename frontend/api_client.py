"""HTTP client communicating with the FastAPI backend API."""

import os
from typing import Any

import requests

DEFAULT_API_BASE_URL = os.getenv("BACKEND_API_URL", "http://127.0.0.1:8000")


class APIError(RuntimeError):
    """Raised when the FastAPI backend returns an HTTP error or is unreachable."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class BackendClient:
    """Stateless wrapper around the Smart University Assistant REST API."""

    def __init__(self, base_url: str | None = None, token: str | None = None) -> None:
        self.base_url = (base_url or DEFAULT_API_BASE_URL).rstrip("/")
        self.token = token

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        timeout: int = 30,
        **kwargs: Any,
    ) -> Any:
        url = f"{self.base_url}{path}"
        headers = kwargs.pop("headers", {})
        headers = {**self._headers(), **headers}
        try:
            resp = requests.request(
                method=method,
                url=url,
                headers=headers,
                timeout=timeout,
                **kwargs,
            )
        except requests.RequestException as exc:
            raise APIError(
                f"Cannot reach backend API at {self.base_url}. Ensure FastAPI is running. ({exc})"
            ) from exc

        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except ValueError:
                detail = resp.text or f"HTTP {resp.status_code}"
            raise APIError(str(detail), status_code=resp.status_code)

        if not resp.text:
            return {}
        return resp.json()

    def health(self) -> dict:
        return self._request("GET", "/api/health", timeout=5)

    # --- Auth ---
    def register_student(
        self,
        full_name: str,
        email: str,
        password: str,
        student_id: str,
        department: str | None = None,
        semester: str | None = None,
    ) -> dict:
        return self._request(
            "POST",
            "/api/auth/register",
            json={
                "full_name": full_name,
                "email": email,
                "password": password,
                "student_id": student_id,
                "department": department or None,
                "semester": semester or None,
            },
        )

    def login(self, email: str, password: str) -> dict:
        return self._request(
            "POST",
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def admin_login(self, email: str, password: str) -> dict:
        return self._request(
            "POST",
            "/api/auth/admin/login",
            json={"email": email, "password": password},
        )

    def get_me(self) -> dict:
        return self._request("GET", "/api/auth/me")

    def update_profile(
        self,
        full_name: str,
        department: str | None,
        semester: str | None,
    ) -> dict:
        return self._request(
            "PATCH",
            "/api/auth/me",
            json={
                "full_name": full_name,
                "department": department,
                "semester": semester,
            },
        )

    # --- Documents ---
    def list_documents(self) -> list[dict]:
        return self._request("GET", "/api/documents")

    def get_document_detail(self, document_id: int) -> dict:
        return self._request("GET", f"/api/documents/{document_id}")

    def upload_document(
        self,
        filename: str,
        file_bytes: bytes,
        content_type: str,
        title: str,
        category: str,
        description: str | None = None,
    ) -> dict:
        files = {"file": (filename, file_bytes, content_type)}
        data = {
            "title": title,
            "category": category,
            "description": description or "",
        }
        return self._request(
            "POST",
            "/api/documents/upload",
            files=files,
            data=data,
            timeout=120,
        )

    def reindex_document(self, document_id: int) -> dict:
        return self._request("POST", f"/api/documents/{document_id}/reindex", timeout=120)

    def delete_document(self, document_id: int) -> dict:
        return self._request("DELETE", f"/api/documents/{document_id}")

    # --- Chat / RAG ---
    def ask_question(
        self,
        question: str,
        conversation_id: int | None = None,
        top_k: int | None = None,
    ) -> dict:
        payload: dict[str, Any] = {"question": question}
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        if top_k is not None:
            payload["top_k"] = top_k
        return self._request("POST", "/api/chat/ask", json=payload, timeout=90)

    def list_conversations(self) -> list[dict]:
        return self._request("GET", "/api/chat/conversations")

    def get_conversation(self, conversation_id: int) -> dict:
        return self._request("GET", f"/api/chat/conversations/{conversation_id}")

    def delete_conversation(self, conversation_id: int) -> dict:
        return self._request("DELETE", f"/api/chat/conversations/{conversation_id}")

    # --- Admin ---
    def get_admin_stats(self) -> dict:
        return self._request("GET", "/api/admin/stats")

    def list_students(self) -> list[dict]:
        return self._request("GET", "/api/admin/students")

    def toggle_student_active(self, user_id: int) -> dict:
        return self._request("PATCH", f"/api/admin/students/{user_id}/toggle-active")

    def get_system_logs(self, lines: int = 120) -> dict:
        return self._request("GET", f"/api/admin/logs?lines={lines}")
