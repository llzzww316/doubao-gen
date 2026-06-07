# doubao-gen

豆包生图命令行工具 — 通过浏览器自动化操作豆包 (doubao.com) 的「图像生成」界面生成图片。

## 功能

- ✅ 指定图片比例（1:1 / 2:3 / 3:4 / 4:3 / 9:16 / 16:9）
- ✅ 选择图片风格（动漫、油画、水彩画、赛博朋克等 32 种）
- ✅ 上传参考图保持角色/风格一致性
- ✅ 反自动化检测（模拟人类打字行为）
- ✅ 内容被拒绝后自动重试
- ✅ 批量生成（多轮次）

## 前置条件

1. Python 3.10+
2. Playwright
3. 豆包账号（手机号登录）

## 安装

```bash
cd C:/1/projects/doubao-gen

# 安装依赖
pip install playwright
playwright install chromium

# 或使用 uv
uv pip install playwright
uv run playwright install chromium
```

## 首次登录

```bash
uv run python scripts/login.py
```

浏览器会弹出豆包页面，手动完成手机号登录。登录成功后 session 自动保存到 `.browser-data/doubao/`，后续无需重复登录。

验证 session 是否有效：

```bash
uv run python scripts/login.py --check
```

## 用法

### 基础用法

```bash
uv run python scripts/generate.py --prompt "一个银白色长发的冰霜公主，冰蓝色眼眸"
```

### 指定比例和风格

```bash
uv run python scripts/generate.py \
  --prompt "女忍者全身像，深蓝色短发，月光下的屋顶" \
  --ratio 9:16 \
  --style 动漫
```

### 使用参考图

```bash
uv run python scripts/generate.py \
  --prompt "参考图中的人物，生成全身像" \
  --ref ./ref_image.png
```

### 批量生成

```bash
uv run python scripts/generate.py \
  --prompt "可爱猫咪" \
  --ratio 1:1 \
  --style 卡通 \
  -n 4
```

### 指定输出目录

```bash
uv run python scripts/generate.py \
  --prompt "风景壁纸" \
  --ratio 16:9 \
  --style 风景 \
  -o ./my_images
```

## 参数说明

| 参数 | 说明 | 示例 |
|------|------|------|
| `--prompt` | 生图描述（必填） | `--prompt "银发少女"` |
| `--ratio` | 图片比例 | `--ratio 9:16` |
| `--style` | 图片风格 | `--style 动漫` |
| `--ref` | 参考图路径 | `--ref ./ref.png` |
| `-n, --count` | 生成轮次 | `-n 3` |
| `-o, --output` | 输出目录 | `-o ./output` |
| `--timeout` | 等待超时（秒） | `--timeout 180` |
| `--dry-run` | 只显示配置不执行 | `--dry-run` |

## 比例选项

| 比例 | 用途 |
|------|------|
| 1:1 | 正方形，头像 |
| 2:3 | 社交媒体，自拍 |
| 3:4 | 经典比例，拍照 |
| 4:3 | 文章配图，插画 |
| 9:16 | 手机壁纸，人像 |
| 16:9 | 桌面壁纸，风景 |

## 风格选项

人像摄影、电影写真、中国风、动漫、3D渲染、赛博朋克、CG 动画、水墨画、油画、古典、水彩画、卡通、平面插画、风景、港风动漫、像素风格、荧光绘画、彩铅画、手办、儿童绘画、抽象、锐笔插画、二次元、油墨印刷、版画、莫奈、毕加索、伦勃朗、马蒂斯、巴洛克、复古动漫、绘本

## 输出

图片保存到 `output/YYYYMMDD_HHMMSS/` 目录，文件名格式：`YYYYMMDD_HHMMSS_NN.png`

- 无参考图：每轮生成 4 张
- 有参考图：每轮生成 1 张
- 分辨率：根据比例自动调整（如 9:16 约为 1535×2732）
- 文件大小：约 4.5-5MB/张

## 已知限制

- 必须用 headed 模式（headless 会被豆包反自动化检测拦截）
- 可能需要手动处理人机验证
- 图片带 Pixiv 水印
- 登录状态会过期，需重新运行 `login.py`

## 目录结构

```
doubao-gen/
├── scripts/
│   ├── generate.py    # 主生图脚本
│   └── login.py       # 登录脚本
├── .browser-data/
│   └── doubao/        # 登录 session（自动创建）
├── output/            # 生成图片输出目录
├── requirements.txt
└── README.md
```

## License

MIT
</parameter>
</invoke>