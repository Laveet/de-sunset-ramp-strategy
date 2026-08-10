"""
Build the two presentation decks from saved figures and results.

Clean white background, black body text, one accent colour for headings.
No decoration, no stock imagery — a technical deck for a technical audience.

Run from the project root:
    python scripts/build_decks.py
"""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parent.parent
FIGS = ROOT / "figures"
OUT = ROOT / "presentations"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- palette
HEAD = RGBColor(0x0B, 0x4F, 0x6C)      # deep petrol — headings only
BODY = RGBColor(0x1A, 0x1A, 0x1A)      # near black
MUTED = RGBColor(0x5A, 0x5A, 0x5A)
BAD = RGBColor(0xA6, 0x2B, 0x1F)
GOOD = RGBColor(0x1E, 0x6B, 0x3A)
RULE = RGBColor(0xC8, 0xC8, 0xC8)
BOXBG = RGBColor(0xF4, 0xF6, 0xF7)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

SANS = "Calibri"
SERIF = "Cambria"

W, H = 13.333, 7.5
M = 0.62                                # page margin


# ---------------------------------------------------------------- helpers
def new_deck():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    return prs


def slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def tb(s, x, y, w, h, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    tf.paragraphs[0].alignment = align
    return tf


def para(tf, text, size=14, color=BODY, bold=False, font=SANS,
         space_after=6, space_before=0, italic=False, first=False):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.space_after = Pt(space_after)
    p.space_before = Pt(space_before)
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    r.font.name = font
    return p


def bullets(tf, items, size=14, color=BODY, space_after=9, first=True):
    for i, it in enumerate(items):
        if isinstance(it, tuple):
            txt, col = it
        else:
            txt, col = it, color
        para(tf, "•   " + txt, size=size, color=col,
             space_after=space_after, first=(first and i == 0))


def title(s, text, sub=None):
    tf = tb(s, M, 0.42, W - 2 * M, 0.85)
    para(tf, text, size=30, color=HEAD, bold=True, font=SERIF, space_after=0, first=True)
    if sub:
        tf2 = tb(s, M, 1.22, W - 2 * M, 0.4)
        para(tf2, sub, size=13.5, color=MUTED, space_after=0, first=True)
    return 1.78 if sub else 1.45


def pic(s, name, x, y, w):
    p = FIGS / name
    if not p.exists():
        tf = tb(s, x, y, w, 0.4)
        para(tf, f"[missing figure: {name}]", size=11, color=BAD, italic=True, first=True)
        return y + 0.4
    from PIL import Image
    iw, ih = Image.open(p).size
    h = w * ih / iw
    s.shapes.add_picture(str(p), Inches(x), Inches(y), Inches(w), Inches(h))
    return y + h


def caption(s, text, x, y, w):
    tf = tb(s, x, y, w, 0.35)
    para(tf, text, size=10.5, color=MUTED, italic=True, space_after=0, first=True)


def table(s, rows, x, y, w, col_w=None, size=11.5, head_size=11.5, row_h=0.32,
          align=None, colors=None):
    """rows[0] is the header. colors: dict {(r,c): RGBColor} for specific cells."""
    nr, nc = len(rows), len(rows[0])
    shape = s.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    t = shape.table
    if col_w:
        total = sum(col_w)
        for i, cw in enumerate(col_w):
            t.columns[i].width = Emu(int(Inches(w) * cw / total))
    for r in range(nr):
        t.rows[r].height = Inches(row_h if r else row_h * 1.05)
        for c in range(nc):
            cell = t.cell(r, c)
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.09)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = WHITE if r else BOXBG
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = (align[c] if align else PP_ALIGN.LEFT)
            run = p.add_run()
            run.text = str(rows[r][c])
            run.font.size = Pt(head_size if r == 0 else size)
            run.font.bold = (r == 0)
            run.font.name = SANS
            if colors and (r, c) in colors:
                run.font.color.rgb = colors[(r, c)]
            else:
                run.font.color.rgb = HEAD if r == 0 else BODY
    return y + row_h * nr


def stat(s, x, y, w, value, label, color=HEAD, vsize=30, lsize=11):
    tf = tb(s, x, y, w, 0.55)
    para(tf, value, size=vsize, color=color, bold=True, font=SERIF, space_after=0, first=True)
    tf2 = tb(s, x, y + 0.52, w, 0.5)
    para(tf2, label, size=lsize, color=MUTED, space_after=0, first=True)


def card(s, x, y, w, h, fill=BOXBG):
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.color.rgb = RULE
    sh.line.width = Pt(0.5)
    sh.shadow.inherit = False
    return sh


