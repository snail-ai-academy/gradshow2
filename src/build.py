#!/usr/bin/env python3
"""把 src/deck.template.html + src/assets 打包成单文件 index.html（图片、二维码全部内嵌，打开后断网也能翻页）。

用法（在仓库根目录）：
    /usr/bin/python3 -I src/build.py

改二维码指向：改下面 QR 字典里的网址，重新运行即可。
改文字：改 src/deck.template.html，重新运行即可。
"""
import base64
import io
import math
import os
import re
import site
import sys
import time

# -I 模式不加载用户级 site-packages，这里显式加上（qrcode / Pillow 装在那里）
site.addsitedir(os.path.expanduser("~/Library/Python/%d.%d/lib/python/site-packages" % sys.version_info[:2]))

import qrcode  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(HERE, "assets")

# ---------------------------------------------------------------- 二维码指向
QR = {
    "trippome": "https://trippome.com",                              # 学员作品① Isabella
    "art": "https://www.art-realestate.com.au",                      # 学员作品② LucyKU
    "enroll": "https://snailai.au/enroll",                           # 第三期报名页
    "stripe": "https://buy.stripe.com/14A4gA5A8feKdQy0Ey2sM0j",      # AI Staff Team 展会特价 · 刷卡首期
    "expo": "https://snailai.ai/expo/",                              # 展会特价说明页（刷卡 + 微信两种付款）
    "staff": "https://snailai.ai/ai-staff/",                         # 10 位 AI 员工介绍
}


def data_uri(raw, mime):
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))


def png_bytes(im, **kw):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True, **kw)
    return buf.getvalue()


def make_qr(url, px=16):
    """纯黑白、M 级纠错、4 格静区；1-bit PNG，体积很小，放大也锐利。"""
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1, border=4)
    q.add_data(url)
    q.make(fit=True)
    m = q.get_matrix()
    n = len(m)
    im = Image.new("1", (n, n), 1)
    px_data = im.load()
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                px_data[x, y] = 0
    im = im.resize((n * px, n * px), Image.NEAREST)
    return png_bytes(im), n


def prep_logo():
    """PPT 里的金色蜗牛 logo 底部带半截文字，裁掉只留图形（透明底，深色页可用）。"""
    im = Image.open(os.path.join(ASSETS, "_logo_src.png")).convert("RGBA")
    im = im.crop((0, 0, im.size[0], 180))
    bbox = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if bbox:
        im = im.crop(bbox)
    return png_bytes(im)


def prep_wecom_qr():
    """PPT 里的企业微信入群码：转成纯黑白，更小更锐利（内容不变）。"""
    im = Image.open(os.path.join(ASSETS, "_wecom_group_qr_src.png")).convert("L")
    im = im.point(lambda v: 255 if v > 140 else 0).convert("1")
    return png_bytes(im)


def prep_wechatpay():
    """官网展会页的微信支付码（OmiPay 出的图，600×600，四周留白很多）：
    把二维码本体裁出来放大（内容一个像素不改），底部品牌条单独裁成一张小图。"""
    im = Image.open(os.path.join(ASSETS, "wechat-pay-omipay-4399.png")).convert("RGB")
    qr = im.crop((103, 80, 497, 474))                      # 码本体 139..460 × 117..437，四周各留约 36px 静区
    qr = qr.resize((qr.size[0] * 2, qr.size[1] * 2), Image.LANCZOS)
    brand = im.crop((40, 514, 560, 562))                   # OMIPAY 品牌条
    return png_bytes(qr), png_bytes(brand)


def spiral_path(cx, cy, r_max, turns=4.25, step_deg=4, phase=0.0):
    """对数螺线（蜗牛壳），返回 SVG path 的 d。"""
    b = 0.19
    theta_max = turns * 2 * math.pi
    a = r_max / math.exp(b * theta_max)
    pts = []
    steps = int(theta_max / math.radians(step_deg))
    for i in range(steps + 1):
        t = theta_max * i / steps
        r = a * math.exp(b * t)
        pts.append((cx + r * math.cos(t + phase), cy + r * math.sin(t + phase)))
    return "M" + " L".join("%.1f %.1f" % p for p in pts)


def main():
    tpl_path = os.path.join(HERE, "deck.template.html")
    with open(tpl_path, encoding="utf-8") as f:
        html = f.read()

    images = {}
    report = []

    def read(name):
        with open(os.path.join(ASSETS, name), "rb") as f:
            return f.read()

    logo = prep_logo()
    wecom = prep_wecom_qr()
    with open(os.path.join(ASSETS, "logo.png"), "wb") as f:
        f.write(logo)
    with open(os.path.join(ASSETS, "wecom-group-qr.png"), "wb") as f:
        f.write(wecom)

    images["logo"] = data_uri(logo, "image/png")
    images["wecom"] = data_uri(wecom, "image/png")
    wx_qr, wx_brand = prep_wechatpay()
    with open(os.path.join(ASSETS, "wechat-pay-qr.png"), "wb") as f:
        f.write(wx_qr)
    with open(os.path.join(ASSETS, "omipay-brand.png"), "wb") as f:
        f.write(wx_brand)
    images["wechatpay"] = data_uri(wx_qr, "image/png")
    images["omipay"] = data_uri(wx_brand, "image/png")
    images["trippome"] = data_uri(read("trippome.jpg"), "image/jpeg")
    images["art"] = data_uri(read("art-realestate.png"), "image/png")

    os.makedirs(os.path.join(ASSETS, "qr"), exist_ok=True)
    for key, url in QR.items():
        raw, n = make_qr(url)
        with open(os.path.join(ASSETS, "qr", "qr-%s.png" % key), "wb") as f:
            f.write(raw)
        images["qr_" + key] = data_uri(raw, "image/png")
        report.append("QR %-9s %2d 格  %s" % (key, n - 8, url))

    js_map = "{\n" + ",\n".join('  %s: "%s"' % (k, v) for k, v in images.items()) + "\n}"
    html = html.replace("/*{{IMAGES}}*/{}", js_map)
    html = html.replace("{{FAVICON}}", images["logo"])
    html = html.replace("{{SPIRAL_A}}", spiral_path(0, 0, 470))
    html = html.replace("{{SPIRAL_B}}", spiral_path(0, 0, 470, phase=math.pi))
    html = html.replace("{{BUILD}}", time.strftime("%Y-%m-%d %H:%M"))

    left = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", html)))
    if left:
        print("警告：模板里还有未替换的占位符 %s" % left, file=sys.stderr)

    out = os.path.join(ROOT, "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("\n".join(report))
    print("index.html  %.0f KB" % (os.path.getsize(out) / 1024))


if __name__ == "__main__":
    main()
