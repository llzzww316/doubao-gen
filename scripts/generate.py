#!/usr/bin/env python
"""
doubao-gen — 豆包生图工具

通过 Playwright 自动化豆包「图像生成」专用界面生成图片。
支持比例选择、风格选择、参考图上传。

前置条件:
    1. 运行 `uv run python scripts/login.py` 完成首次登录
    2. Session 保存在 .browser-data/doubao/ 目录

用法:
    uv run python scripts/generate.py --prompt "一个银白色长发的冰霜公主"
    uv run python scripts/generate.py --prompt "女忍者全身像" --ratio 9:16 --style 动漫
    uv run python scripts/generate.py --prompt "参考图中的人物，生成全身像" --ref ref.png
    uv run python scripts/generate.py --prompt "可爱猫咪" --ratio 1:1 --style 卡通 -n 4

限制:
    - 必须用 headed 模式（headless 会被豆包反自动化检测拦截）
    - 可能需要手动处理人机验证
    - 无参考图每次生成 4 张，有参考图每次生成 1 张
    - 图片带 Pixiv 水印
"""

import argparse
import asyncio
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

if os.name == "nt":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
USER_DATA_DIR = PROJECT_ROOT / ".browser-data" / "doubao"
OUTPUT_DIR = PROJECT_ROOT / "output"

RATIO_OPTIONS = ["1:1", "2:3", "3:4", "4:3", "9:16", "16:9"]
STYLE_OPTIONS = [
    "人像摄影", "电影写真", "中国风", "动漫", "3D渲染",
    "赛博朋克", "CG 动画", "水墨画", "油画", "古典",
    "水彩画", "卡通", "平面插画", "风景", "港风动漫",
    "像素风格", "荧光绘画", "彩铅画", "手办", "儿童绘画",
    "抽象", "锐笔插画", "二次元", "油墨印刷", "版画",
    "莫奈", "毕加索", "伦勃朗", "马蒂斯", "巴洛克",
    "复古动漫", "绘本",
]

REJECTION_PATTERNS = [
    "抱歉，我无法", "抱歉，我不能", "无法回答", "不能回答",
    "违反", "不符合", "敏感内容", "请换个话题",
]


async def _select_ratio(page, ratio: str):
    if ratio not in RATIO_OPTIONS:
        print(f"  ⚠️  不支持的比例 '{ratio}'，跳过")
        return
    ratio_btns = await page.query_selector_all('button:has-text("比例")')
    if not ratio_btns:
        return
    await ratio_btns[0].click()
    await page.wait_for_timeout(800)
    await page.evaluate(
        """(ratio) => {
            const items = Array.from(document.querySelectorAll('[role="menuitem"]'));
            const target = items.find(el => el.textContent?.includes(ratio));
            if (target) target.click();
        }""",
        ratio,
    )
    await page.wait_for_timeout(800)
    print(f"  ✅ 比例: {ratio}")


async def _select_style(page, style: str):
    if style not in STYLE_OPTIONS:
        print(f"  ⚠️  不支持的风格 '{style}'，跳过")
        return
    style_btns = await page.query_selector_all('button:has-text("风格")')
    if not style_btns:
        return
    await style_btns[0].click()
    await page.wait_for_timeout(800)
    await page.evaluate(
        """(style) => {
            const items = Array.from(document.querySelectorAll('[role="menuitem"]'));
            const target = items.find(el => el.textContent?.trim() === style);
            if (target) target.click();
        }""",
        style,
    )
    await page.wait_for_timeout(800)
    print(f"  ✅ 风格: {style}")


async def _upload_reference(page, ref_path: Path):
    if not ref_path.exists():
        print(f"  ⚠️  参考图不存在: {ref_path}")
        return False
    file_input = await page.query_selector('input[type="file"]')
    if not file_input:
        print("  ⚠️  未找到文件上传控件")
        return False
    await file_input.set_input_files(str(ref_path))
    await page.wait_for_timeout(3000)
    print(f"  ✅ 参考图已上传: {ref_path.name}")
    return True


async def _input_prompt(page, prompt: str):
    editor = await page.query_selector('.ProseMirror[contenteditable="true"]')
    if not editor:
        print("  ❌ 未找到输入框")
        return False

    box = await editor.bounding_box()
    if box:
        target_x = box["x"] + random.randint(10, int(box["width"]) - 10)
        target_y = box["y"] + random.randint(5, int(box["height"]) - 5)
        await page.mouse.move(target_x, target_y)
        await page.wait_for_timeout(random.randint(200, 500))

    await editor.click()
    await page.wait_for_timeout(random.randint(300, 800))

    await page.keyboard.press("Control+a")
    await page.wait_for_timeout(100)
    await page.keyboard.press("Delete")
    await page.wait_for_timeout(200)

    for char in prompt:
        await page.keyboard.type(char, delay=random.randint(30, 120))
        if random.random() < 0.05:
            await page.wait_for_timeout(random.randint(200, 600))

    await page.wait_for_timeout(random.randint(800, 2000))

    val = await page.evaluate(
        """() => {
            const editor = document.querySelector('.ProseMirror[contenteditable="true"]');
            return editor ? editor.innerText : null;
        }"""
    )
    if not val or len(val) < 5:
        print("  ❌ 输入失败")
        return False
    print(f"  ✅ 输入成功 ({len(val)} 字符)")
    return True