def flow(s, steps, y, box_w=1.72, box_h=0.92, gap=0.28, size=10.5, note_size=9):
    """Horizontal flow of labelled boxes with arrows between."""
    n = len(steps)
    total = n * box_w + (n - 1) * gap
    x = (W - total) / 2
    for i, st in enumerate(steps):
        head, note = (st if isinstance(st, tuple) else (st, None))
        sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                Inches(x), Inches(y), Inches(box_w), Inches(box_h))
        sh.fill.solid()
        sh.fill.fore_color.rgb = BOXBG
        sh.line.color.rgb = HEAD
        sh.line.width = Pt(1.0)
        sh.shadow.inherit = False
        tf = sh.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.06)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = head
        r.font.size = Pt(size)
        r.font.bold = True
        r.font.color.rgb = HEAD
        r.font.name = SANS
        if note:
            p2 = tf.add_paragraph()
            p2.alignment = PP_ALIGN.CENTER
            r2 = p2.add_run()
            r2.text = note
            r2.font.size = Pt(note_size)
            r2.font.color.rgb = MUTED
            r2.font.name = SANS
        if i < n - 1:
            ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW,
                                    Inches(x + box_w + 0.055), Inches(y + box_h / 2 - 0.075),
                                    Inches(gap - 0.11), Inches(0.15))
            ar.fill.solid()
            ar.fill.fore_color.rgb = HEAD
            ar.line.fill.background()
            ar.shadow.inherit = False
        x += box_w + gap
    return y + box_h


def footer(s, text):
    tf = tb(s, M, H - 0.46, W - 2 * M, 0.3)
    para(tf, text, size=9.5, color=MUTED, space_after=0, first=True)


