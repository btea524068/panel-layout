# 產生程式圖示 app/app.ico（盤面＋DIN 軌＋零件）
import os
from PIL import Image, ImageDraw
S = 256
im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
d.rounded_rectangle((8, 8, S - 8, S - 8), 36, fill=(37, 99, 235))
d.rounded_rectangle((34, 34, S - 34, S - 34), 14, fill=(241, 245, 249))
d.rectangle((44, 52, S - 44, 70), fill=(148, 163, 184)); d.rectangle((44, S - 70, S - 44, S - 52), fill=(148, 163, 184))
d.rectangle((44, 120, S - 44, 132), fill=(100, 116, 139))
for i, c in enumerate([(250, 204, 21), (250, 204, 21), (96, 165, 250), (96, 165, 250), (248, 113, 113)]):
    x = 54 + i * 30; d.rectangle((x, 92, x + 26, 162), fill=c, outline=(30, 41, 59), width=3)
out = os.path.join(os.path.dirname(__file__), "..", "app", "app.ico")
im.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
im.save(out.replace(".ico", ".png"))
print(out)