async def _wait_for_generation(page, timeout: int = 120):
    start_time = time.time()
    verification_prompted = False
    last_count = 0
    stable_count = 0

    while time.time() - start_time < timeout:
        page_text = await page.evaluate("""() => document.body.innerText || ''; """)
        for pattern in REJECTION_PATTERNS:
            if pattern in page_text:
                print(f"  ❌ 内容被拒绝: '{pattern}'")
                return -1

        gen_imgs = await page.evaluate(
            """() => {
                return Array.from(document.querySelectorAll('img')).filter(img =>
                    img.src.includes('rc_gen_image') || img.src.includes('tos-cn')
                ).length;
            }"""
        )

        if gen_imgs > 0:
            if gen_imgs > last_count:
                print(f"  🎨 检测到 {gen_imgs} 张图片...")
                last_count = gen_imgs
                stable_count = 0
            elif gen_imgs == last_count:
                stable_count += 1
                if stable_count >= 3:
                    print(f"  ✅ 图片加载完成，共 {gen_imgs} 张")
                    await page.wait_for_timeout(3000)
                    return gen_imgs
            else:
                last_count = gen_imgs
                stable_count = 0

        has_captcha = await page.evaluate(
            """() => {
                const iframes = document.querySelectorAll('iframe');
                for (const iframe of iframes) {
                    const src = iframe.src || '';
                    if (src.includes('captcha') || src.includes('verify') ||
                        iframe.width > 300 || iframe.height > 200) return true;
                }
                return document.querySelectorAll(
                    '[class*="captcha"], [class*="verify"], [id*="captcha"]'
                ).length > 0;
            }"""
        )
        if has_captcha and not verification_prompted:
            print("  ⚠️  检测到人机验证！请在浏览器窗口中手动完成...")
            verification_prompted = True

        elapsed = time.time() - start_time
        if elapsed > 30 and not verification_prompted and last_count == 0:
            print("  ⏳ 等待较久，请检查浏览器窗口是否需要手动验证...")
            verification_prompted = True

        await page.wait_for_timeout(2000)

    return last_count


async def _save_images(page, output_dir: Path) -> list[Path]:
    saved = []
    gen_img_count = await page.evaluate(
        """() => {
            return Array.from(document.querySelectorAll('img')).filter(img =>
                img.src.includes('rc_gen_image') || img.src.includes('tos-cn')
            ).length;
        }"""
    )
    if gen_img_count == 0:
        print("  ❌ 未找到生成的图片")
        return saved

    for img_idx in range(gen_img_count):
        print(f"  📷 保存第 {img_idx + 1}/{gen_img_count} 张...")
        clicked = await page.evaluate(
            """(idx) => {
                const imgs = Array.from(document.querySelectorAll('img')).filter(img =>
                    img.src.includes('rc_gen_image') || img.src.includes('tos-cn')
                );
                if (imgs[idx]) { imgs[idx].click(); return true; }
                return false;
            }""",
            img_idx,
        )
        if not clicked:
            print(f"     ⚠️  未找到第 {img_idx + 1} 张图片")
            continue
        await page.wait_for_timeout(1500)

        try:
            async with page.expect_download(timeout=15000) as download_info:
                await page.evaluate(
                    """() => {
                        const btns = document.querySelectorAll('button');
                        for (const btn of btns) {
                            if (btn.textContent?.trim() === '保存' && btn.offsetWidth > 0) {
                                btn.click();
                                return true;
                            }
                        }
                        return false;
                    }"""
                )
            download = await download_info.value
            if download:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                new_name = f"{timestamp}_{img_idx + 1:02d}.png"
                filepath = output_dir / new_name
                await download.save_as(filepath)
                file_size = filepath.stat().st_size
                saved.append(filepath)
                print(f"     ✅ {new_name} ({file_size // 1024}KB)")
        except Exception as e:
            print(f"     ⚠️  下载失败: {e}")

        await page.keyboard.press("Escape")
        await page.wait_for_timeout(500)

    return saved