# ================================================================ DECK 1
def deck_ramp():
    prs = new_deck()

    # ---- 1 title
    s = slide(prs)
    tf = tb(s, M, 2.05, W - 2 * M, 1.5)
    para(tf, "Day-Ahead Sunset Ramp Strategy", size=40, color=HEAD, bold=True,
         font=SERIF, space_after=6, first=True)
    para(tf, "German / Luxembourg power market", size=19, color=BODY, space_after=0)
    tf2 = tb(s, M, 3.75, W - 2 * M, 0.8)
    para(tf2, "Can the evening solar ramp be forecast before the auction closes, "
              "and is the resulting edge real?", size=14, color=MUTED, italic=True,
         space_after=0, first=True)
    for i, (v, l) in enumerate([("3 yrs", "ENTSO-E data"), ("1,095", "trading days"),
                                ("0.746", "out-of-sample AUC"), ("6", "notebooks")]):
        stat(s, M + i * 3.05, 5.05, 2.9, v, l, vsize=27)
    footer(s, "Laveet Kumar  ·  github.com/Laveet")

    # ---- 2 the idea
    s = slide(prs)
    y = title(s, "The idea", "Why the evening ramp exists")
    tf = tb(s, M, y + 0.1, 6.1, 2.6)
    bullets(tf, [
        "Solar output collapses between 17:00 and 20:00.",
        "Demand does not fall with it — households return home.",
        "The gap must be covered by gas and other dispatchable plants.",
        "Progressively more expensive units enter the merit order.",
        "Price follows them upward.",
    ], size=15, space_after=13)
    card(s, M + 6.55, y + 0.1, 5.8, 2.6)
    tf2 = tb(s, M + 6.8, y + 0.34, 5.3, 2.2)
    para(tf2, "The question this project asks", size=14.5, color=HEAD, bold=True,
         space_after=10, first=True)
    para(tf2, "Not whether the ramp exists — it plainly does, and it is visible in "
              "any price chart.", size=13.5, color=BODY, space_after=10)
    para(tf2, "It is whether tomorrow's ramp can be forecast before the auction prices "
              "it, and whether anything is left over once the market has taken its share.",
         size=13.5, color=BODY, space_after=0)
    flow(s, [("Solar falls", "17–20h"), ("Residual load rises", "gap to cover"),
             ("Costlier plants dispatched", "merit order"), ("Price rises", "the ramp")],
         y + 3.1, box_w=2.35, box_h=1.05, gap=0.42, size=12, note_size=10)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 3 data
    s = slide(prs)
    y = title(s, "Data", "Public ENTSO-E data, stored as a partitioned parquet lakehouse")
    y = table(s, [
        ["Dataset", "Content", "Resolution", "Coverage"],
        ["day_ahead_prices", "DE/LU auction clearing price", "15-min / hourly", "2023-08 → 2026-08"],
        ["generation", "Solar, wind on/offshore, thermal", "15-min / hourly", "2023-08 → 2026-08"],
        ["total_load", "System demand", "15-min / hourly", "2023-08 → 2026-08"],
    ], M, y + 0.05, W - 2 * M, col_w=[2.4, 4.6, 2.2, 2.6], row_h=0.42)

    for i, (v, l, c) in enumerate([
        ("1,095", "days after cleaning", HEAD),
        ("15-min", "market resolution (from Oct 2025)", HEAD),
        ("9.8%", "of intervals price negative", BAD),
        ("−15 to 352", "EUR/MWh observed range", HEAD),
    ]):
        stat(s, M + i * 3.05, y + 0.55, 2.9, v, l, color=c, vsize=25, lsize=10.5)

    tf = tb(s, M, y + 1.95, W - 2 * M, 1.1)
    para(tf, "Negative prices are normal, not an error. When renewable output exceeds "
             "demand, generators pay to offload power because shutting a plant down and "
             "restarting it costs more than the negative price. Their absence would have "
             "been the suspicious result.",
         size=13, color=BODY, space_after=0, first=True)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 4 questions
    s = slide(prs)
    y = title(s, "Research questions")
    qs = [
        ("Q1", "Can the ramp be measured?",
         "Extract a clean, comparable ramp signal from three years of public data."),
        ("Q2", "Is tomorrow's ramp predictable?",
         "Forecast it using only information published before the 12:00 gate closure."),
        ("Q3", "How should the position be sized?",
         "Respect what a single-clearing auction does and does not permit."),
        ("Q4", "How much of the edge is real?",
         "Separate genuine skill from artefacts of the measurement."),
    ]
    yy = y + 0.1
    for tag, head, note in qs:
        card(s, M, yy, W - 2 * M, 1.05)
        tfa = tb(s, M + 0.22, yy + 0.16, 0.8, 0.5)
        para(tfa, tag, size=19, color=HEAD, bold=True, font=SERIF, space_after=0, first=True)
        tfb = tb(s, M + 1.05, yy + 0.14, W - 2 * M - 1.4, 0.8)
        para(tfb, head, size=15.5, color=BODY, bold=True, space_after=3, first=True)
        para(tfb, note, size=12.5, color=MUTED, space_after=0)
        yy += 1.22
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 5 method
    s = slide(prs)
    y = title(s, "Method", "Each stage validated before the next was built")
    flow(s, [("Load & clean", "dedupe, schema"), ("Features", "time, ramp rate"),
             ("Detect", "seasonal anomaly"), ("Decide", "size & entry"),
             ("Backtest", "walk-forward"), ("Stress", "haircut, bootstrap")],
         y + 0.35, box_w=1.85, box_h=1.0, gap=0.24)
    tf = tb(s, M, y + 1.75, W - 2 * M, 2.6)
    bullets(tf, [
        "Validation is walk-forward with five expanding folds — training data always precedes test data.",
        "Only out-of-sample predictions are written to disk, so later stages cannot accidentally test on training days.",
        "Every feature is lagged to information published before the decision point, and audited for leakage.",
        "Position sizing is quantile-based throughout; standard deviation is not used.",
    ], size=13.5, space_after=10)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 6 data problems
    s = slide(prs)
    y = title(s, "Four silent data failures",
              "None raised an error. Each would have produced a confident, wrong answer.")
    table(s, [
        ["Problem", "What was actually happening", "Cost if it had been missed"],
        ["Schema drift",
         "Three columns held the same measurement, written by different ETL generations",
         "81% of load data silently empty"],
        ["Duplicate timestamps",
         "5,088 of 7,957 price rows duplicated, 337 with conflicting values",
         "wrong prices on 12% of the window"],
        ["Market structure change",
         "Germany moved from hourly to 15-minute settlement mid-dataset",
         "a fixed filter deletes two years"],
        ["Missing intervals",
         "12–16 gaps; a difference taken across one spans longer than intended",
         "ramp rates silently overstated"],
    ], M, y + 0.15, W - 2 * M, col_w=[2.6, 6.6, 3.4], row_h=0.62, size=12.5)
    tf = tb(s, M, y + 3.55, W - 2 * M, 1.0)
    para(tf, "The failures that matter in market data do not throw exceptions.",
         size=16, color=HEAD, bold=True, italic=True, space_after=8, first=True)
    para(tf, "They surface much later, as an implausibly good backtest — which is why "
             "each of these was found by a diagnostic written to look for it, not by "
             "an error message.",
         size=13.5, color=BODY, space_after=0)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 7 the worthless model
    s = slide(prs)
    y = title(s, "A model that scored 100% and knew nothing",
              "The first version, and why it was discarded")
    card(s, M, y + 0.05, 6.0, 2.55)
    tf = tb(s, M + 0.25, y + 0.24, 5.5, 2.2)
    para(tf, "What was reported", size=14, color=HEAD, bold=True, space_after=8, first=True)
    bullets(tf, [
        "Test accuracy 100%",
        "Confusion matrix [[91]] — a single class",
        "Every predictor at r ≈ 0.70",
    ], size=13, space_after=7, first=False)
    card(s, M + 6.35, y + 0.05, 6.0, 2.55)
    tf2 = tb(s, M + 6.6, y + 0.24, 5.5, 2.2)
    para(tf2, "What had gone wrong", size=14, color=BAD, bold=True, space_after=8, first=True)
    bullets(tf2, [
        "The chronological split separated winter from summer",
        "Every test day cleared the threshold, so there was nothing to distinguish",
        "The r ≈ 0.70 was seasonal autocorrelation, not signal",
    ], size=13, space_after=7, first=False)
    tf3 = tb(s, M, y + 2.85, W - 2 * M, 1.5)
    para(tf3, "The decisive clue: a feature built deliberately to leak future information "
              "scored r = 0.715, against 0.710 for the legitimate one. When a known-broken "
              "feature performs no better than a sound one, nothing is being learned.",
         size=13.5, color=BODY, space_after=10, first=True)
    para(tf3, "Fix — predict the anomaly against a 30-day trailing median rather than the "
              "raw level, so the model cannot succeed by inferring the season.",
         size=13.5, color=GOOD, bold=True, space_after=0)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 8 what worked
    s = slide(prs)
    y = title(s, "What survived validation",
              "Walk-forward, five folds, 650 out-of-sample days")
    for i, (v, l, c) in enumerate([
        ("0.746", "pooled AUC (folds 0.606–0.785)", GOOD),
        ("0.1975", "Brier, vs 0.2308 base rate", GOOD),
        ("+0.393", "strongest predictor: yesterday's anomaly", HEAD),
        ("91%", "of edge from the model, not drift", GOOD),
    ]):
        stat(s, M + i * 3.05, y + 0.02, 2.9, v, l, color=c, vsize=25, lsize=10.5)
    yy = table(s, [
        ["P(ramp day)", "n", "Mean anomaly", "Win rate", "Stop-hit rate"],
        ["0.0 – 0.2", "127", "−23.83", "24%", "72%"],
        ["0.2 – 0.4", "335", "+1.47", "54%", "36%"],
        ["0.4 – 0.6", "125", "+18.95", "70%", "28%"],
        ["0.6 – 0.8", "49", "+39.14", "80%", "20%"],
        ["0.8 – 1.0", "14", "+66.71", "86%", "14%"],
    ], M, y + 1.2, 6.9, col_w=[1.9, 0.9, 1.8, 1.2, 1.5], row_h=0.42, size=13)
    caption(s, "Realised outcome by predicted probability, out of sample.",
            M, yy + 0.55, 6.9)
    tf = tb(s, M + 7.3, y + 1.25, 5.05, 3.0)
    para(tf, "Monotonic on every column.", size=15, color=GOOD, bold=True,
         space_after=10, first=True)
    para(tf, "Mean outcome rises from −23.83 to +66.71 EUR/MWh, the win rate climbs from "
             "24% to 86%, and the loss rate falls from 72% to 14%. No reversals anywhere.",
         size=13, color=BODY, space_after=10)
    para(tf, "This is the economic test rather than a ranking statistic. A model can order "
             "days correctly while its probabilities mean nothing — here the Brier score "
             "confirms they are calibrated, so they can also be used to size a position.",
         size=13, color=BODY, space_after=10)
    para(tf, "The strongest single predictor is yesterday's anomaly, which is what weather "
             "persistence would predict.",
         size=13, color=MUTED, space_after=0)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 9 stop loss
    s = slide(prs)
    y = title(s, "The stop loss cannot execute",
              "The most consequential finding in this project")
    tf = tb(s, M, y + 0.05, 6.1, 2.6)
    para(tf, "A day-ahead auction clears once.", size=15, color=BAD, bold=True,
         space_after=9, first=True)
    bullets(tf, [
        "Bids lock at 12:00, prices publish at 12:42.",
        "There is no price path to stop out against, and no venue to exit into.",
        "The position runs to physical delivery whatever happens.",
    ], size=13.5, space_after=8, first=False)
    para(tf, "The €4 stop is therefore a sizing input, not a protective order — "
             "nothing truncates the loss.", size=13.5, color=BODY, italic=True, space_after=0)
    yy = table(s, [
        ["Sizing basis", "Position", "Worst day", "% of capital", "Budget breaches"],
        ["Nominal €4 stop", "2,000 MWh", "−€69,230", "−6.9%", "14.3%"],
        ["Measured 95% VaR", "846 MWh", "−€29,296", "−2.9%", "6.3%"],
    ], M + 6.5, y + 0.1, 5.85, col_w=[2.1, 1.3, 1.3, 1.2, 1.4], row_h=0.46, size=11.5,
        colors={(1, 3): BAD, (2, 3): GOOD, (1, 4): BAD, (2, 4): GOOD})
    tf2 = tb(s, M + 6.5, yy + 0.22, 5.85, 1.2)
    para(tf2, "Sizing against a stop that cannot fire claims 2% risk while permitting "
              "losses roughly ten times larger. Sizing against a measured 1-in-20 loss "
              "delivers the 2% that was actually specified.",
         size=12.5, color=BODY, space_after=0, first=True)
    tf3 = tb(s, M, y + 2.95, 6.1, 1.4)
    para(tf3, "A stop loss is only a risk control where there is a market to exit into. "
              "In a single-clearing auction there is not.",
         size=14, color=HEAD, bold=True, italic=True, space_after=0, first=True)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 10 honest assessment
    s = slide(prs)
    y = title(s, "Why the headline return is not a profit estimate",
              "The backtest returns +241%. It should not be believed.")
    tf = tb(s, M, y + 0.05, 6.0, 2.7)
    bullets(tf, [
        "\"Surprise\" was measured against a 30-day trailing median.",
        "A real market quote already contains tomorrow's weather forecast; a trailing median contains none of it.",
        "Most of what the model correctly predicted, the market had already priced.",
        "Every entry threshold from 0.30 to 0.80 returned between +113% and +389% — when every choice looks spectacular, the fault is upstream of the choice.",
    ], size=13.5, space_after=10)
    pic(s, "04_edge_decomposition.png", M + 6.35, y + 0.05, 6.0)
    yy = pic(s, "05_survival.png", M + 6.35, y + 1.95, 6.0)
    caption(s, "Left: skill versus artefact.  Right: how much edge decay the strategy absorbs.",
            M + 6.35, yy + 0.08, 6.0)
    tf2 = tb(s, M, y + 3.0, 6.0, 1.2)
    para(tf2, "Decomposition: €4.13 of the measured edge is drift from a lagging benchmark, "
              "€41.13 is attributable to the model. The model carries 91% of it — "
              "the outcome most at risk of going the other way.",
         size=13, color=BODY, space_after=0, first=True)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    # ---- 11 conclusions
    s = slide(prs)
    y = title(s, "Conclusions")
    card(s, M, y + 0.05, 6.0, 2.35)
    tf = tb(s, M + 0.25, y + 0.24, 5.5, 2.5)
    para(tf, "Established", size=15, color=GOOD, bold=True, space_after=9, first=True)
    bullets(tf, [
        "The evening ramp is measurable and its driver is physical.",
        "Tomorrow's ramp anomaly is genuinely forecastable — AUC 0.746, calibrated, monotonic across probability buckets.",
        "Yesterday's surprise predicts today's: weather regimes persist.",
    ], size=12.5, space_after=8, first=False)
    card(s, M + 6.35, y + 0.05, 6.0, 2.35)
    tf2 = tb(s, M + 6.6, y + 0.24, 5.5, 2.5)
    para(tf2, "Not established", size=15, color=BAD, bold=True, space_after=9, first=True)
    bullets(tf2, [
        "That the edge is tradeable — the benchmark is weaker than the market's own expectation.",
        "That the risk framework is complete — the stop cannot fire, so sizing must be tail-based.",
        "The sunrise window failed outright: 43% correct sign against a hypothesis of negative.",
    ], size=12.5, space_after=8, first=False)
    tf3 = tb(s, M, y + 2.7, W - 2 * M, 1.5)
    para(tf3, "To make it real:", size=14, color=HEAD, bold=True, space_after=7, first=True)
    para(tf3, "1.   Replace the trailing-median benchmark with actual ENTSO-E day-ahead "
              "forecasts, so that surprise means genuine forecast error.",
         size=13, color=BODY, space_after=6)
    para(tf3, "2.   Source intraday prices, which would make the stop executable and move the "
              "trade to the market where it naturally belongs.",
         size=13, color=BODY, space_after=0)
    footer(s, "Deck 1 of 2  ·  Sunset ramp")

    path = OUT / "01_sunset_ramp.pptx"
    prs.save(str(path))
    print(f"  {path.name}: {len(prs.slides.__iter__.__self__._sldIdLst)} slides")
    return path


