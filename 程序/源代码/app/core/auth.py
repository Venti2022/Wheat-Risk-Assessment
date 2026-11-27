"""本地账户：注册、登录、改密、操作日志。

口令用 PBKDF2-HMAC-SHA256（24 万次迭代 + 每账户随机盐）保存，
数据库里不出现明文；校验用 compare_digest 防时序侧信道。
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime

from . import db

ITERATIONS = 240_000
SALT_BYTES = 16
USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fff]{3,20}$")
PASSWORD_MIN = 6


class AuthError(Exception):
    """账户操作失败，message 可直接展示给用户。"""


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return salt.hex(), digest.hex()


def verify_password(password: str, salt_hex: str, hash_hex: str) -> bool:
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), ITERATIONS
    ).hex()
    return hmac.compare_digest(digest, hash_hex)


def _row_to_user(row) -> dict:
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"] or row["username"],
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


def register(username: str, password: str, display_name: str = "") -> dict:
    username = username.strip()
    display_name = display_name.strip() or username

    if not USERNAME_RE.match(username):
        raise AuthError("用户名需为 3–20 位，可用字母、数字、下划线或中文")
    if len(password) < PASSWORD_MIN:
        raise AuthError(f"密码至少 {PASSWORD_MIN} 位")
    if len(display_name) > 20:
        raise AuthError("昵称最多 20 个字符")

    salt, pwd_hash = hash_password(password)
    try:
        with db.connect() as con:
            cur = con.execute(
                "INSERT INTO users (username, display_name, salt, pwd_hash, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (username, display_name, salt, pwd_hash, _now()),
            )
            user_id = int(cur.lastrowid)
            con.execute(
                "INSERT INTO user_settings (user_id, theme, updated_at) VALUES (?, 'light', ?)",
                (user_id, _now()),
            )
            con.execute(
                "INSERT INTO activity (user_id, action, detail, created_at) VALUES (?, ?, ?, ?)",
                (user_id, "register", "创建本地账户", _now()),
            )
            row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    except Exception as exc:  # sqlite3.IntegrityError: 用户名重复
        if "UNIQUE" in str(exc):
            raise AuthError("该用户名已被注册，请换一个") from exc
        raise
    return _row_to_user(row)


def login(username: str, password: str) -> dict:
    username = username.strip()
    if not username or not password:
        raise AuthError("请输入用户名和密码")

    with db.connect() as con:
        row = con.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        # 统一报错，避免暴露"该用户名是否存在"
        if row is None or not verify_password(password, row["salt"], row["pwd_hash"]):
            raise AuthError("用户名或密码不正确")
        con.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?", (_now(), row["id"])
        )
        con.execute(
            "INSERT INTO activity (user_id, action, detail, created_at) VALUES (?, ?, ?, ?)",
            (row["id"], "login", "登录成功", _now()),
        )
        row = con.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
    return _row_to_user(row)


def change_password(user_id: int, old_password: str, new_password: str) -> None:
    if len(new_password) < PASSWORD_MIN:
        raise AuthError(f"新密码至少 {PASSWORD_MIN} 位")
    with db.connect() as con:
        row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise AuthError("账户不存在")
        if not verify_password(old_password, row["salt"], row["pwd_hash"]):
            raise AuthError("原密码不正确")
        salt, pwd_hash = hash_password(new_password)
        con.execute(
            "UPDATE users SET salt = ?, pwd_hash = ? WHERE id = ?",
            (salt, pwd_hash, user_id),
        )
        con.execute(
            "INSERT INTO activity (user_id, action, detail, created_at) VALUES (?, ?, ?, ?)",
            (user_id, "change_password", "修改密码", _now()),
        )


def log_activity(user_id: int, action: str, detail: str = "") -> None:
    with db.connect() as con:
        con.execute(
            "INSERT INTO activity (user_id, action, detail, created_at) VALUES (?, ?, ?, ?)",
            (user_id, action, detail, _now()),
        )
