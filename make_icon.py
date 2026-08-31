import math
import os
from PIL import Image, ImageDraw, ImageFilter

def create_win11_icon(output_path="app.ico"):
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    
    # 1. 绘制带有 Win11 Fluent 风格的圆角矩形底色（深灰蓝渐变）
    margin = 32
    r = 96
    
    # 渐变底色
    gradient = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw_grad = ImageDraw.Draw(gradient)
    for y in range(size):
        ratio = y / size
        # 从深邃蓝 (#0f172a / #1e3a8a) 到 微软蓝 (#2563eb / #3b82f6)
        r_c = int(15 + (37 - 15) * ratio)
        g_c = int(23 + (99 - 23) * ratio)
        b_c = int(42 + (235 - 42) * ratio)
        draw_grad.line([(0, y), (size, y)], fill=(r_c, g_c, b_c, 255))
        
    # 圆角蒙版
    mask = Image.new("L", (size, size), 0)
    draw_mask = ImageDraw.Draw(mask)
    draw_mask.rounded_rectangle([margin, margin, size - margin, size - margin], radius=r, fill=255)
    
    # 阴影层
    shadow_mask = Image.new("L", (size, size), 0)
    draw_shadow = ImageDraw.Draw(shadow_mask)
    draw_shadow.rounded_rectangle([margin+4, margin+8, size - margin - 4, size - margin + 8], radius=r, fill=160)
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 160))
    shadow.putalpha(shadow_mask)
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    
    # 合成阴影与背景
    img.paste(shadow, (0, 0), shadow)
    img.paste(gradient, (0, 0), mask)
    
    # 2. 绘制前景图形：中央极简齿轮 + 速度闪电
    fg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw_fg = ImageDraw.Draw(fg)
    
    cx, cy = size // 2, size // 2
    outer_r = 135
    inner_r = 95
    num_teeth = 8
    
    teeth_pts = []
    for i in range(num_teeth * 2):
        angle = i * (2 * math.pi / (num_teeth * 2))
        is_tooth = (i % 2 == 0)
        curr_r = outer_r + 22 if is_tooth else outer_r
        ang_offset = (math.pi / (num_teeth * 2)) * 0.45
        x1 = cx + (curr_r) * math.cos(angle - ang_offset)
        y1 = cy + (curr_r) * math.sin(angle - ang_offset)
        x2 = cx + (curr_r) * math.cos(angle + ang_offset)
        y2 = cy + (curr_r) * math.sin(angle + ang_offset)
        teeth_pts.extend([(x1, y1), (x2, y2)])
        
    draw_fg.polygon(teeth_pts, fill=(255, 255, 255, 230))
    draw_fg.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=(0, 0, 0, 0))
    
    # 齿轮中心发光圆
    center_glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw_cg = ImageDraw.Draw(center_glow)
    draw_cg.ellipse([cx - 70, cy - 70, cx + 70, cy + 70], fill=(37, 99, 235, 255))
    
    # 闪电核心
    lightning_pts = [
        (cx + 8, cy - 50),
        (cx - 30, cy + 5),
        (cx - 2, cy + 5),
        (cx - 12, cy + 50),
        (cx + 30, cy - 5),
        (cx + 2, cy - 5),
    ]
    draw_cg.polygon(lightning_pts, fill=(255, 255, 255, 255))
    
    fg.paste(center_glow, (0, 0), center_glow)
    img.paste(fg, (0, 0), fg)
    
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    img.save(output_path, format="ICO", sizes=sizes)
    print(f"Icon successfully created at {output_path}")

if __name__ == "__main__":
    create_win11_icon("app.ico")
