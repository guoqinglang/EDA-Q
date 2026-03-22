# -*- coding: utf-8 -*-
"""
Professional quantum chip GDS generator – dense routing style.
Matches CETC-style layout with:
  - 4×5 qubit grid at centre
  - Dense parallel CPW routing bundles
  - Staircase fan-out to numbered edge pads
  - Readout resonators (meanders) coupling to bus lines
"""
import gdspy
import numpy as np
import os, json

# ================================================================
# Constants  (all µm)
# ================================================================
CPW_W   = 10      # CPW conductor width
CPW_G   = 6       # CPW gap width
LINE_SP = 22      # spacing between parallel routed lines
LAYER_MAIN = 1
LAYER_GAP  = 2
LAYER_JJ   = 3


# ================================================================
# Drawing primitives
# ================================================================
def cpw(cell, pts, w=CPW_W, g=CPW_G):
    a = np.array(pts, dtype=float)
    if len(a) < 2:
        return
    cell.add(gdspy.FlexPath(a, w, layer=LAYER_MAIN))
    cell.add(gdspy.FlexPath(a, w + 2*g, layer=LAYER_GAP))


def cpw_route(cell, pts, w=CPW_W, g=CPW_G):
    """CPW along waypoints with natural corners."""
    a = np.array(pts, dtype=float)
    if len(a) < 2:
        return
    cell.add(gdspy.FlexPath(a, w, corners='natural', layer=LAYER_MAIN))
    cell.add(gdspy.FlexPath(a, w + 2*g, corners='natural', layer=LAYER_GAP))


def meander_y(cell, sx, sy, ex, ey, length, w=CPW_W, g=CPW_G, wig=60):
    """Vertical meander from (sx,sy) to (ex,ey)."""
    dy = ey - sy
    if abs(dy) < 1:
        return
    sgn = 1 if dy > 0 else -1
    n = max(2, int((length - abs(dy)) / (2 * wig)))
    step = abs(dy) / (2*n + 1)
    pts = [(sx, sy)]
    for t in range(n):
        y1 = sy + sgn * step * (2*t + 1)
        y2 = sy + sgn * step * (2*t + 2)
        side = wig if t % 2 == 0 else -wig
        pts += [(sx, y1), (sx+side, y1), (sx+side, y2), (sx, y2)]
    pts.append((ex, ey))
    cpw(cell, pts, w, g)


def meander_x(cell, sx, sy, ex, ey, length, w=CPW_W, g=CPW_G, wig=60):
    """Horizontal meander."""
    dx = ex - sx
    if abs(dx) < 1:
        return
    sgn = 1 if dx > 0 else -1
    n = max(2, int((length - abs(dx)) / (2 * wig)))
    step = abs(dx) / (2*n + 1)
    pts = [(sx, sy)]
    for t in range(n):
        x1 = sx + sgn * step * (2*t + 1)
        x2 = sx + sgn * step * (2*t + 2)
        side = wig if t % 2 == 0 else -wig
        pts += [(x1, sy), (x1, sy+side), (x2, sy+side), (x2, sy)]
    pts.append((ex, ey))
    cpw(cell, pts, w, g)


