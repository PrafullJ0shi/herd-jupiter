#!/usr/bin/env python3
"""Banner and social preview from docs/data/herd.json (real figures only). Fonts: SIL OFL, in pipeline/fonts."""
import json, os, datetime
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(ROOT, "pipeline", "fonts")
PAPER, INK, MUT, RULE, ACC = "#F6F2EA", "#1B1A18", "#5D5A53", "#D2CBBC", "#A3123A"
d = json.load(open(os.path.join(ROOT, "docs", "data", "herd.json")))
font = lambda n, s: ImageFont.truetype(os.path.join(F, n), s)


def draw(w, h, path, big):
    im = Image.new("RGB", (w, h), PAPER); g = ImageDraw.Draw(im)
    pad = int(w * 0.05)
    g.text((pad, pad), "HERD JUPITER", font=font("IBMPlexSans-Medium.ttf", int(h * (0.045 if big else 0.06))), fill=MUT)
    title = "What real Jupiter Perps traders hold" if big else "What real Jupiter Perps\ntraders hold"
    g.multiline_text((pad, pad + int(h * 0.09)), title, font=font("SourceSerif4-SemiBold.ttf", int(h * (0.085 if big else 0.11))), fill=INK, spacing=6)
    u = d["universe"]
    sub = f'{u["wallets_ever"]:,} wallets read on-chain · {u["open_wallets"]:,} open · Herd of Top Traders, ported to Solana'
    y = pad + int(h * (0.24 if big else 0.42))
    g.text((pad, y), sub, font=font("IBMPlexSans-Regular.ttf", int(h * (0.038 if big else 0.032))), fill=MUT)
    y += int(h * 0.1); bw = int(w * (0.5 if big else 0.6)); bh = int(h * (0.05 if big else 0.04))
    for m in ["SOL", "BTC", "ETH"]:
        b = d["herd_open"][m] if d["herd_open"][m]["long_share_usd"] is not None else d["universe"]["markets"][m]
        sh = b["long_share_usd"]
        g.text((pad, y - 4), m, font=font("IBMPlexSans-Medium.ttf", bh), fill=INK)
        x0 = pad + int(bh * 3)
        g.rectangle([x0, y, x0 + bw, y + bh], fill=INK); g.rectangle([x0, y, x0 + int(bw * sh), y + bh], fill=ACC)
        g.text((x0 + bw + 16, y - 4), f'{sh * 100:.0f}% long, {d["meter"][m]["label"]}', font=font("IBMPlexSans-Regular.ttf", bh), fill=INK)
        y += int(bh * 1.9)
    when = datetime.datetime.fromtimestamp(d["built_at"], datetime.timezone.utc).strftime("%-d %b %Y")
    g.text((pad, h - pad), f"Screened traders' long share of notional, {when}. Paper, untested, not advice.", font=font("IBMPlexSans-Regular.ttf", int(h * (0.03 if big else 0.026))), fill=MUT, anchor="ls")
    im.save(path)


draw(1600, 640, os.path.join(ROOT, "docs", "assets", "banner.png"), True)
draw(1280, 640, os.path.join(ROOT, "docs", "assets", "social-preview.png"), False)
print("images written")
