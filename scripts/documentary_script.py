"""RED HORIZON V6 — Complete 5-Minute Bilingual IMAX Documentary Script (English & Persian)
and CinemaScope ASS Subtitle Generator.
Timed precisely across all 5 Chapters (300 seconds, 20 shots) including Cockpit Cutaways & EVA Finale."""
import argparse
import sys
from pathlib import Path

# Each cue: (start_sec, end_sec, english_line, persian_line)
SCRIPT_BY_CHAPTER = {
    1: [
        (4.8, 12.2,
         "Four hundred kilometres above the cradle of humanity, ARES-IX slips free from the Orbital Gateway.",
         "چهارصد کیلومتر بر فراز گهواره بشریت، فضاپیمای آرِس-۹ از ایستگاه مداری جدا می‌شود."),
        (14.5, 22.8,
         "Six methalox engines awaken in absolute silence — carving three point six kilometres per second from Earth's gravity well.",
         "شش موتور متالاکس در سکوت مطلق بیدار می‌شوند تا با شتاب ۳.۶ کیلومتر بر ثانیه، چاه گرانش زمین را بشکافند."),
        (28.0, 36.2,
         "Inside the flight deck, two point five gravities press the crew into carbon couches as the blue limb bends away.",
         "درون عرشه پرواز، فشار ۲.۵ برابر گرانش خدمه را در صندلی‌ها می‌فشارد و افق آبی زمین در پسِ سر خم می‌شود."),
        (41.0, 50.5,
         "For the first time in human history, a vessel leaves home not to circle a moon, but to cross an ocean of night.",
         "برای نخستین بار در تاریخ بشر، سفینه‌ای خانه را نه برای چرخش به دور ماه، که برای عبور از اقیانوسی از شب ترک می‌کند."),
        (52.0, 58.2,
         "Two hundred and ten days to another world.",
         "دویست و ده روز تا جهانی دیگر."),
    ],
    2: [
        (5.0, 13.5,
         "On the Hohmann transfer ellipse, every engine falls silent. Only Newton's laws carry ARES-IX across two hundred million kilometres.",
         "روی بیضی انتقال هومان، تمام موتورها خاموش می‌شوند؛ اکنون تنها قوانین نیوتن آرِس-۹ را از دویست میلیون کیلومتر خلأ عبور می‌دهند."),
        (17.0, 25.8,
         "As distance from the Sun stretches toward one point five two astronomical units, sunlight thins to less than half its terrestrial fire.",
         "با دور شدن از خورشید تا ۱.۵۲ واحد نجومی، تابش آفتاب به کمتر از نیمی از گرمای زمین فروکش می‌کند."),
        (30.5, 39.2,
         "Cold-rolled stainless steel gleams against fifty-five thousand stars — a fragile lantern drifting through the heliocentric dark.",
         "بدنه استیل کرایوژنیک در برابر پنجاه و پنج هزار ستاره می‌درخشد؛ فانوسی شکننده شناور در تاریکی میان‌سیاره‌ای."),
        (44.0, 56.5,
         "Then, past the scarred silhouette of Phobos, a rust-coloured crescent swells to fill the forward horizon. Mars.",
         "و آنگاه، فراتر از سایه زخم‌خورده قمر فوبوس، هلالی زنگارگون افق را پر می‌کند: مریخ."),
    ],
    3: [
        (4.5, 12.2,
         "Entry interface: one hundred and twenty-five kilometres altitude, seven point two kilometres per second. Mach twenty-eight.",
         "مرز ورود به اتمسفر: ارتفاع ۱۲۵ کیلومتر، سرعت ۷.۲ کیلومتر بر ثانیه. ماخ بیست و هشت."),
        (15.0, 24.5,
         "Thin carbon dioxide slams into the heatshield and compresses sevenfold — igniting a detached bow shock at three thousand Kelvin.",
         "دی‌اکسید کربن رقیق به سپر حرارتی می‌کوبد و هفت برابر فشرده می‌شود؛ موج شوک کمانی در دمای سه هزار کلوین شعله می‌کشد."),
        (29.5, 38.2,
         "Inside the cockpit, crimson plasma floods the visors while four gravities of aerodynamic drag hammer the titanium frame.",
         "درون کابین، درخشش سرخ پلاسما روی ویزورهای طلایی می‌رقصد و چهار برابر گرانش بدنه تیتانیومی را می‌لرزاند."),
        (43.0, 52.8,
         "Thousands of hexagonal carbon-phenolic tiles radiate incandescent white-orange, shedding ninety-nine percent of orbital kinetic energy.",
         "هزاران کاشی شش‌ضلعی کربن-فنولیک سپید و نارنجی می‌درخشند و نود و نه درصد انرژی جنبشی مداری را به حرارت بدل می‌کنند."),
        (54.2, 58.6,
         "Blackout broken. The plasma wall yields.",
         "قطع ارتباط شکست؛ دیوار پلاسما تسلیم می‌شود."),
    ],
    4: [
        (4.8, 13.0,
         "Eighteen kilometres above the ancient riverbed of Jezero Crater, four aerodynamic flaps bite into the thin Martian sky.",
         "هجده کیلومتر بر فراز بستر رودخانه باستانی دهانه جیزرو، چهار بالک آیرودینامیکی در آسمان رقیق مریخ چنگ می‌زنند."),
        (17.5, 26.8,
         "The belly-flop flip begins. ARES-IX pitches seventy degrees from horizontal to vertical — firing Raptors directly into supersonic wind.",
         "مانور چرخش عمودی آغاز می‌شود؛ آرِس-۹ هفتاد درجه می‌چرخد و موتورهای رپتور را مستقیم رو به باد مافوق‌صوت روشن می‌کند."),
        (31.5, 41.2,
         "Six plumes lock into standing Mach shock diamonds, carving through six hundred and ten pascals of iron-oxide dust.",
         "شش ستون اگزوز در الماس‌های ماخ ایستا قفل می‌شوند و اتمسفر ۶۱۰ پاسکالیِ آغشته به غبار آهن را می‌شکافند."),
        (46.0, 57.5,
         "Below the roar of cryogenic fire, terraced delta cliffs and three-billion-year-old boulders rise to meet humanity.",
         "زیر غرش آتش کرایوژنیک، تراس‌های دلتای باستانی و صخره‌های سه‌میلیاردساله به پیشواز بشریت می‌آیند."),
    ],
    5: [
        (4.2, 12.4,
         "Two hundred metres. Hydraulic landing legs unlock and swing wide as three center Raptors throttle to a razor's edge.",
         "ارتفاع دویست متر؛ پایه‌های هیدرولیک فرود باز می‌شوند و سه موتور مرکزی با دقتی میلی‌متری رانش را تنظیم می‌کنند."),
        (16.0, 23.8,
         "Touchdown in Jezero Crater. Six thousand ballistic grains of basalt and hematite arc through Martian gravity — then vanish into silence.",
         "تماس با خاک دهانه جیزرو. شش هزار ذره بالستیک بازالت و هماتیت در گرانش مریخ قوس می‌زنند و در سکوت فرومی‌نشینند."),
        (26.5, 35.0,
         "On the flight deck, the engines cool. Beyond the armoured glass, an alien afternoon begins to fade.",
         "در عرشه پرواز، موتورها خاموش و سرد می‌شوند؛ آن‌سوی شیشه‌های زرهی، عصر جهانی بیگانه آرام آرام رنگ می‌بازد."),
        (39.0, 48.2,
         "One slow step in zero point three eight gravities — leaving the first human bootprints on the floor of an ancient Martian lake.",
         "یک گام آرام در ۰.۳۸ گرانش؛ نخستین ردپای انسان بر بستر دریاچه‌ای باستانی در مریخ نقش می‌بندد."),
        (50.2, 58.6,
         "And on the far rim of Jezero, fine dust scatters the setting sun into a haunting halo of blue. We have arrived.",
         "و بر لبه دورِ جیزرو، ذرات ریز غبار نور خورشیدِ رو به غروب را به هاله‌ای آبی‌رنگ می‌پراکنند. ما رسیدیم."),
    ],
}