def draw_cross_qubit(cell, cx, cy, arm_w=26, arm_len=120, gap_w=14,
                     n_teeth=7, tw=3, tl=12, tg=4):
    """Cross transmon with comb teeth. Returns port dict."""
    for x1, y1, x2, y2 in [
        (cx-arm_w/2, cy-arm_w/2, cx+arm_w/2, cy+arm_w/2),
        (cx+arm_w/2, cy-arm_w/2, cx+arm_len, cy+arm_w/2),
        (cx-arm_len, cy-arm_w/2, cx-arm_w/2, cy+arm_w/2),
        (cx-arm_w/2, cy+arm_w/2, cx+arm_w/2, cy+arm_len),
        (cx-arm_w/2, cy-arm_len, cx+arm_w/2, cy-arm_w/2),
    ]:
        cell.add(gdspy.Rectangle((x1, y1), (x2, y2), layer=LAYER_MAIN))
    for x1, y1, x2, y2 in [
        (cx+arm_w/2+gap_w, cy-arm_w/2-gap_w, cx+arm_len+gap_w, cy+arm_w/2+gap_w),
        (cx-arm_len-gap_w, cy-arm_w/2-gap_w, cx-arm_w/2-gap_w, cy+arm_w/2+gap_w),
        (cx-arm_w/2-gap_w, cy+arm_w/2+gap_w, cx+arm_w/2+gap_w, cy+arm_len+gap_w),
        (cx-arm_w/2-gap_w, cy-arm_len-gap_w, cx+arm_w/2+gap_w, cy-arm_w/2-gap_w),
    ]:
        cell.add(gdspy.Rectangle((x1, y1), (x2, y2), layer=LAYER_GAP))
    # Comb teeth on each arm
    for ai in range(4):
        for t in range(n_teeth):
            off = arm_w/2 + 16 + t*(tw+tg)
            if off > arm_len - 6:
                break
            if ai == 0:
                for s in [1, -1]:
                    cell.add(gdspy.Rectangle((cx+off, cy+s*arm_w/2),
                             (cx+off+tw, cy+s*(arm_w/2+tl)), layer=LAYER_MAIN))
            elif ai == 1:
                for s in [1, -1]:
                    cell.add(gdspy.Rectangle((cx-off-tw, cy+s*arm_w/2),
                             (cx-off, cy+s*(arm_w/2+tl)), layer=LAYER_MAIN))
            elif ai == 2:
                for s in [1, -1]:
                    cell.add(gdspy.Rectangle((cx+s*arm_w/2, cy+off),
                             (cx+s*(arm_w/2+tl), cy+off+tw), layer=LAYER_MAIN))
            else:
                for s in [1, -1]:
                    cell.add(gdspy.Rectangle((cx+s*arm_w/2, cy-off-tw),
                             (cx+s*(arm_w/2+tl), cy-off), layer=LAYER_MAIN))
    j = 7
    cell.add(gdspy.Rectangle((cx-j, cy-1.5), (cx+j, cy+1.5), layer=LAYER_JJ))
    cell.add(gdspy.Rectangle((cx-1.5, cy-j), (cx+1.5, cy+j), layer=LAYER_JJ))
    return {'right': (cx+arm_len, cy), 'left': (cx-arm_len, cy),
            'top': (cx, cy+arm_len), 'bottom': (cx, cy-arm_len)}


def place_pad(cell, cx, cy, ori, pw=160, ph=160, pg=70, ll=140):
    """Launchpad. Returns tip (x,y)."""
    pad = gdspy.Rectangle((-pw/2,-ph/2),(pw/2,ph/2), layer=LAYER_MAIN)
    gap = gdspy.Rectangle((-pw/2-pg,-ph/2-pg),(pw/2+pg,ph/2+pg), layer=LAYER_GAP)
    ld  = gdspy.Rectangle((-CPW_W/2, ph/2),(CPW_W/2, ph/2+ll), layer=LAYER_MAIN)
    lg  = gdspy.Rectangle((-CPW_W/2-CPW_G, ph/2),(CPW_W/2+CPW_G, ph/2+ll), layer=LAYER_GAP)
    ang = np.radians(ori)
    tip_l = np.array([0.0, ph/2+ll])
    ca, sa = np.cos(ang), np.sin(ang)
    tip = (cx + ca*tip_l[0] - sa*tip_l[1], cy + sa*tip_l[0] + ca*tip_l[1])
    for s in [pad, gap, ld, lg]:
        s.rotate(ang, (0,0)); s.translate(cx, cy); cell.add(s)
    return tip


def place_edge_pads(cell, edge, half, n, start_num, pw=150, ph=150):
    pads = []
    for i in range(n):
        f = i/(n-1) if n > 1 else 0.5
        if edge == 'top':
            cx = -half+450 + f*(2*half-900); cy = half-240; ori = 180
        elif edge == 'bottom':
            cx = half-450 - f*(2*half-900); cy = -half+240; ori = 0
        elif edge == 'right':
            cx = half-240; cy = half-450 - f*(2*half-900); ori = 270
        elif edge == 'left':
            cx = -half+240; cy = -half+450 + f*(2*half-900); ori = 90
        tip = place_pad(cell, cx, cy, ori, pw, ph)
        pads.append({'num': start_num+i, 'cx': cx, 'cy': cy,
                     'tip_x': tip[0], 'tip_y': tip[1], 'edge': edge, 'func': ''})
    return pads


def align_mark(cell, cx, cy, sz=70):
    cell.add(gdspy.Rectangle((cx-sz,cy-sz),(cx+sz,cy+sz), layer=LAYER_GAP))
    cell.add(gdspy.Rectangle((cx-sz*.7,cy-1),(cx+sz*.7,cy+1), layer=LAYER_MAIN))
    cell.add(gdspy.Rectangle((cx-1,cy-sz*.7),(cx+1,cy+sz*.7), layer=LAYER_MAIN))


