#!/usr/bin/env python
"""
豆包登录 — 首次运行弹出浏览器手动登录，保存 session 到本地目录。

用法:
    uv run python scripts/login.py

登录成功后自动保存 session 到 .browser-data/doubao/ 目录，
后续 generate.py 会自动复用这个 session。

如果已有保存的 session，加 --check 验证是否还有效。
"""

import asyncio
import sys
import os
from pathlib import Path

if os.name == "nt":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
USER_DATA_DIR = PROJECT_ROOT / ".browser-data" / "doubao"
USER_DATA_DIR = USER_DATA_DIR.resolve()

LOGGED_IN_SELECTORS = [
    'button[name="lzw"]',
    '[class*="user-name"]',
    '[class*="avatar"]',
]


async def check_logged_in(page) -> bool:
    """检查页面是否已登录"""
    for selector in LOGGED_IN_SELECTORS:
        try:
            el = await page.query_selector(selector)
            if el:
                visible = await el.is_visible()
                if visible:
                    return True
        except Exception:
            continue
    # 检查是否有登录按钮（有则未登录）
    login_btn = await page.query_selector('button:has-text("登录")')
    if login_btn:
        visible = await login_btn.is_visible()
        if visible:
            return False
    return False


async def wait_for_login(page, timeout: int = 120) -> bool:
    """轮询等待用户手动登录完成"""
    import time
    start = time.time()
    dot_count = 0
    while time.time() - start < timeout:
        if await check_logged_in(page):
            return True
        await page.wait_for_timeout(2000)
        dot_count = (dot_count + 1) % 3
        print(f"\r  等待登录中{'.' * (dot_count + 1)}    ", end="", flush=True)
    return False


async def login():
    from playwright.async_api import async_playwright

    os.makedirs(USER_DATA_DIR, exist_ok=True)
    print(f"Session 目录: {USER_DATA_DIR}")
    print("正在打开浏览器，请手动登录豆包...")

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            headless=False,
            viewport={"width": 1280, "height": 900},
        )
        page = context.pages[0] if context.pages else await context.new_page()

        await page.goto("https://www.doubao.com/chat/")
        success = await wait_for_login(page, timeout=120)

        if success:
            print("\n  ✅ 登录成功！Session 已保存。")
        else:
            print("\n  ❌ 登录超时，请重新运行脚本。")

        await context.close()
        return success


async def check():
    """验证已有 session 是否还有效"""
    from playwright.async_api import async_playwright

    if not USER_DATA_DIR.exists():
        print("❌ 未找到 session，请先运行 login.py")
        return False

    print("正在验证 session...")
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            headless=False,
            viewport={"width": 1280, "height": 900},
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto("https://www.doubao.com/chat/", wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        logged_in = await check_logged_in(page)
        if logged_in:
            print("✅ Session 有效，已登录")
        else:
            print("❌ Session 已失效，请重新运行 login.py")

        await context.close()
        return logged_in


if __name__ == "__main__":
    if "--check" in sys.argv:
        result = asyncio.run(check())
    else:
        result = asyncio.run(login())
    sys.exit(0 if result else 1)