def fmt_ass_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60.0
    return f"{h}:{m:02d}:{s:05.2f}"

def write_subtitle_ass(chapter: int, mode: str, out_path: Path):
    cues = SCRIPT_BY_CHAPTER[chapter]
    # CinemaScope 2.39:1 puts lower black bar at Y = 945..1080 on 1080p.
    # Place English crisp white just above bar (MarginV=152) and Persian inside lower safe zone (MarginV=42).
    header = """[Script Info]
Title: RED HORIZON V6 Documentary Narration Subtitles
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: NarrEN,DejaVu Sans,34,&H00F4F8FF,&H000000FF,&H90000000,&H64000000,0,0,0,0,100,100,1.0,0,1,2.0,1,2,110,110,152,1
Style: NarrFA,Vazirmatn,38,&H00FFE6B8,&H000000FF,&H96000000,&H64000000,0,0,0,0,100,100,0.0,0,1,2.2,1,2,110,110,44,1
Style: NarrFASingle,Vazirmatn,42,&H00F8FAFF,&H000000FF,&H96000000,&H64000000,0,0,0,0,100,100,0.0,0,1,2.2,1,2,110,110,54,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for t0, t1, en, fa in cues:
        s0 = fmt_ass_time(t0)
        s1 = fmt_ass_time(t1)
        if mode == "en":
            lines.append(f"Dialogue: 2,{s0},{s1},NarrEN,,0,0,0,,{{\\fad(350,400)}}{en}\n")
        elif mode == "fa":
            lines.append(f"Dialogue: 2,{s0},{s1},NarrFASingle,,0,0,0,,{{\\fad(350,400)}}{fa}\n")
        elif mode == "dual_en_fa":
            lines.append(f"Dialogue: 2,{s0},{s1},NarrEN,,0,0,0,,{{\\fad(350,400)}}{en}\n")
            lines.append(f"Dialogue: 2,{s0},{s1},NarrFA,,0,0,0,,{{\\fad(350,400)}}{fa}\n")

    out_path.write_text("".join(lines), encoding="utf-8")
    print(f"[SCRIPT V6] Wrote {mode} subtitle track ({len(cues)} cues) -> {out_path}")

def export_full_screenplay_md(out_path: Path):
    md = ["# RED HORIZON: 210 Days to Dust — Full 5-Minute Bilingual Documentary Screenplay\n\n"]
    titles = {
        1: "Chapter 1 (00:00–01:00) — Escape from the Gravity Well",
        2: "Chapter 2 (01:00–02:00) — The Heliocentric Silence",
        3: "Chapter 3 (02:00–03:00) — Wall of Plasma (Mach 28)",
        4: "Chapter 4 (03:00–04:00) — Supersonic Retropropulsion & The Flip",
        5: "Chapter 5 (04:00–05:00) — Touchdown in Jezero & The Blue Sunset",
    }
    for ch in range(1, 6):
        md.append(f"## {titles[ch]}\n\n")
        for t0, t1, en, fa in SCRIPT_BY_CHAPTER[ch]:
            g0 = (ch - 1) * 60 + t0
            g1 = (ch - 1) * 60 + t1
            md.append(f"**[{int(g0//60):02d}:{g0%60:04.1f} – {int(g1//60):02d}:{g1%60:04.1f}]**\n")
            md.append(f"> {en}\n>\n> {fa}\n\n")
    out_path.write_text("".join(md), encoding="utf-8")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--chapter", type=int, required=True)
    p.add_argument("--mode", choices=["dual_en_fa", "fa", "en", "none"], default="dual_en_fa")
    p.add_argument("--out", required=True)
    p.add_argument("--export-md", default=None)
    args = p.parse_args()

    if args.export_md:
        export_full_screenplay_md(Path(args.export_md))
    if args.mode != "none":
        write_subtitle_ass(args.chapter, args.mode, Path(args.out))

if __name__ == "__main__":
    main()