# ================================================================
# 20-BIT CHIP  –  dense routing with staircase fan-out
# ================================================================
def generate_20bit_chip(output_path, chip_size=10000):
    lib = gdspy.GdsLibrary()
    cell = lib.new_cell('CHIP_20BIT')
    H = chip_size / 2
    COLS, ROWS = 4, 5
    SP = 1300   # qubit spacing (tighter to leave room for routing)

    # ── Qubit grid (centred) ──
    qpos, qports = {}, {}
    for i in range(20):
        r, c = divmod(i, COLS)
        x = (c - (COLS-1)/2.0) * SP
        y = (r - (ROWS-1)/2.0) * SP
        qpos[i] = (x, y)
        qports[i] = draw_cross_qubit(cell, x, y)

    # ── Couplers between adjacent qubits ──
    for r in range(ROWS-1):
        for c in range(COLS):
            i1, i2 = r*COLS+c, (r+1)*COLS+c
            p1, p2 = qports[i1]['top'], qports[i2]['bottom']
            my = (p1[1]+p2[1])/2
            cpw(cell, [p1, (p1[0], my-25)], CPW_W*.8, CPW_G*.7)
            cpw(cell, [(p2[0], my+25), p2], CPW_W*.8, CPW_G*.7)
            cell.add(gdspy.Rectangle((p1[0]-10,my-2.5),(p1[0]+10,my+2.5), layer=LAYER_JJ))
    for r in range(ROWS):
        for c in range(COLS-1):
            i1, i2 = r*COLS+c, r*COLS+c+1
            p1, p2 = qports[i1]['right'], qports[i2]['left']
            mx = (p1[0]+p2[0])/2
            cpw(cell, [p1, (mx-25, p1[1])], CPW_W*.8, CPW_G*.7)
            cpw(cell, [(mx+25, p2[1]), p2], CPW_W*.8, CPW_G*.7)
            cell.add(gdspy.Rectangle((mx-2.5,p1[1]-10),(mx+2.5,p1[1]+10), layer=LAYER_JJ))

    # ── Pads: 12 per side = 48 total ──
    all_pads = []
    NP = 12
    all_pads += place_edge_pads(cell, 'top',    H, NP, 1)
    all_pads += place_edge_pads(cell, 'right',  H, NP, 13)
    all_pads += place_edge_pads(cell, 'bottom', H, NP, 25)
    all_pads += place_edge_pads(cell, 'left',   H, NP, 37)

    def pad(n):
        for p in all_pads:
            if p['num'] == n:
                return p
        return None

    # ────────────────────────────────────────────────────────────
    # Routing plan (matches CETC reference style):
    #   LEFT  pads (P37-P48): XY control for Q0-Q11 (12 lines)
    #   RIGHT pads (P13-P24): XY control for Q12-Q19 + readout bus right ends
    #   TOP   pads (P1-P12):  Readout bus left ends + Z overflow
    #   BOTTOM pads(P25-P36): Z/flux control for Q0-Q11
    # ────────────────────────────────────────────────────────────

    lw = CPW_W * 0.65   # narrower control lines
    lg = CPW_G * 0.65

    # ── Readout: 5 horizontal buses + meander resonator per qubit ──
    bus_off = 320
    ro_left_pads  = [1, 2, 3, 4, 5]       # top-left pads for bus L
    ro_right_pads = [13, 14, 15, 16, 17]   # right-top pads for bus R

    for row in range(ROWS):
        bus_y = (row - (ROWS-1)/2.0)*SP + bus_off
        xl = -(COLS-1)/2.0*SP - 400
        xr =  (COLS-1)/2.0*SP + 400

        cpw(cell, [(xl, bus_y), (xr, bus_y)], CPW_W, CPW_G)

        # Bus left → top pad (staircase route)
        pl = pad(ro_left_pads[row])
        pl['func'] = f'RO_R{row}_L'
        cpw_route(cell, [(xl, bus_y), (pl['tip_x'], bus_y),
                         (pl['tip_x'], pl['tip_y'])], CPW_W, CPW_G)

        # Bus right → right pad (staircase route)
        pr = pad(ro_right_pads[row])
        pr['func'] = f'RO_R{row}_R'
        cpw_route(cell, [(xr, bus_y), (pr['tip_x'], bus_y),
                         (pr['tip_x'], pr['tip_y'])], CPW_W, CPW_G)

        # Resonator meander from each qubit right arm up to bus
        for c in range(COLS):
            qi = row*COLS + c
            qx, qy = qpos[qi]
            rx = qx + 145
            meander_y(cell, rx, qy, rx, bus_y, length=2500,
                      w=CPW_W*.75, g=CPW_G*.75, wig=45)
            cell.add(gdspy.Rectangle((rx-7, bus_y-7), (rx+7, bus_y+7), layer=LAYER_JJ))

    # ── XY lines: qubit left arm → LEFT edge pads with staircase fan-out ──
    # Q0-Q11 → P37-P48 (left edge, bottom-to-top)
    # Sort qubits by row (bottom to top) for clean parallel routing
    xy_left_qubits = list(range(12))  # Q0-Q11
    # Assign pads: bottom qubits → bottom left pads
    for idx, qi in enumerate(xy_left_qubits):
        pn = 37 + idx
        pp = pad(pn)
        if not pp: continue
        pp['func'] = f'XY_Q{qi}'
        arm = qports[qi]['left']
        qx, qy = qpos[qi]

        # Bundle X position: all XY lines converge on left at different X offsets
        # Creating staircase fan-out effect
        bundle_x = -(COLS-1)/2.0*SP - 250 - idx * LINE_SP
        cpw_route(cell, [arm,
                         (bundle_x, arm[1]),
                         (bundle_x, pp['tip_y']),
                         (pp['tip_x'], pp['tip_y'])], lw, lg)

    # Q12-Q19 → P18-P25... use RIGHT edge pads P18-P24 (8 lines)
    # Actually let's route Q12-Q19 XY also to left but via top route
    # OR route to right pads P18-P24
    xy_right_qubits = list(range(12, 20))
    for idx, qi in enumerate(xy_right_qubits):
        pn = 18 + idx  # right edge pads P18-P25
        pp = pad(pn)
        if not pp: continue
        pp['func'] = f'XY_Q{qi}'
        arm = qports[qi]['left']
        qx, qy = qpos[qi]

        # Route: left arm → go left briefly → turn up → across top → down to right pad
        # Use staircase on right side
        top_y = (ROWS-1)/2.0*SP + 450 + idx * LINE_SP
        right_bundle_x = (COLS-1)/2.0*SP + 250 + idx * LINE_SP
        cpw_route(cell, [arm,
                         (arm[0] - 80, arm[1]),
                         (arm[0] - 80, top_y),
                         (right_bundle_x, top_y),
                         (right_bundle_x, pp['tip_y']),
                         (pp['tip_x'], pp['tip_y'])], lw, lg)

    # ── Z lines: qubit bottom arm → BOTTOM edge pads with staircase fan-out ──
    # Q0-Q11 → P25-P36 (bottom edge)
    z_bottom_qubits = list(range(12))
    for idx, qi in enumerate(z_bottom_qubits):
        pn = 25 + idx
        pp = pad(pn)
        if not pp: continue
        pp['func'] = f'Z_Q{qi}'
        arm = qports[qi]['bottom']
        qx, qy = qpos[qi]

        bundle_y = -(ROWS-1)/2.0*SP - 250 - idx * LINE_SP
        cpw_route(cell, [arm,
                         (arm[0], bundle_y),
                         (pp['tip_x'], bundle_y),
                         (pp['tip_x'], pp['tip_y'])], lw, lg)

    # Q12-Q19 Z → top pads P6-P12 (remaining top pads) + P26 if needed
    z_top_qubits = list(range(12, 20))
    for idx, qi in enumerate(z_top_qubits):
        pn = 6 + idx  # top edge pads P6-P12 (7 available), +P26 overflow
        if pn > 12:
            pn = 26  # overflow to bottom spare
        pp = pad(pn)
        if not pp: continue
        pp['func'] = f'Z_Q{qi}'
        arm = qports[qi]['bottom']
        qx, qy = qpos[qi]

        if pp['edge'] == 'top':
            top_bundle = (ROWS-1)/2.0*SP + 500 + (idx+8)*LINE_SP
            cpw_route(cell, [arm,
                             (arm[0], arm[1] - 60),
                             (arm[0] + 40 + idx*LINE_SP, arm[1] - 60),
                             (arm[0] + 40 + idx*LINE_SP, top_bundle),
                             (pp['tip_x'], top_bundle),
                             (pp['tip_x'], pp['tip_y'])], lw, lg)
        else:
            bundle_y = -(ROWS-1)/2.0*SP - 250 - (12+idx)*LINE_SP
            cpw_route(cell, [arm,
                             (arm[0], bundle_y),
                             (pp['tip_x'], bundle_y),
                             (pp['tip_x'], pp['tip_y'])], lw, lg)

    # ── Chip border + alignment marks ──
    cell.add(gdspy.Rectangle((-H, -H), (H, H), layer=LAYER_GAP))
    for mx, my in [(-H+130, H-130), (H-130, H-130),
                    (-H+130, -H+130), (H-130, -H+130)]:
        align_mark(cell, mx, my)

    lib.write_gds(output_path)
    cnt = sum(len(ps.polygons) for ps in cell.polygons)
    print(f"  20-bit chip: {output_path} ({cnt} polygons)")

    with open(output_path.replace('.gds', '_pads.json'), 'w') as f:
        json.dump(all_pads, f, indent=2)
    return cnt