# ================================================================ DECK 2
def deck_imbalance():
    prs = new_deck()
    IF = "imbalance/"

    # ---- 1 title
    s = slide(prs)
    tf = tb(s, M, 2.05, W - 2 * M, 1.5)
    para(tf, "Imbalance Risk for a Renewable Portfolio", size=38, color=HEAD, bold=True,
         font=SERIF, space_after=6, first=True)
    para(tf, "German / Luxembourg market  ·  reBAP settlement", size=19, color=BODY,
         space_after=0)
    tf2 = tb(s, M, 3.75, W - 2 * M, 0.8)
    para(tf2, "Forecast error is unavoidable. Can its cost be predicted, "
              "and is prediction worth anything against simply hedging?",
         size=14, color=MUTED, italic=True, space_after=0, first=True)
    for i, (v, l) in enumerate([("90,040", "15-min intervals"), ("2.5 yrs", "2024 → 2026"),
                                ("1,471", "excess kurtosis"), ("€21.94", "breakeven hedge price")]):
        stat(s, M + i * 3.05, 5.05, 2.9, v, l, vsize=27)
    footer(s, "Laveet Kumar  ·  github.com/Laveet")

    # ---- 2 the problem
    s = slide(prs)
    y = title(s, "The problem", "Exposure that is imposed, not chosen")
    tf = tb(s, M, y + 0.05, 6.1, 3.3)
    bullets(tf, [
        "A portfolio must nominate tomorrow's expected output into the day-ahead auction.",
        "Actual output never matches the nomination.",
        "The difference settles at reBAP — a penalty price, unknown until after delivery.",
    ], size=14, space_after=10)
    para(tf, "result  =  imbalance in MWh  ×  (reBAP − day-ahead price)",
         size=14, color=HEAD, bold=True, font="Courier New", space_before=6, space_after=10)
    para(tf, "A trader choosing a position and a producer carrying a forecast error arrive "
             "at the same expression. The difference is that one chooses the quantity and "
             "the other does not — which decides what has to be predicted.",
         size=13, color=BODY, italic=True, space_after=0)
    card(s, M + 6.5, y + 0.05, 5.85, 3.3, fill=RGBColor(0xFB, 0xF2, 0xF0))
    tf2 = tb(s, M + 6.75, y + 0.26, 5.35, 2.95)
    para(tf2, "Why this loses money by default", size=14.5, color=BAD, bold=True,
         space_after=10, first=True)
    bullets(tf2, [
        "Produce above forecast → so does everyone → system long → reBAP falls below day-ahead → surplus sold cheaply.",
        "Produce below forecast → so does everyone → system short → reBAP rises → shortfall covered expensively.",
    ], size=12.5, space_after=10, first=False)
    para(tf2, "The same weather covers every producer, so the imbalance sits on the wrong "
              "side of the price by construction. Measured correlation: −0.30.",
         size=12.5, color=BODY, bold=True, space_after=0)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 3 data
    s = slide(prs)
    y = title(s, "Data", "Two new sources joined to the existing lakehouse")
    y = table(s, [
        ["Source", "Content", "Period", "Quality"],
        ["netztransparenz.de", "reBAP imbalance price, 15-min", "2024-01 → 2026-07", "90,044 rows, zero gaps"],
        ["ENTSO-E", "Day-ahead wind, solar and load forecasts", "2024-01 → 2026-07", "verified genuine, MAE 629 MW"],
    ], M, y + 0.05, W - 2 * M, col_w=[2.6, 4.9, 2.4, 3.2], row_h=0.48)

    for i, (v, l, c) in enumerate([
        ("1,471", "excess kurtosis (equities ≈ 5–10)", BAD),
        ("−6,643 / +15,000", "reBAP range, EUR/MWh", BAD),
        ("14.8%", "of intervals negative", HEAD),
        ("0.72%", "of intervals beyond ±500", BAD),
    ]):
        stat(s, M + i * 3.05, y + 0.6, 2.9, v, l, color=c,
             vsize=22 if i == 1 else 26, lsize=10.5)

    tf = tb(s, M, y + 2.0, W - 2 * M, 1.4)
    para(tf, "Excess kurtosis above 1,400 is the defining feature of this dataset. "
             "Any risk measure built on standard deviation would describe a distribution "
             "that does not exist, so every figure in this project is quantile-based.",
         size=13.5, color=BODY, space_after=9, first=True)
    para(tf, "One data quirk worth noting: the October clock change produces a repeated hour, "
             "encoded by netztransparenz as 02A / 02B. Standard date parsers fail on it, and "
             "silently misaligning those intervals would land precisely on the volatile "
             "autumn nights.",
         size=12.5, color=MUTED, space_after=0)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 4 questions
    s = slide(prs)
    y = title(s, "Research questions")
    qs = [
        ("Q1", "Does forecast error actually move the imbalance price?",
         "Establish whether the assumed mechanism exists before modelling anything."),
        ("Q2", "Can the direction be predicted before gate closure?",
         "Using only information published before the decision point."),
        ("Q3", "If not direction, then what?",
         "Test whether volatility or cost can be forecast where direction cannot."),
        ("Q4", "Does prediction beat simply hedging everything?",
         "The only question that decides whether the model is worth having."),
    ]
    yy = y + 0.1
    for tag, head, note in qs:
        card(s, M, yy, W - 2 * M, 1.05)
        tfa = tb(s, M + 0.22, yy + 0.16, 0.8, 0.5)
        para(tfa, tag, size=19, color=HEAD, bold=True, font=SERIF, space_after=0, first=True)
        tfb = tb(s, M + 1.05, yy + 0.14, W - 2 * M - 1.4, 0.8)
        para(tfb, head, size=15.5, color=BODY, bold=True, space_after=3, first=True)
        para(tfb, note, size=12.5, color=MUTED, space_after=0)
        yy += 1.22
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 5 method
    s = slide(prs)
    y = title(s, "Method", "The target was changed twice, each time for a stated reason")
    flow(s, [("Join sources", "price, forecast,\nactual"),
             ("Confirm\nmechanism", "decile test"),
             ("Predict\ndirection", "failed"),
             ("Predict\nvolatility", "wrong target"),
             ("Predict\ncost", "correct target"),
             ("Compare\npolicies", "on tail risk")],
         y + 0.3, box_w=1.85, box_h=1.05, gap=0.24, size=10.5, note_size=8.5)
    tf = tb(s, M, y + 1.78, W - 2 * M, 2.5)
    bullets(tf, [
        "All features lagged conservatively — two days for measured quantities, four for anything derived from reBAP, which settles late.",
        "Leakage audited explicitly: every causal feature scored below ±0.06 against the contemporaneous error's +0.233.",
        "Walk-forward with five expanding folds; only out-of-sample rows saved to disk.",
        "Probabilities calibrated before being used for any sizing decision.",
    ], size=13.5, space_after=10)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 6 mechanism
    s = slide(prs)
    y = title(s, "Q1 — The mechanism is real",
              "Forecast error and imbalance price, ten equal groups")
    yy = pic(s, IF + "02_mechanism.png", M, y + 0.05, W - 2 * M)
    y2 = table(s, [
        ["Error decile", "Median error", "Median spread", "% positive"],
        ["1 (large surplus)", "−5,765 MW", "−26.86", "32%"],
        ["4", "−1,329 MW", "−8.25", "45%"],
        ["6", "+242 MW", "+1.81", "51%"],
        ["8", "+1,995 MW", "+9.06", "55%"],
        ["10 (large shortfall)", "+5,798 MW", "+36.80", "69%"],
    ], M, yy + 0.22, 6.4, col_w=[2.1, 1.5, 1.5, 1.3], row_h=0.31, size=11,
        colors={(1, 2): BAD, (5, 2): GOOD})
    tf = tb(s, M + 6.85, yy + 0.3, 5.5, 2.2)
    para(tf, "Monotonic on both columns, with no reversals.", size=14, color=GOOD,
         bold=True, space_after=9, first=True)
    para(tf, "A €64/MWh swing in median spread from the lowest error group to the highest, "
             "and the probability of a positive spread rises steadily from 32% to 69%.",
         size=13, color=BODY, space_after=9)
    para(tf, "Every sign matches the physics: more renewables than forecast → system long → "
             "price falls. Rank correlation −0.264.",
         size=13, color=BODY, space_after=0)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 7 three models
    s = slide(prs)
    y = title(s, "Q2 & Q3 — Three models, three different answers",
              "Direction could not be predicted, because our information is the market's information")
    y2 = table(s, [
        ["Target", "Question asked", "AUC", "Verdict"],
        ["Direction", "Will the spread be positive?", "0.449", "No skill — below chance"],
        ["Volatility", "How far will the price move?", "0.641", "Works, but predicts the wrong quantity"],
        ["Cost", "How much will this interval cost?", "0.674", "Works, and the bands hold their order"],
    ], M, y + 0.1, W - 2 * M, col_w=[1.7, 4.4, 1.2, 4.8], row_h=0.5, size=12.5,
        colors={(1, 2): BAD, (2, 2): HEAD, (3, 2): GOOD,
                (1, 3): BAD, (3, 3): GOOD})
    pic(s, IF + "03_predictability.png", M + 0.5, y2 + 0.45, W - 2 * M - 1.0)
    footer(s, "Size behaves differently: at daily level it correlates 0.212 with its own past, "
              "against 0.027 for direction. Turbulence clusters; direction does not.")

    # ---- 8 volatility != cost
    s = slide(prs)
    y = title(s, "Why volatility was the wrong target",
              "The most instructive mistake in the project")
    tf = tb(s, M, y + 0.05, 5.9, 1.6)
    para(tf, "predicted:      | spread |", size=13, color=MUTED,
         font="Courier New", space_after=3, first=True)
    para(tf, "how far the price moves", size=12, color=MUTED, italic=True, space_after=9)
    para(tf, "costs money:  imbalance × spread", size=13, color=BAD,
         font="Courier New", space_after=3)
    para(tf, "whether it moves against you", size=12, color=BAD, italic=True, space_after=10)
    para(tf, "A large move only hurts if the position is on the wrong side of it. "
             "Correlation between cost and volatility is only 0.254.",
         size=13, color=BODY, space_after=0)
    y3 = table(s, [
        ["Band", "Volatility model", "Cost model"],
        ["1  cheapest", "20.33", "−6.64"],
        ["2", "32.22", "19.42"],
        ["3", "35.10", "23.92"],
        ["4", "29.48", "31.78"],
        ["5  costliest", "−1.72", "38.87"],
        ["Ordered?", "No", "Yes"],
    ], M, y + 1.95, 5.9, col_w=[2.2, 1.9, 1.8], row_h=0.34, size=12.5,
        colors={(4, 1): BAD, (5, 1): BAD, (6, 1): BAD,
                (5, 2): GOOD, (6, 2): GOOD})
    caption(s, "Realised cost per MWh by predicted band, out of sample.", M, y3 + 0.42, 5.9)

    card(s, M + 6.35, y + 0.05, 6.0, 3.35)
    tf2 = tb(s, M + 6.6, y + 0.28, 5.5, 3.5)
    para(tf2, "What the volatility bands showed", size=14.5, color=HEAD, bold=True,
         space_after=10, first=True)
    para(tf2, "Cost rose, then fell, then turned negative. The most volatile intervals were "
              "the cheapest — in fact slightly profitable.",
         size=13, color=BODY, space_after=10)
    para(tf2, "The likely reason: the most extreme intervals are driven by plant outages, "
              "grid events and cross-border flows rather than by weather. A wind portfolio's "
              "imbalance has no particular reason to sit on the wrong side of those.",
         size=13, color=BODY, space_after=10)
    para(tf2, "Changing the target to cost — same features, same validation — restored the "
              "ordering and raised AUC from 0.641 to 0.674.",
         size=13, color=GOOD, bold=True, space_after=0)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 9 tail
    s = slide(prs)
    y = title(s, "What the model cannot do",
              "Risk classification works on average and fails in the tail")
    yy = pic(s, IF + "04_risk_separation.png", M, y + 0.05, W - 2 * M)
    tf = tb(s, M, yy + 0.3, 6.0, 2.0)
    para(tf, "It separates routine risk well.", size=14, color=GOOD, bold=True,
         space_after=8, first=True)
    bullets(tf, [
        "Highest-risk group moves 1.9× further than the lowest.",
        "Extreme intervals 4.7× more frequent in the top band.",
    ], size=13, space_after=7, first=False)
    tf2 = tb(s, M + 6.35, yy + 0.3, 6.0, 2.0)
    para(tf2, "It offers no protection against disaster.", size=14, color=BAD, bold=True,
         space_after=8, first=True)
    bullets(tf2, [
        "The single worst interval sat in a low-risk band.",
        "CVaR is 2.4× the VaR — knowing where the bad region starts says little about how bad it becomes inside it.",
    ], size=13, space_after=7, first=False)
    tf3 = tb(s, M, H - 1.15, W - 2 * M, 0.6)
    para(tf3, "Being told an interval is low risk means it is less often expensive — "
              "not that it is safe.",
         size=14, color=HEAD, bold=True, italic=True, space_after=0, first=True)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 10 the answer
    s = slide(prs)
    y = title(s, "Q4 — The usable answer",
              "A number that holds regardless of whether any model works")
    stat(s, M, y + 0.05, 4.0, "€21.94 / MWh", "breakeven hedging price", color=HEAD, vsize=30)
    tf = tb(s, M, y + 1.1, 5.6, 2.4)
    para(tf, "Below this price, removing the exposure costs less than carrying it. "
             "Above it, the exposure is cheaper to keep.",
         size=13.5, color=BODY, space_after=10, first=True)
    para(tf, "German intraday hedging costs roughly €1–5/MWh — far below the breakeven. "
             "The recommendation is to hedge, and not to rely on a model to choose which "
             "intervals.",
         size=13.5, color=GOOD, bold=True, space_after=10)
    para(tf, "The cost model beat both blanket policies at exactly one tested price, €20/MWh, "
             "and nowhere in the realistic range. It works; the market is simply too cheap "
             "for selectivity to be worth anything.",
         size=12.5, color=MUTED, space_after=0)
    y2 = table(s, [
        ["Policy", "Total", "CVaR 95%", "Worst interval", "Verdict"],
        ["Never hedge", "−€4.26m", "−€1,531", "−€63,832", "cheapest, most exposed"],
        ["Always hedge", "−€5.85m", "−€412", "−€1,922", "safest, costs €1.6m more"],
        ["Rule-based", "−€4.00m", "−€809", "−€37,194", "best of both, at €30/MWh"],
        ["Top-quintile", "−€5.86m", "−€1,290", "−€63,832", "worst of both"],
    ], M + 5.9, y + 0.15, 6.45, col_w=[1.6, 1.2, 1.2, 1.5, 2.4], row_h=0.44, size=11.5,
        colors={(1, 2): BAD, (2, 2): GOOD, (2, 3): GOOD, (1, 3): BAD, (4, 3): BAD})
    caption(s, "500 MW portfolio, 1.53 years, hedge cost €30/MWh. "
               "Imbalance is a cost centre under every policy — the question is which cost.",
            M + 5.9, y2 + 0.12, 6.45)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    # ---- 11 conclusions
    s = slide(prs)
    y = title(s, "Conclusions")
    card(s, M, y + 0.05, 6.0, 2.4)
    tf = tb(s, M + 0.25, y + 0.24, 5.5, 2.55)
    para(tf, "Established", size=15, color=GOOD, bold=True, space_after=9, first=True)
    bullets(tf, [
        "Forecast error moves the imbalance price, monotonically across all ten deciles.",
        "The exposure sits on the wrong side of the price by construction — a structural cost, not bad luck.",
        "Breakeven hedging price of €21.94/MWh, requiring no model to be correct.",
    ], size=12.5, space_after=8, first=False)
    card(s, M + 6.35, y + 0.05, 6.0, 2.4)
    tf2 = tb(s, M + 6.6, y + 0.24, 5.5, 2.55)
    para(tf2, "Not established", size=15, color=BAD, bold=True, space_after=9, first=True)
    bullets(tf2, [
        "Direction is not predictable from public information — AUC 0.449.",
        "Cost is weakly predictable (AUC 0.674) but does not beat blanket hedging at realistic prices.",
        "No model protects the tail: the worst interval appeared in a low-risk band.",
    ], size=12.5, space_after=8, first=False)
    tf3 = tb(s, M, y + 2.75, W - 2 * M, 1.5)
    para(tf3, "What would change the answer:", size=14, color=HEAD, bold=True,
         space_after=7, first=True)
    para(tf3, "1.   Portfolio-specific generation data — national error is a crude proxy, "
              "and the deviation from it is where a real edge would live.",
         size=13, color=BODY, space_after=6)
    para(tf3, "2.   Continuous intraday prices, which would turn the hedging cost from an "
              "assumption into a measurement.",
         size=13, color=BODY, space_after=0)
    footer(s, "Deck 2 of 2  ·  Imbalance risk")

    path = OUT / "02_imbalance_risk.pptx"
    prs.save(str(path))
    return path


if __name__ == "__main__":
    print("Building decks...")
    p1 = deck_ramp()
    p2 = deck_imbalance()
    for p in (p1, p2):
        print(f"  saved {p}")