async def generate(
    prompt: str,
    output_dir: Path,
    ratio: str = "",
    style: str = "",
    ref_image: Path | None = None,
    timeout: int = 120,
) -> list[Path]:
    from playwright.async_api import async_playwright

    if not USER_DATA_DIR.exists():
        print("❌ 未找到豆包 session，请先运行: python scripts/login.py")
        sys.exit(1)

    os.makedirs(output_dir, exist_ok=True)
    saved_files = []

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            headless=False,
            viewport={"width": 1400, "height": 900},
            accept_downloads=True,
        )
        page = context.pages[0] if context.pages else await context.new_page()

        print("  📡 打开豆包...")
        await page.goto("https://www.doubao.com/chat/", wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(3000)

        login_btn = await page.query_selector('button:has-text("登录")')
        if login_btn:
            visible = await login_btn.is_visible()
            if visible:
                print("  ❌ 未登录！请先运行: python scripts/login.py")
                await context.close()
                sys.exit(1)

        print("  🖼️  进入图像生成...")
        await page.evaluate(
            """() => {
                const btns = Array.from(document.querySelectorAll('button'));
                const btn = btns.find(b => b.textContent?.includes('图像生成'));
                if (btn) btn.click();
            }"""
        )
        await page.wait_for_timeout(3000)

        if ratio:
            await _select_ratio(page, ratio)
        if style:
            await _select_style(page, style)
        if ref_image:
            await _upload_reference(page, ref_image)

        print(f"  ✏️  输入 prompt...")
        if not await _input_prompt(page, prompt):
            await context.close()
            sys.exit(1)

        await page.wait_for_timeout(random.randint(500, 1500))
        await page.keyboard.press("Enter")
        print("  🚀 已提交，等待生成...")

        gen_count = await _wait_for_generation(page, timeout)

        if gen_count == -1:
            print("  🔄 可能被误判为自动化，5秒后重试...")
            await page.wait_for_timeout(5000)
            await page.keyboard.press("Control+a")
            await page.wait_for_timeout(100)
            await page.keyboard.press("Delete")
            await page.wait_for_timeout(500)
            for char in prompt:
                await page.keyboard.type(char, delay=random.randint(50, 150))
            await page.wait_for_timeout(random.randint(1000, 2500))
            await page.keyboard.press("Enter")
            print("  🚀 第二次提交，等待生成...")
            gen_count = await _wait_for_generation(page, timeout)

        if gen_count == -1:
            print("  ❌ 生成请求被拒绝，请修改 prompt 后重试")
            await context.close()
            sys.exit(1)
        if gen_count == 0:
            print("  ❌ 生成超时")
            await context.close()
            sys.exit(1)

        print("  📥 下载图片...")
        saved_files = await _save_images(page, output_dir)
        await context.close()

    print(f"  📁 共保存 {len(saved_files)} 张图片到: {output_dir}")
    return saved_files


def main():
    parser = argparse.ArgumentParser(description="豆包生图工具")
    parser.add_argument("--prompt", required=True, help="生图描述（中文）")
    parser.add_argument("--ratio", default="", help=f"比例 ({'/'.join(RATIO_OPTIONS)})")
    parser.add_argument("--style", default="", help="风格 (动漫/油画/...)")
    parser.add_argument("--ref", default="", help="参考图路径")
    parser.add_argument("-n", "--count", type=int, default=1, help="生成轮次")
    parser.add_argument("-o", "--output", default="", help="输出目录（默认 output/时间戳）")
    parser.add_argument("--timeout", type=int, default=120, help="超时秒数")
    parser.add_argument("--dry-run", action="store_true", help="只显示配置不执行")
    args = parser.parse_args()

    ref_image = Path(args.ref) if args.ref else None

    print(f"\n{'='*50}")
    print(f"  🎨 豆包生图")
    print(f"{'='*50}")
    print(f"  Prompt: {args.prompt}")
    if args.ratio:
        print(f"  比例: {args.ratio}")
    if args.style:
        print(f"  风格: {args.style}")
    if ref_image:
        print(f"  参考图: {ref_image}")
    print(f"  轮次: {args.count}")
    print()

    if args.dry_run:
        return

    if args.output:
        out_dir = Path(args.output)
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_dir = OUTPUT_DIR / timestamp

    for i in range(args.count):
        if args.count > 1:
            print(f"\n  🔄 第 {i + 1}/{args.count} 轮")
        asyncio.run(generate(
            prompt=args.prompt,
            output_dir=out_dir,
            ratio=args.ratio,
            style=args.style,
            ref_image=ref_image,
            timeout=args.timeout,
        ))
        if i < args.count - 1:
            print("  ⏳ 等待 30 秒...")
            time.sleep(30)


if __name__ == "__main__":
    main()