# ================================================================
# 1-BIT CHIP
# ================================================================
def generate_1bit_chip(output_path, chip_size=10000):
    lib = gdspy.GdsLibrary()
    cell = lib.new_cell('CHIP_1BIT')
    H = chip_size / 2

    ports = draw_cross_qubit(cell, 0, 0, arm_w=40, arm_len=160, gap_w=20,
                              n_teeth=10, tw=4, tl=18, tg=5)

    # ── 48 pads ──
    all_pads = []
    NP = 12
    all_pads += place_edge_pads(cell, 'top',    H, NP, 1,  pw=180, ph=180)
    all_pads += place_edge_pads(cell, 'right',  H, NP, 13, pw=180, ph=180)
    all_pads += place_edge_pads(cell, 'bottom', H, NP, 25, pw=180, ph=180)
    all_pads += place_edge_pads(cell, 'left',   H, NP, 37, pw=180, ph=180)

    def pad(n):
        for p in all_pads:
            if p['num'] == n:
                return p
        return None

    # Pad assignments
    pad(5)['func']  = 'RO_IN'
    pad(8)['func']  = 'RO_OUT'
    pad(42)['func'] = 'XY'
    pad(31)['func'] = 'Z'

    # ── Readout: right arm → meander → bus → pads P5,P8 ──
    bus_y = 1200
    meander_y(cell, ports['right'][0], ports['right'][1],
              ports['right'][0], bus_y, length=5000,
              w=CPW_W, g=CPW_G, wig=80)
    cell.add(gdspy.Rectangle((ports['right'][0]-10, bus_y-10),
                              (ports['right'][0]+10, bus_y+10), layer=LAYER_JJ))
    p5, p8 = pad(5), pad(8)
    cpw(cell, [(p5['tip_x'], bus_y), (p8['tip_x'], bus_y)], CPW_W, CPW_G)
    cpw_route(cell, [(p5['tip_x'], bus_y), (p5['tip_x'], p5['tip_y'])], CPW_W, CPW_G)
    cpw_route(cell, [(p8['tip_x'], bus_y), (p8['tip_x'], p8['tip_y'])], CPW_W, CPW_G)

    # ── XY: left arm → meander → pad P42 ──
    p42 = pad(42)
    meander_x(cell, ports['left'][0], ports['left'][1],
              p42['tip_x']+200, ports['left'][1], length=3500,
              w=CPW_W*.8, g=CPW_G*.8, wig=70)
    cpw_route(cell, [(p42['tip_x']+200, ports['left'][1]),
                     (p42['tip_x'], ports['left'][1]),
                     (p42['tip_x'], p42['tip_y'])], CPW_W*.8, CPW_G*.8)

    # ── Z: bottom arm → meander → pad P31 ──
    p31 = pad(31)
    meander_y(cell, ports['bottom'][0], ports['bottom'][1],
              ports['bottom'][0], p31['tip_y']+200, length=3000,
              w=CPW_W*.8, g=CPW_G*.8, wig=65)
    cpw_route(cell, [(ports['bottom'][0], p31['tip_y']+200),
                     (ports['bottom'][0], p31['tip_y']),
                     (p31['tip_x'], p31['tip_y'])], CPW_W*.8, CPW_G*.8)

    cpw(cell, [ports['top'], (0, 350)], CPW_W*.6, CPW_G*.6)

    cell.add(gdspy.Rectangle((-H,-H),(H,H), layer=LAYER_GAP))
    for mx, my in [(-H+150, H-150),(H-150, H-150),(-H+150,-H+150),(H-150,-H+150)]:
        align_mark(cell, mx, my)

    lib.write_gds(output_path)
    cnt = sum(len(ps.polygons) for ps in cell.polygons)
    print(f"  1-bit chip: {output_path} ({cnt} polygons)")
    with open(output_path.replace('.gds','_pads.json'),'w') as f:
        json.dump(all_pads, f, indent=2)
    return cnt


# ================================================================
if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output')
    os.makedirs(out, exist_ok=True)
    gdspy.current_library = gdspy.GdsLibrary()
    generate_1bit_chip(os.path.join(out, '1bit_V2_01.gds'))
    gdspy.current_library = gdspy.GdsLibrary()
    generate_20bit_chip(os.path.join(out, 'CT20QV2_01.gds'))
    print("\nDone!")
