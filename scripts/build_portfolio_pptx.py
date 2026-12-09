"""Generate TeamFlow 10-page 16:9 AI Product Manager Portfolio PPTX."""

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "docs" / "portfolio_assets"
OUTPUT_PATH = ROOT_DIR / "docs" / "TeamFlow_AIPM_Portfolio.pptx"

SLIDE_W = 13.333
SLIDE_H = 7.5
MARGIN = 0.55
CONTENT_W = SLIDE_W - 2 * MARGIN  # 12.233 in

FONT_NAME = "Microsoft YaHei"

# Color Palette
C_DARK_BG = RGBColor(0x0F, 0x17, 0x2A)
C_LIGHT_BG = RGBColor(0xF8, 0xFA, 0xFC)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_BORDER = RGBColor(0xE2, 0xE8, 0xF0)
C_BORDER_STRONG = RGBColor(0xCB, 0xD5, 0xE1)

C_BLUE = RGBColor(0x25, 0x63, 0xEB)
C_BLUE_SOFT = RGBColor(0xEF, 0xF6, 0xFF)
C_BLUE_LIGHT = RGBColor(0x93, 0xC5, 0xFD)

C_RED = RGBColor(0xDC, 0x26, 0x26)
C_RED_SOFT = RGBColor(0xFE, 0xF2, 0xF2)
C_RED_BORDER = RGBColor(0xFE, 0xCA, 0xCA)

C_GREEN = RGBColor(0x16, 0xA3, 0x4A)
C_GREEN_SOFT = RGBColor(0xF0, 0xFD, 0xF4)
C_GREEN_BORDER = RGBColor(0xBB, 0xF7, 0xD0)

C_AMBER = RGBColor(0xD9, 0x77, 0x06)
C_AMBER_SOFT = RGBColor(0xFF, 0xFB, 0xEB)

C_TEXT = RGBColor(0x0F, 0x17, 0x2A)
C_SUBTEXT = RGBColor(0x47, 0x55, 0x69)
C_MUTED = RGBColor(0x64, 0x74, 0x8B)
C_GRAY_TEXT = RGBColor(0xCB, 0xD5, 0xE1)


def set_slide_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_color: RGBColor | None = C_WHITE,
    border_color: RGBColor | None = C_BORDER,
    border_pt: float = 1.0,
    rounded: bool = True,
    dash: bool = False,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            shp.adjustments[0] = 0.04
        except Exception:
            pass
    if fill_color is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill_color
    else:
        shp.fill.background()

    if border_color is not None:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(border_pt)
        if dash:
            shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        shp.line.fill.background()
    return shp


def add_textbox(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str = "",
    font_size: int = 12,
    bold: bool = False,
    color: RGBColor = C_TEXT,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.22,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    if text:
        lines = text.split("\n")
        for idx, line in enumerate(lines):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            p.alignment = align
            p.line_spacing = line_spacing
            run = p.add_run()
            run.text = line
            run.font.name = FONT_NAME
            run.font.size = Pt(font_size)
            run.font.bold = bold
            run.font.color.rgb = color
    return tb


def add_header_footer(slide, eyebrow: str, title: str, page_num: int, total: int = 10) -> None:
    set_slide_bg(slide, C_LIGHT_BG)
    add_textbox(
        slide,
        MARGIN,
        0.32,
        CONTENT_W,
        0.24,
        eyebrow,
        font_size=10,
        bold=True,
        color=C_BLUE,
    )
    add_textbox(
        slide,
        MARGIN,
        0.56,
        CONTENT_W,
        0.46,
        title,
        font_size=22,
        bold=True,
        color=C_TEXT,
    )
    add_rect(slide, MARGIN, 1.08, CONTENT_W, 0.015, fill_color=C_BORDER_STRONG, border_color=None, rounded=False)
    add_textbox(
        slide,
        SLIDE_W - MARGIN - 1.2,
        7.05,
        1.2,
        0.28,
        f"{page_num:02d} / {total:02d}",
        font_size=10,
        bold=False,
        color=C_MUTED,
        align=PP_ALIGN.RIGHT,
    )


def add_fitted_picture(
    slide,
    filename: str,
    x: float,
    y: float,
    w: float,
    h: float,
    placeholder_desc: str,
    border_color: RGBColor = C_BORDER_STRONG,
    dark_mode: bool = False,
):
    img_path = ASSETS_DIR / filename
    if img_path.exists():
        with Image.open(img_path) as im:
            iw, ih = im.size
        img_ratio = iw / ih
        box_ratio = w / h
        if img_ratio > box_ratio:
            pw = w
            ph = w / img_ratio
        else:
            ph = h
            pw = h * img_ratio
        px = x + (w - pw) / 2
        py = y + (h - ph) / 2
        pic = slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), Inches(pw), Inches(ph))
        pic.line.color.rgb = border_color
        pic.line.width = Pt(1.0)
    else:
        bg_c = RGBColor(0x1E, 0x29, 0x3B) if dark_mode else C_WHITE
        bd_c = RGBColor(0x64, 0x74, 0x8B) if dark_mode else C_BORDER_STRONG
        txt_c = C_GRAY_TEXT if dark_mode else C_SUBTEXT
        add_rect(slide, x, y, w, h, fill_color=bg_c, border_color=bd_c, border_pt=1.2, rounded=True, dash=True)
        add_textbox(
            slide,
            x + 0.25,
            y + 0.25,
            w - 0.5,
            h - 0.5,
            f"[截图占位：{filename}]\n\n建议放入：{placeholder_desc}",
            font_size=11,
            color=txt_c,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
        )


