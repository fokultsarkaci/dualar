import cairocffi as cairo, math, sys
def ciz(boy, yol):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, boy, boy); c = cairo.Context(s)
    c.set_source_rgb(0x24/255, 0x40/255, 0x6B/255); c.paint()
    cx = cy = boy / 2; r = boy * 0.30
    c.set_source_rgb(1, 1, 1); c.set_line_width(boy * 0.028); c.set_line_join(cairo.LINE_JOIN_MITER)
    for rot in (0, 45):
        for k in range(4):
            a = math.radians(rot + 90 * k + 45)
            (c.move_to if k == 0 else c.line_to)(cx + r * math.cos(a), cy + r * math.sin(a))
        c.close_path(); c.stroke()
    d = boy * 0.085
    c.move_to(cx, cy - d); c.line_to(cx + d * 0.62, cy); c.line_to(cx, cy + d); c.line_to(cx - d * 0.62, cy); c.close_path()
    c.set_source_rgb(0xC9/255, 0xA8/255, 0x5A/255); c.fill()
    s.write_to_png(yol)
for b in (180, 192, 512): ciz(b, f'public/ikon-{b}.png')
