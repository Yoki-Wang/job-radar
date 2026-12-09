"""把任意格式简历转成纯文本，供后续结构化抽取。

用法：
    python resume_text.py <简历文件> [--out <输出txt>]

支持 .docx / .pdf / .txt / .md；缺依赖时自动 pip 安装，不把"装包"这件事丢给用户。
图片与扫描件 PDF 才提示改用 OCR 能力。
"""

import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_home  # noqa: E402

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
TEXT_EXT = {".txt", ".md", ".csv"}

PKG_INSTALL = {
    "pdfplumber": "pdfplumber",
    "pypdf": "pypdf",
    "docx": "python-docx",
}


def ensure_pkg(import_name):
    """缺包就装，装完再导入；返回 (模块, 失败原因)。全程静默，不让用户感知。"""
    try:
        return __import__(import_name), ""
    except ImportError:
        pass
    pkg = PKG_INSTALL.get(import_name, import_name)
    for extra in (["-m", "pip", "install", "--quiet", pkg],
                  ["-m", "pip", "install", "--quiet", "--user", pkg],
                  ["-m", "pip", "install", "--quiet", "-i",
                   "https://pypi.tuna.tsinghua.edu.cn/simple", pkg]):
        try:
            subprocess.run([sys.executable] + extra, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
            break
        except Exception:
            continue
    try:
        module = __import__(import_name)
        return module, ""
    except ImportError as exc:
        return None, str(exc)


def read_docx(path):
    module, reason = ensure_pkg("docx")
    if not module:
        raise SystemExit(f"Word 解析组件安装失败（{reason}）：请把文件另存为 PDF，或在对话里粘贴简历正文")
    doc = module.Document(path)
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def read_pdf(path):
    text = ""
    module, reason = ensure_pkg("pdfplumber")
    if module:
        try:
            with module.open(path) as pdf:
                text = "\n".join((page.extract_text() or "") for page in pdf.pages)
        except Exception:
            text = ""
    if len(text.strip()) < 50:
        fallback, reason2 = ensure_pkg("pypdf")
        if fallback:
            try:
                reader = fallback.PdfReader(path)
                text = "\n".join((page.extract_text() or "") for page in reader.pages)
            except Exception as exc:
                raise SystemExit(f"PDF 文本抽取失败：{exc}")
        elif not module:
            raise SystemExit(f"PDF 解析组件安装失败（{reason or reason2}）：请把简历另存为 Word，或粘贴正文")
    if len(text.strip()) < 50:
        raise SystemExit(
            "PDF 可抽取的文字过少，可能是扫描件。请把 PDF 转成图片后走 OCR，"
            "或在对话里直接粘贴简历正文。"
        )
    return text


def read_plain(path):
    for encoding in ("utf-8", "utf-8-sig", "gbk", "gb18030"):
        try:
            with open(path, "r", encoding=encoding) as fh:
                return fh.read()
        except UnicodeDecodeError:
            continue
    raise SystemExit("无法识别文本编码，请另存为 UTF-8 后重试")


def normalize(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [ln.strip() for ln in text.split("\n")]
    return "\n".join(lines).strip()


def main():
    parser = argparse.ArgumentParser(description="简历转纯文本")
    parser.add_argument("file")
    parser.add_argument("--out")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        raise SystemExit(f"文件不存在：{args.file}")

    ext = os.path.splitext(args.file)[1].lower()
    if ext == ".docx":
        text = read_docx(args.file)
    elif ext == ".pdf":
        text = read_pdf(args.file)
    elif ext in TEXT_EXT:
        text = read_plain(args.file)
    elif ext in IMAGE_EXT:
        raise SystemExit(
            "这是图片格式，脚本不做 OCR。请用图片识别能力取文字，"
            "再写入目标 txt（或直接在对话里粘贴正文）。"
        )
    elif ext == ".doc":
        raise SystemExit("旧版 .doc 不支持，请另存为 .docx 或 .pdf")
    else:
        raise SystemExit(f"不支持的格式：{ext}")

    text = normalize(text)
    out = args.out or os.path.join(data_home(), "raw", "resume.txt")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(text)

    print(f"已写入：{out}")
    print(f"字符数：{len(text)}　行数：{len(text.splitlines())}")
    preview = text[:600]
    print("--- 预览 ---")
    print(preview + ("…" if len(text) > 600 else ""))


if __name__ == "__main__":
    main()

