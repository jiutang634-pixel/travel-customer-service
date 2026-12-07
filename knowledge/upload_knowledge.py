"""把平台规则文档上传到 ai-service 知识库（需要 admin 身份）。"""

import json
import os
import urllib.request
import uuid
from pathlib import Path

import jwt

BASE_URL = "http://127.0.0.1:8002"
JWT_SECRET = "ecommerce-secret"
PDF_PATH = Path(__file__).resolve().parent / "旅游平台服务规则.pdf"


def make_admin_token() -> str:
    return jwt.encode({"user_id": "admin", "role": "admin"}, JWT_SECRET, algorithm="HS256")


def upload(token: str, pdf_path: Path) -> dict:
    boundary = f"----dsh{uuid.uuid4().hex}"
    file_bytes = pdf_path.read_bytes()
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{pdf_path.name}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode("utf-8")
    tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
    body = head + file_bytes + tail

    request = urllib.request.Request(
        f"{BASE_URL}/api/v1/knowledge/upload",
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def list_knowledge(token: str) -> list[dict]:
    request = urllib.request.Request(
        f"{BASE_URL}/api/v1/knowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


if __name__ == "__main__":
    admin_token = make_admin_token()
    print("上传结果:", upload(admin_token, PDF_PATH))

    chunks = list_knowledge(admin_token)
    print(f"知识库记录数: {len(chunks)}")
    if chunks:
        content = chunks[-1]["content"]
        print(f"提取字符数: {len(content)}")
        print("提取内容前 300 字:")
        print(content[:300])
