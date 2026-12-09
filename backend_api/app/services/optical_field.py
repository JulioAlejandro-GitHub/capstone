"""Conservative optical-field envelope for quality metrics only (Pillow)."""
from PIL import Image, ImageDraw


def identify_field(rgb: Image.Image) -> Image.Image | None:
    # Work at bounded resolution. Convex envelope retains dark defects inside
    # the field instead of selecting only well-exposed pixels.
    small = rgb.copy()
    small.thumbnail((256, 256))
    w, h = small.size
    pixels = list(small.convert('L').getdata())
    points = []
    for y in range(h):
        xs = [x for x in range(w) if pixels[y*w+x] > 12]
        if xs:
            points.extend(((xs[0], y), (xs[-1], y)))
    if len(points) < 6:
        return None
    points = sorted(set(points))
    def cross(o, a, b):
        return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lower, upper = [], []
    for seq, hull in ((points, lower), (reversed(points), upper)):
        for point in seq:
            while len(hull) >= 2 and cross(hull[-2], hull[-1], point) <= 0:
                hull.pop()
            hull.append(point)
    hull = lower[:-1] + upper[:-1]
    mask = Image.new('L', (w, h))
    ImageDraw.Draw(mask).polygon(hull, fill=255)
    area = sum(v > 0 for v in mask.getdata())
    x0,y0,x1,y1 = mask.getbbox()
    occupancy = area / ((x1-x0)*(y1-y0))
    # Reject rectangular borders, tiny fields and nearly full rectangular frames.
    # Ellipses occupy pi/4 of their bounds; moderate truncation is supported.
    if not (0.10 <= area/(w*h) <= 0.95 and 0.65 <= occupancy <= 0.91):
        return None
    # Exterior must really be near-black, not a discarded dark sample region.
    outside = [v for v,m in zip(pixels,mask.getdata()) if not m]
    if not outside or sum(v <= 12 for v in outside)/len(outside) < .98:
        return None
    return mask.resize(rgb.size, Image.Resampling.NEAREST)