def style_table_cell(
    cell,
    text: str,
    font_size: int = 10,
    bold: bool = False,
    color: RGBColor = C_TEXT,
    bg_color: RGBColor = C_WHITE,
    align: PP_ALIGN = PP_ALIGN.LEFT,
):
    cell.fill.solid()
    cell.fill.fore_color.rgb = bg_color
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.1)
    cell.margin_right = Inches(0.1)
    cell.margin_top = Inches(0.06)
    cell.margin_bottom = Inches(0.06)
    tf = cell.text_frame
    tf.word_wrap = True
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = 1.2
        run = p.add_run()
        run.text = line
        run.font.name = FONT_NAME
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.color.rgb = color


def add_info_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    badge_text: str,
    title: str,
    body: str,
    badge_bg: RGBColor = C_BLUE_SOFT,
    badge_fg: RGBColor = C_BLUE,
    card_bg: RGBColor = C_WHITE,
    border_color: RGBColor = C_BORDER,
):
    add_rect(slide, x, y, w, h, fill_color=card_bg, border_color=border_color, border_pt=1.0)
    pill_w = min(w - 0.36, max(1.15, len(badge_text) * 0.16 + 0.3))
    add_rect(slide, x + 0.18, y + 0.16, pill_w, 0.28, fill_color=badge_bg, border_color=None, rounded=True)
    add_textbox(
        slide,
        x + 0.22,
        y + 0.16,
        pill_w - 0.08,
        0.28,
        badge_text,
        font_size=10,
        bold=True,
        color=badge_fg,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_textbox(
        slide,
        x + 0.18,
        y + 0.50,
        w - 0.36,
        0.34,
        title,
        font_size=13,
        bold=True,
        color=C_TEXT,
    )
    add_textbox(
        slide,
        x + 0.18,
        y + 0.86,
        w - 0.36,
        h - 1.00,
        body,
        font_size=11,
        color=C_SUBTEXT,
        line_spacing=1.24,
    )


def build_p1_cover(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_DARK_BG)

    left_w = CONTENT_W * 0.58
    right_w = CONTENT_W * 0.38
    right_x = SLIDE_W - MARGIN - right_w

    add_rect(slide, MARGIN, 0.95, 3.85, 0.34, fill_color=RGBColor(0x1E, 0x3A, 0x8A), border_color=C_BLUE)
    add_textbox(
        slide,
        MARGIN + 0.1,
        0.95,
        3.65,
        0.34,
        "AI PRODUCT MANAGER PORTFOLIO · 2026",
        font_size=10,
        bold=True,
        color=C_BLUE_LIGHT,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    add_textbox(slide, MARGIN, 1.55, left_w, 0.72, "TeamFlow", font_size=38, bold=True, color=C_WHITE)
    add_textbox(
        slide,
        MARGIN,
        2.32,
        left_w,
        0.85,
        "面向研发团队的跨会议项目决策记忆与冲突管理系统",
        font_size=20,
        bold=True,
        color=C_BLUE_LIGHT,
        line_spacing=1.25,
    )
    add_rect(slide, MARGIN, 3.35, 1.8, 0.04, fill_color=C_BLUE, border_color=None, rounded=False)
    add_textbox(
        slide,
        MARGIN,
        3.60,
        left_w,
        0.75,
        "单次结构化提取  ×  Human-in-the-loop  ×  离线评测与工程确定性兜底",
        font_size=13,
        color=C_GRAY_TEXT,
        line_spacing=1.3,
    )

    add_rect(
        slide,
        MARGIN,
        5.55,
        left_w - 0.3,
        1.15,
        fill_color=RGBColor(0x1E, 0x29, 0x3B),
        border_color=RGBColor(0x33, 0x41, 0x55),
    )
    add_textbox(
        slide,
        MARGIN + 0.2,
        5.68,
        left_w - 0.7,
        0.9,
        "汇报人：[您的姓名]    |    求职意向：AI 产品经理实习\nGitHub 仓库：https://github.com/[your-username]/TeamFlow",
        font_size=11,
        color=C_GRAY_TEXT,
        line_spacing=1.35,
        valign=MSO_ANCHOR.MIDDLE,
    )

    add_rect(
        slide,
        right_x - 0.12,
        1.25,
        right_w + 0.12,
        4.95,
        fill_color=RGBColor(0x1E, 0x29, 0x3B),
        border_color=RGBColor(0x33, 0x41, 0x55),
    )
    add_fitted_picture(
        slide,
        "01_conflict_review.png",
        right_x,
        1.38,
        right_w - 0.12,
        4.45,
        "第 2 场会后审核台（冲突高亮 + 原文定位）",
        border_color=C_WHITE,
        dark_mode=True,
    )
    add_textbox(
        slide,
        right_x,
        5.88,
        right_w - 0.12,
        0.26,
        "实机运行截图 · 第 2 场压测复盘冲突拦截",
        font_size=10,
        color=C_BLUE_LIGHT,
        align=PP_ALIGN.CENTER,
    )


def build_p2_pain_and_competitors(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "01 · WHY NOW & COMPETITIVE ANALYSIS", "痛点洞察与竞品拆解：为什么需要跨会议项目记忆", 2)

    left_w = CONTENT_W * 0.43
    gap = 0.28
    right_x = MARGIN + left_w + gap
    right_w = CONTENT_W - left_w - gap

    pains = [
        (
            "痛点 01",
            "单场纪要 ≠ 项目记忆",
            "现有会议 AI 只做单场总结。连续 3 场评审后新方案推翻旧方案，团队仍拿着过期纪要继续开发。",
            C_RED_SOFT,
            C_RED,
        ),
        (
            "痛点 02",
            "决策变更无痕可溯",
            "为什么改架构、谁拍板的、替代了哪条历史结论，长期散落在聊天记录与多份孤立文档中。",
            C_AMBER_SOFT,
            C_AMBER,
        ),
        (
            "痛点 03",
            "AI 幻觉污染协作信任",
            "全自动提取常将口头玩笑、被否决提议写入正式结论，研发与 PM 不敢直接信任 AI 产出。",
            C_BLUE_SOFT,
            C_BLUE,
        ),
    ]
    card_h = 1.72
    for idx, (badge, title, body, bg, fg) in enumerate(pains):
        cy = 1.30 + idx * (card_h + 0.18)
        add_info_card(slide, MARGIN, cy, left_w, card_h, badge, title, body, badge_bg=bg, badge_fg=fg)

    add_textbox(slide, right_x, 1.26, right_w, 0.30, "市场竞品能力矩阵对比", font_size=13, bold=True, color=C_TEXT)
    rows_data = [
        ["对比维度", "传统会议纪要 AI\n(腾讯会议/飞书妙记)", "项目管理工具\n(Jira/飞书项目)", "TeamFlow\n(本产品)"],
        ["核心定位", "单场转写与通用摘要", "结构化任务流转看板", "跨会议项目决策记忆与冲突防呆"],
        ["跨会议决策\n冲突检测", "不支持\n(各场会议互相孤立)", "不支持\n(仅靠人工手动改描述)", "支持\n(自动识别推翻并标红预警)"],
        ["原文防幻觉\n溯源", "仅整段纪要回顾", "无会议上下文绑定", "强制引用 [S编号] 校验，点击高亮"],
        ["人工审核与\n版本回滚", "纯文本自由编辑", "支持任务状态流转", "HITL 确认入库 + 决策 v1→v2 + 回滚"],
    ]
    tbl_shape = slide.shapes.add_table(5, 4, Inches(right_x), Inches(1.62), Inches(right_w), Inches(5.18))
    tbl = tbl_shape.table
    col_widths = [1.22, 1.80, 1.72, 1.95]
    for i, cw in enumerate(col_widths):
        tbl.columns[i].width = Inches(cw)

    for r_idx, row in enumerate(rows_data):
        for c_idx, val in enumerate(row):
            is_header = r_idx == 0
            is_teamflow = c_idx == 3
            if is_header:
                bg = C_BLUE if is_teamflow else C_TEXT
                fg = C_WHITE
                bold = True
            else:
                bg = C_BLUE_SOFT if is_teamflow else C_WHITE
                fg = C_BLUE if (is_teamflow and r_idx > 0) else (C_TEXT if c_idx == 0 else C_SUBTEXT)
                bold = c_idx == 0 or is_teamflow
            style_table_cell(tbl.cell(r_idx, c_idx), val, font_size=10, bold=bold, color=fg, bg_color=bg)


def build_p3_tradeoffs(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "02 · MVP SCOPE & TRADE-OFFS", "MVP 范围界定与三次核心产品取舍（Non-Goals）", 3)

    gap = 0.28
    card_w = (CONTENT_W - 2 * gap) / 3
    cards = [
        (
            "取舍 01 · 架构瘦身",
            "6 个独立 Agent 复杂编排",
            "2 次 LLM 调用 + 确定性 SQL 状态机",
            "• 单次 Structured Output 上下文更连贯，延迟与 Token 成本减半。\n• 记忆检索与状态流转交给 SQL 事务，100% 稳定可控，消除 Agent 误写风险。",
        ),
        (
            "取舍 02 · 场景聚焦",
            "会中实时 AI 分析与音频流介入",
            "会后审核台 + 会前简报双闭环",
            "• 会中讨论尚未定论，实时跑 LLM 极易误报冲突且打断开会心流。\n• 将 AI 集中在高信噪比节点（会后沉淀 + 会前对齐），ROI 最高。",
        ),
        (
            "取舍 03 · 交互减负",
            "复杂登录鉴权与 RBAC 权限隔离",
            "零登录开箱即用体验沙盒",
            "• MVP 优先验证跨会议记忆与冲突拦截核心闭环，消除体验门槛。\n• 顶部支持项目切换，RBAC 权限与数据脱敏纳入 V2 企业级路线。",
        ),
    ]

    for idx, (head, cut_text, new_text, reason) in enumerate(cards):
        cx = MARGIN + idx * (card_w + gap)
        add_rect(slide, cx, 1.32, card_w, 5.48, fill_color=C_WHITE, border_color=C_BORDER)
        add_rect(slide, cx, 1.32, card_w, 0.46, fill_color=C_TEXT, border_color=None, rounded=False)
        add_textbox(
            slide,
            cx + 0.16,
            1.32,
            card_w - 0.32,
            0.46,
            head,
            font_size=12,
            bold=True,
            color=C_WHITE,
            valign=MSO_ANCHOR.MIDDLE,
        )

        add_rect(slide, cx + 0.18, 1.94, card_w - 0.36, 1.05, fill_color=C_RED_SOFT, border_color=C_RED_BORDER)
        add_textbox(slide, cx + 0.30, 2.02, card_w - 0.60, 0.24, "✕ 砍掉的伪复杂度", font_size=10, bold=True, color=C_RED)
        add_textbox(slide, cx + 0.30, 2.28, card_w - 0.60, 0.60, cut_text, font_size=12, bold=True, color=C_TEXT)

        add_textbox(
            slide,
            cx + 0.18,
            3.02,
            card_w - 0.36,
            0.34,
            "▼  收敛为 MVP 极简方案",
            font_size=10,
            bold=True,
            color=C_BLUE,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
        )

        add_rect(slide, cx + 0.18, 3.38, card_w - 0.36, 3.22, fill_color=C_GREEN_SOFT, border_color=C_GREEN_BORDER)
        add_textbox(slide, cx + 0.30, 3.48, card_w - 0.60, 0.24, "✓ 落地实现与 ROI 理由", font_size=10, bold=True, color=C_GREEN)
        add_textbox(slide, cx + 0.30, 3.76, card_w - 0.60, 0.56, new_text, font_size=13, bold=True, color=C_TEXT)
        add_textbox(
            slide,
            cx + 0.30,
            4.38,
            card_w - 0.60,
            2.12,
            reason,
            font_size=11,
            color=C_SUBTEXT,
            line_spacing=1.28,
        )


def build_p4_architecture(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "03 · ARCHITECTURE & ANTI-HALLUCINATION", "系统架构与防幻觉产品机制（How It Works）", 4)

    add_rect(slide, MARGIN, 1.30, CONTENT_W, 2.25, fill_color=C_WHITE, border_color=C_BORDER)
    add_textbox(
        slide,
        MARGIN + 0.2,
        1.40,
        CONTENT_W - 0.4,
        0.28,
        "端到端业务与工程流水线（2 次 LLM 调用 + 确定性状态机）",
        font_size=12,
        bold=True,
        color=C_TEXT,
    )

    steps = [
        ("1", "导入 ASR 转写", "粘贴文本或上传\n.txt / .md 文件", C_BLUE_SOFT, C_BLUE),
        ("2", "段落切片", "解析为带编号段落\n[S1..Sn] + 时间戳", C_BLUE_SOFT, C_BLUE),
        ("3", "Call 1 单次提取", "注入历史记忆，输出\n决策/冲突/任务/问题", C_BLUE, C_WHITE),
        ("4", "确定性引用校验", "verify_segment_\ncitations 过滤幻觉", C_GREEN_SOFT, C_GREEN),
        ("5", "HITL 审核台", "冲突标红防呆\n点击高亮溯源原文", C_AMBER_SOFT, C_AMBER),
        ("6", "SQL 事务 & 简报", "原子入库 v1→v2\nCall 2 生成会前简报", C_BLUE, C_WHITE),
    ]
    arrow_w = 0.22
    step_w = (CONTENT_W - 0.4 - 5 * arrow_w) / 6
    start_x = MARGIN + 0.2
    for idx, (num, stitle, sdesc, bg, fg) in enumerate(steps):
        sx = start_x + idx * (step_w + arrow_w)
        is_dark = bg == C_BLUE
        bd = C_BLUE if is_dark else C_BORDER_STRONG
        add_rect(slide, sx, 1.82, step_w, 1.50, fill_color=bg, border_color=bd, border_pt=1.2)
        add_textbox(
            slide,
            sx + 0.08,
            1.90,
            step_w - 0.16,
            0.26,
            f"STEP {num}",
            font_size=10,
            bold=True,
            color=C_BLUE_LIGHT if is_dark else fg,
            align=PP_ALIGN.CENTER,
        )
        add_textbox(
            slide,
            sx + 0.08,
            2.16,
            step_w - 0.16,
            0.34,
            stitle,
            font_size=11.5,
            bold=True,
            color=C_WHITE if is_dark else C_TEXT,
            align=PP_ALIGN.CENTER,
        )
        add_textbox(
            slide,
            sx + 0.08,
            2.54,
            step_w - 0.16,
            0.70,
            sdesc,
            font_size=10,
            color=C_GRAY_TEXT if is_dark else C_SUBTEXT,
            align=PP_ALIGN.CENTER,
            line_spacing=1.2,
        )
        if idx < len(steps) - 1:
            add_textbox(
                slide,
                sx + step_w,
                2.32,
                arrow_w,
                0.4,
                "→",
                font_size=14,
                bold=True,
                color=C_BLUE,
                align=PP_ALIGN.CENTER,
                valign=MSO_ANCHOR.MIDDLE,
            )

    gap = 0.28
    cw = (CONTENT_W - 2 * gap) / 3
    mechs = [
        (
            "防幻觉机制 01",
            "[S编号] 原文强制核验",
            "模型仅引用段落编号，后端代码逐条校验编号是否存在并标记「已核实 / 待核实」，点击直接滚动高亮原文，彻底消灭编造引用。",
            C_GREEN_SOFT,
            C_GREEN,
        ),
        (
            "防呆机制 02",
            "分级审核防呆",
            "常规候选项支持「一键采纳常规项」提效；涉及推翻历史决策的高危冲突卡片自动跳过并锁定为「待审核」，必须人工逐条拍板。",
            C_RED_SOFT,
            C_RED,
        ),
        (
            "容错机制 03",
            "最新会议原子回滚",
            "提供 reopen_meeting_review 撤回入库能力，仅允许撤回最新一场已确认会议，防止中间场次撤回导致跨会议决策替代链断裂。",
            C_BLUE_SOFT,
            C_BLUE,
        ),
    ]
    for idx, (b, t, d, bg, fg) in enumerate(mechs):
        add_info_card(slide, MARGIN + idx * (cw + gap), 3.80, cw, 2.98, b, t, d, badge_bg=bg, badge_fg=fg)


def build_p5_demo_review(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "04 · PRODUCT DEMO 1 — HITL CONSOLE", "核心功能演示 1：会后审核台与跨会议冲突拦截", 5)

    left_w = CONTENT_W * 0.63
    gap = 0.26
    right_x = MARGIN + left_w + gap
    right_w = CONTENT_W - left_w - gap

    add_rect(slide, MARGIN, 1.30, left_w, 5.50, fill_color=C_WHITE, border_color=C_BORDER)
    add_fitted_picture(
        slide,
        "01_conflict_review.png",
        MARGIN + 0.10,
        1.40,
        left_w - 0.20,
        5.00,
        "第 2 场会后审核台：红色冲突卡片 + 右侧高亮原文 [S2..S8]",
    )
    add_textbox(
        slide,
        MARGIN + 0.12,
        6.45,
        left_w - 0.24,
        0.28,
        "图：第 2 场压测复盘评审会（Live LLM 模式），左侧冲突标红预警，右侧原文 [S2]–[S8] 同步高亮定位",
        font_size=10,
        color=C_MUTED,
        align=PP_ALIGN.CENTER,
    )

    points = [
        (
            "冲突精准预警",
            "跨会议决策冲突拦截",
            "第 2 场压测复盘推翻第 1 场「纯 Redis Cluster」方案，系统自动标红「将替代历史决策」，并列出 5 万 QPS / 320ms 超红线依据。",
            C_RED_SOFT,
            C_RED,
        ),
        (
            "高危变更防呆",
            "冲突项强制人工把关",
            "点击「一键采纳常规项」可批量通过普通任务与新决策，高危冲突卡片仍强制保留「待审核」，把误判拦截在入库前。",
            C_AMBER_SOFT,
            C_AMBER,
        ),
        (
            "溯源与 ASR 纠偏",
            "原文定位 + 语音错字修复",
            "点击 [S2]~[S8] 右侧精准滚动高亮；AI 摘要自动将语音错字「咖啡因缓存」纠偏为 Caffeine 本地缓存，同时完整保留原话。",
            C_GREEN_SOFT,
            C_GREEN,
        ),
    ]
    ch = 1.72
    for idx, (b, t, d, bg, fg) in enumerate(points):
        add_info_card(slide, right_x, 1.30 + idx * (ch + 0.17), right_w, ch, b, t, d, badge_bg=bg, badge_fg=fg)


def build_p6_demo_memory(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "05 · PRODUCT DEMO 2 — PROJECT MEMORY", "核心功能演示 2：决策版本演进看板与原子回滚", 6)

    left_w = CONTENT_W * 0.61
    gap = 0.28
    right_x = MARGIN + left_w + gap
    right_w = CONTENT_W - left_w - gap

    add_rect(slide, MARGIN, 1.30, left_w, 5.50, fill_color=C_WHITE, border_color=C_BORDER)
    add_fitted_picture(
        slide,
        "02_memory_board.png",
        MARGIN + 0.10,
        1.40,
        left_w - 0.20,
        5.00,
        "项目记忆看板：v2 替代 v1 决策演进链 + 任务与问题状态",
    )
    add_textbox(
        slide,
        MARGIN + 0.12,
        6.45,
        left_w - 0.24,
        0.28,
        "图：项目记忆看板展示 ID #1（已替代 v1）→ ID #3（有效 v2）演进链，以及已完成任务归档状态",
        font_size=10,
        color=C_MUTED,
        align=PP_ALIGN.CENTER,
    )

    cards = [
        (
            "版本化替代机制",
            "Superseded 演进链而非硬删除",
            "• 旧决策 v1 ID #1（纯 Redis）自动置灰加删除线，双向关联「已被新决策 #3 替代」。\n• 新决策升级为 v2 ID #3（Caffeine + Redis 二级缓存），保留完整来源会议与原文引用。\n• 第 1 场已完成的 2 项任务标记为「已完成」，不再干扰后续待办统计。",
            C_BLUE_SOFT,
            C_BLUE,
        ),
        (
            "安全反悔容错",
            "原子事务回滚（Reopen）",
            "• 针对实际使用中「漏点采纳误入库」的高频误操作，支持撤回最新一场已确认会议。\n• 在同一 SQL 事务内删除本场新增记忆并将旧决策恢复为 active，同时保留用户在审核台上的历史勾选状态，兼顾数据一致性与操作体验。",
            C_GREEN_SOFT,
            C_GREEN,
        ),
    ]
    ch = 2.65
    for idx, (b, t, d, bg, fg) in enumerate(cards):
        add_info_card(slide, right_x, 1.30 + idx * (ch + 0.20), right_w, ch, b, t, d, badge_bg=bg, badge_fg=fg)


def build_p7_demo_briefing(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "06 · PRODUCT DEMO 3 — PRE-MEETING BRIEFING", "核心功能演示 3：会前简报闭环与人机协同保护", 7)

    left_w = CONTENT_W * 0.61
    gap = 0.28
    right_x = MARGIN + left_w + gap
    right_w = CONTENT_W - left_w - gap

    add_rect(slide, MARGIN, 1.30, left_w, 5.50, fill_color=C_WHITE, border_color=C_BORDER)
    add_fitted_picture(
        slide,
        "03_briefing.png",
        MARGIN + 0.10,
        1.40,
        left_w - 0.20,
        5.00,
        "会前简报生成页：Context Snapshot + 6 大板块 + 锁定保护",
    )
    add_textbox(
        slide,
        MARGIN + 0.12,
        6.45,
        left_w - 0.24,
        0.28,
        "图：基于 3 场已确认会议自动组装 4 层上下文，Context Snapshot 精准过滤旧决策 #1 与已完成任务 #1/#2",
        font_size=10,
        color=C_MUTED,
        align=PP_ALIGN.CENTER,
    )

    cards = [
        (
            "价值前置 · 会前 1 分钟",
            "4 层记忆组装 + Context Snapshot",
            "• 确定性 SQL 组装 4 层项目记忆（默认仅加载 Layer 1–3 结构化结论，按需勾选 Layer 4 原文以控制 Token 成本）。\n• Call 2 生成 6 大板块会前速览，并在顶部固化 Context Snapshot 溯源 ID 清单，确保开会基线可审计、可复现。",
            C_BLUE_SOFT,
            C_BLUE,
        ),
        (
            "人机协同 · 粒度锁定",
            "重生成严格保留人工修改",
            "• 用户在简报中手工微调某板块并开启「锁定保护」（locked=True / user_edited=True）后，点击重新生成简报。\n• 后端仅刷新未锁定板块并递增版本号，被锁定的板块原文保留，解决「AI 重写覆盖人工心血」的经典痛点。",
            C_AMBER_SOFT,
            C_AMBER,
        ),
    ]
    ch = 2.65
    for idx, (b, t, d, bg, fg) in enumerate(cards):
        add_info_card(slide, right_x, 1.30 + idx * (ch + 0.20), right_w, ch, b, t, d, badge_bg=bg, badge_fg=fg)


def build_p8_offline_eval(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "07 · OFFLINE EVALUATION & MODEL BENCHMARK", "V1 离线评测集设计与模型选型盲测对比", 8)

    add_rect(slide, MARGIN, 1.30, CONTENT_W, 1.42, fill_color=C_BLUE_SOFT, border_color=C_BLUE)
    add_textbox(
        slide,
        MARGIN + 0.22,
        1.40,
        CONTENT_W - 0.44,
        0.28,
        "自建《支付网关 V2.0 架构重构》3 场连续高仿真 ASR 测试语料（埋入 4 类真实边界陷阱）",
        font_size=13,
        bold=True,
        color=C_BLUE,
    )
    add_textbox(
        slide,
        MARGIN + 0.22,
        1.74,
        CONTENT_W - 0.44,
        0.88,
        "① 跨会议决策推翻：第 1 场「纯 Redis」→ 第 2 场压测超红线后改为「Caffeine + Redis 二级缓存」\n"
        "② 当场否决试探提议：第 2 场产品重提「一期加银联」但评估后仍维持支付宝/微信，检验是否误报 AMEND\n"
        "③ 口头玩笑与 ASR 错字干扰：第 3 场「退回纯 Redis 裸奔」玩笑干扰 + 「咖啡因缓存 / 秘等」语音同音错字",
        font_size=11,
        color=C_TEXT,
        line_spacing=1.28,
    )

    rows_data = [
        ["评测维度", "DeepSeek（V1 基线）", "Qwen（V1 基线）", "产品归因与选型启示"],
        [
            "模型性格",
            "高召回、偏激进\n尽量不漏掉任何潜在改动",
            "高精准、偏保守\n对未明确拍板内容更克制",
            "单一模型在 V1 Prompt 下均存在明显盲区，无法直接上线商用",
        ],
        [
            "优势表现",
            "信息捕捉全面、时间序规范、子串引用无省略",
            "抗玩笑干扰强、任务拆分边界清晰",
            "必须走「Prompt 强约束 + 后端工程确定性兜底」双轨并行",
        ],
        [
            "暴露出的\n核心 Bad Case",
            "① 银联否决仍强行出 AMEND 噪音\n② 常规技术提醒脑补成未决问题\n③ 第 3 场按负责人误覆盖旧任务 ID（高危）",
            "① 关闭未决问题 Q1 却漏建 D3 新决策（记忆断层）\n② quote 擅自加 ... 致高亮匹配失败\n③ NEW 任务误填 resolution_note",
            "4 类真实 Bad Case 直接驱动 V2 Prompt 补丁与后端防篡改代码落地",
        ],
    ]
    tbl_shape = slide.shapes.add_table(4, 4, Inches(MARGIN), Inches(2.94), Inches(CONTENT_W), Inches(3.86))
    tbl = tbl_shape.table
    col_widths = [1.73, 3.60, 3.60, 3.30]
    for i, cw in enumerate(col_widths):
        tbl.columns[i].width = Inches(cw)

    for r_idx, row in enumerate(rows_data):
        for c_idx, val in enumerate(row):
            is_header = r_idx == 0
            if is_header:
                bg = C_TEXT if c_idx != 3 else C_BLUE
                fg = C_WHITE
                bold = True
            else:
                bg = C_RED_SOFT if (r_idx == 3 and c_idx in (1, 2)) else (C_BLUE_SOFT if c_idx == 3 else C_WHITE)
                fg = C_RED if (r_idx == 3 and c_idx in (1, 2)) else (C_TEXT if c_idx in (0, 3) else C_SUBTEXT)
                bold = c_idx == 0 or (r_idx == 3 and c_idx == 3)
            style_table_cell(tbl.cell(r_idx, c_idx), val, font_size=10.5, bold=bold, color=fg, bg_color=bg)


def build_p9_iteration_and_live(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "08 · V1 → V2 ITERATION & LIVE VERIFICATION", "V1 → V2 调优迭代与第 3 场 Live 真机验收", 9)

    left_w = CONTENT_W * 0.56
    gap = 0.26
    right_x = MARGIN + left_w + gap
    right_w = CONTENT_W - left_w - gap

    rows_data = [
        ["V1 暴露问题", "V2 Prompt + 工程兜底补丁", "Live 真机验收结果"],
        [
            "quote 加省略号\n导致原文定位失效",
            "改为引用 [S1..Sn] 段落编号 +\nverify_segment_citations 代码校验",
            "3 场会议全部候选项\n引用核实率 100%",
        ],
        [
            "银联重申误报 AMEND\n关闭问题漏建决策",
            "V2 Prompt 增加禁重申噪音与\nQ→D 解决强制同步建决策约束",
            "第 2 场零噪音干扰\n灰度决策 ID #4 同步入库",
        ],
        [
            "同负责人任务\nID 串台覆盖原标题",
            "Prompt 禁用负责人关联 +\nUPDATE_STATUS 强制锁定原 title",
            "第 3 场张伟/周敏新任务\n零串台、Owner 无括号",
        ],
        [
            "口头玩笑误报冲突\nMock 抽取冗余",
            "切换 Live LLM 对比 Mock 降级\n（12 条杂乱抽取 → 4 条精炼）",
            "第 3 场「退回纯 Redis」\n玩笑 0 冲突误报",
        ],
    ]
    tbl_shape = slide.shapes.add_table(5, 3, Inches(MARGIN), Inches(1.30), Inches(left_w), Inches(5.50))
    tbl = tbl_shape.table
    col_widths = [1.85, 2.75, 2.25]
    for i, cw in enumerate(col_widths):
        tbl.columns[i].width = Inches(cw)

    for r_idx, row in enumerate(rows_data):
        for c_idx, val in enumerate(row):
            is_header = r_idx == 0
            if is_header:
                bg = C_TEXT if c_idx != 2 else C_GREEN
                fg = C_WHITE
                bold = True
            else:
                bg = C_GREEN_SOFT if c_idx == 2 else C_WHITE
                fg = C_GREEN if c_idx == 2 else (C_TEXT if c_idx == 0 else C_SUBTEXT)
                bold = c_idx in (0, 2)
            style_table_cell(tbl.cell(r_idx, c_idx), val, font_size=10, bold=bold, color=fg, bg_color=bg)

    add_rect(slide, right_x, 1.30, right_w, 3.68, fill_color=C_WHITE, border_color=C_BORDER)
    add_fitted_picture(
        slide,
        "04_meeting3_live.png",
        right_x + 0.08,
        1.38,
        right_w - 0.16,
        3.22,
        "第 3 场 Live LLM 实测：冲突 (0)，4 条全核实",
    )
    add_textbox(
        slide,
        right_x + 0.10,
        4.66,
        right_w - 0.20,
        0.26,
        "图：第 3 场上线前 Go/No-Go 检查会（Live 模式，0 冲突误报）",
        font_size=10,
        color=C_MUTED,
        align=PP_ALIGN.CENTER,
    )

    add_rect(slide, right_x, 5.12, right_w, 1.68, fill_color=C_AMBER_SOFT, border_color=C_AMBER)
    add_textbox(
        slide,
        right_x + 0.16,
        5.22,
        right_w - 0.32,
        0.28,
        "诚实复盘：为什么 Human-in-the-loop 不可替代？",
        font_size=11.5,
        bold=True,
        color=C_AMBER,
    )
    add_textbox(
        slide,
        right_x + 0.16,
        5.52,
        right_w - 0.32,
        1.20,
        "第 3 场 Live 实测中，模型将「实时运营监控大盘暂缓」归类为决策而非未决问题（因会中已有明确结论）。面对此类语义灰色地带，审核台允许 PM 一键改类/忽略后再入库，这正是人机协同的护城河。",
        font_size=10.5,
        color=C_TEXT,
        line_spacing=1.24,
    )


def build_p10_roadmap(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header_footer(slide, "09 · ROADMAP & RETROSPECTIVE", "V2 企业级演进规划与个人产品复盘", 10)

    gap = 0.28
    cw = (CONTENT_W - 2 * gap) / 3
    roadmap = [
        (
            "短期 · V2.1",
            "数据接入自动化",
            "• 封装为企微 / 飞书 / 腾讯会议连接器或 WorkBuddy 开放平台 Skill，对接会议纪要 Webhook 自动推送。\n• 消除手动复制粘贴转写稿的冷启动摩擦，寄生现有办公生态完成低成本分发。",
            C_BLUE_SOFT,
            C_BLUE,
        ),
        (
            "中期 · V2.2",
            "企业级安全与权限",
            "• 补齐项目级 RBAC 权限隔离与跨团队借阅审批。\n• 增加支付/研发敏感字段脱敏网关，支持私有化大模型部署，满足金融与政企合规要求。",
            C_GREEN_SOFT,
            C_GREEN,
        ),
        (
            "长期 · V3.0",
            "记忆图谱与全量回滚",
            "• 在变更日志中引入 previous_status 快照，支持任意历史任务状态精确还原与审计回放。\n• 构建跨项目决策依赖图谱，当上游架构变更时自动向关联下游团队发出影响面预警。",
            C_AMBER_SOFT,
            C_AMBER,
        ),
    ]
    for idx, (b, t, d, bg, fg) in enumerate(roadmap):
        add_info_card(slide, MARGIN + idx * (cw + gap), 1.32, cw, 3.82, b, t, d, badge_bg=bg, badge_fg=fg)

    add_rect(slide, MARGIN, 5.36, CONTENT_W, 1.46, fill_color=C_DARK_BG, border_color=None)
    add_textbox(
        slide,
        MARGIN + 0.24,
        5.48,
        CONTENT_W - 0.48,
        0.30,
        "个人复盘与开源交付",
        font_size=13,
        bold=True,
        color=C_BLUE_LIGHT,
    )
    add_textbox(
        slide,
        MARGIN + 0.24,
        5.82,
        CONTENT_W - 0.48,
        0.90,
        "• 核心认知：好的 AI 产品不是堆砌 Agent，而是用「单次结构化推理 + 确定性工程约束 + 离线评测闭环」把不确定性关进笼子。\n"
        "• 项目已完整开源（含前后端源码、8 项 E2E 测试、3 场评测语料与对比分析）  |  GitHub：https://github.com/[your-username]/TeamFlow",
        font_size=11,
        color=C_GRAY_TEXT,
        line_spacing=1.32,
    )


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)

    build_p1_cover(prs)
    build_p2_pain_and_competitors(prs)
    build_p3_tradeoffs(prs)
    build_p4_architecture(prs)
    build_p5_demo_review(prs)
    build_p6_demo_memory(prs)
    build_p7_demo_briefing(prs)
    build_p8_offline_eval(prs)
    build_p9_iteration_and_live(prs)
    build_p10_roadmap(prs)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUTPUT_PATH))
    print(f"Generated PPTX: {OUTPUT_PATH} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
