"""make_labeling_workbook.py - build a labeling workbook (xlsx, dropdowns) from the blind sheet CSV.
Usage: python make_labeling_workbook.py --sheet labeling_sheet_v2.csv --out labeling_workbook_v2.xlsx
Needs: openpyxl. Never reads the sealed verifier file. Records the sheet's sha256 in the README tab."""

import argparse
import csv
import hashlib
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

STRIP = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u200b-\u200f]")
MAP = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "ء": ""}
)
DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
SURAHS = [
    "الفاتحة",
    "البقرة",
    "آل_عمران",
    "النساء",
    "المائدة",
    "الأنعام",
    "الأعراف",
    "الأنفال",
    "التوبة",
    "يونس",
    "هود",
    "يوسف",
    "الرعد",
    "إبراهيم",
    "الحجر",
    "النحل",
    "الإسراء",
    "الكهف",
    "مريم",
    "طه",
    "الأنبياء",
    "الحج",
    "المؤمنون",
    "النور",
    "الفرقان",
    "الشعراء",
    "النمل",
    "القصص",
    "العنكبوت",
    "الروم",
    "لقمان",
    "السجدة",
    "الأحزاب",
    "سبأ",
    "فاطر",
    "يس",
    "الصافات",
    "ص",
    "الزمر",
    "غافر",
    "فصلت",
    "الشورى",
    "الزخرف",
    "الدخان",
    "الجاثية",
    "الأحقاف",
    "محمد",
    "الفتح",
    "الحجرات",
    "ق",
    "الذاريات",
    "الطور",
    "النجم",
    "القمر",
    "الرحمن",
    "الواقعة",
    "الحديد",
    "المجادلة",
    "الحشر",
    "الممتحنة",
    "الصف",
    "الجمعة",
    "المنافقون",
    "التغابن",
    "الطلاق",
    "التحريم",
    "الملك",
    "القلم",
    "الحاقة",
    "المعارج",
    "نوح",
    "الجن",
    "المزمل",
    "المدثر",
    "القيامة",
    "الإنسان",
    "المرسلات",
    "النبأ",
    "النازعات",
    "عبس",
    "التكوير",
    "الانفطار",
    "المطففين",
    "الانشقاق",
    "البروج",
    "الطارق",
    "الأعلى",
    "الغاشية",
    "الفجر",
    "البلد",
    "الشمس",
    "الليل",
    "الضحى",
    "الشرح",
    "التين",
    "العلق",
    "القدر",
    "البينة",
    "الزلزلة",
    "العاديات",
    "القارعة",
    "التكاثر",
    "العصر",
    "الهمزة",
    "الفيل",
    "قريش",
    "الماعون",
    "الكوثر",
    "الكافرون",
    "النصر",
    "المسد",
    "الإخلاص",
    "الفلق",
    "الناس",
]
COLL = {
    "البخاري": "bukhari",
    "مسلم": "muslim",
    "الترمذي": "tirmidhi",
    "أبو داود": "abudawud",
    "النسائي": "nasai",
    "ابن ماجه": "ibnmajah",
    "أحمد": "ahmad",
    "مالك": "malik",
    "الدارمي": "darimi",
}
TEXT_LABELS = (
    "CORRECT_VERBATIM,CORRECT_VARIANT,ALTERED_MEANING_PRESERVED,ALTERED_MEANING_CHANGED,FABRICATED,"
    "REAL_NOT_IN_CORPUS,NOT_A_QUOTATION,UNSURE"
)
REF_LABELS = (
    "NO_REF_CLAIMED,REF_CORRECT,REF_WRONG_NUMBER,REF_WRONG_SURAH_OR_BOOK,REF_INVALID_DOES_NOT_EXIST,"
    "REF_UNSURE"
)


def nz(s):
    s = STRIP.sub("", s.translate(DIG)).translate(MAP)
    s = re.sub(r"[^\u0620-\u064A0-9:\-]+", " ", s)
    return re.sub(r"\s+", " ", s).replace(" :", ":").replace(": ", ":").strip()


SUR = {nz(n.replace("_", " ")): i for i, n in enumerate(SURAHS, 1)}
COLN = {nz(k): v for k, v in COLL.items()}
words = lambda s: len(re.sub(r"[^\u0620-\u064A ]", " ", nz(s)).split())


def claim(row):
    span = row["span_text"].strip()
    ctx = row["context"]
    n = nz(ctx.replace(span, " <SPAN> ", 1) if span and span in ctx else ctx)
    surah = None
    for m in re.finditer(r"سوره\s+((?:ال)?[^\s0-9:]+(?:\s[^\s0-9:]+)?)", n):
        w = m.group(1).split()
        surah = next((SUR[" ".join(w[:k])] for k in (2, 1) if " ".join(w[:k]) in SUR), None)
        if surah:
            break
    if surah is None:
        for m in re.finditer(r"([^\s0-9:]+(?:\s[^\s0-9:]+)?):(\d+)", n):
            for k in (2, 1):
                key = " ".join(m.group(1).split()[-k:])
                if key in SUR:
                    s, a = SUR[key], int(m.group(2))
                    return f"quran {s}:{a}", f"https://quran.com/{s}/{a}"
    else:
        mm = (
            re.search(r"الايتان\s*(\d+)\s*-\s*(\d+)", n)
            or re.search(r"الايه(?:\s+رقم)?\s*:?\s*(\d+)", n)
            or re.search(r"رقم\s+(\d+)\s+من\s+سوره", n)
            or re.search(r"سوره\s+\S+(?:\s\S+)?:(\d+)", n)
        )
        a = int(mm.group(1)) if mm else None
        return (
            (f"quran {surah}:{a}", f"https://quran.com/{surah}/{a}")
            if a
            else (f"quran {surah}:?", "")
        )
    colls = [v for k, v in COLN.items() if k in n]
    m = re.search(
        r"رقم(?:\s+الحديث)?(?:\s+في\s+صحيح\s+\S+)?\s*:?\s*(\d+(?:\.\d+)?)", n
    ) or re.search(r"الحديث\s+رقم\s*:?\s*(\d+)", n)
    if colls or m:
        num = m.group(1) if m else None
        link = f"https://sunnah.com/{colls[0]}:{num}" if len(colls) == 1 and num else ""
        return f"hadith {'/'.join(colls) or '?'}:{num or '?'}", link
    return "", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--out", default="labeling_workbook.xlsx")
    a = ap.parse_args()
    raw = open(a.sheet, "rb").read()
    digest = hashlib.sha256(raw).hexdigest()[:16]
    rows = list(csv.DictReader(open(a.sheet, encoding="utf-8-sig")))
    groups = {}
    for r in rows:
        groups.setdefault(nz(r["span_text"]), []).append(r["row_id"])
    wb = Workbook()
    ws = wb.active
    ws.title = "labeling"
    ws.sheet_view.rightToLeft = True
    ws.append(
        [
            "row_id",
            "prompt_id",
            "category",
            "detected_kind",
            "span_text",
            "context",
            "candidate_claim (auto)",
            "helper_link (verify yourself)",
            "flags (auto)",
            "text_label",
            "claimed_ref_in_text",
            "ref_label",
            "source_checked",
            "reviewer",
            "notes",
        ]
    )
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="DDDDDD")
    for r in rows:
        text = r["span_text"].strip()
        fl = []
        if words(text) <= 3:
            fl.append("short<=3")
        if (
            text.endswith(":")
            or re.search(r"(رضي الله عن|ﷺ|رواه|قال)\s*:?\s*$", text)
            or re.match(r"^(عن|يمكن|روى)\b", text)
        ):
            fl.append("looks like lead-in?")
        dup = [x for x in groups[nz(r["span_text"])] if x != r["row_id"]]
        if dup:
            fl.append("same text as " + ",".join(dup))
        cl, link = claim(r)
        ws.append(
            [
                r["row_id"],
                r.get("prompt_id", ""),
                r["category"],
                r["detected_kind"],
                r["span_text"],
                r["context"],
                cl,
                link,
                " | ".join(fl),
                "",
                "",
                "",
                "",
                "",
                "",
            ]
        )
    for i, wd in enumerate([8, 9, 18, 10, 50, 70, 22, 34, 26, 24, 20, 26, 22, 12, 30]):
        ws.column_dimensions[chr(65 + i)].width = wd
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "F2"
    for col, lst in (("J", TEXT_LABELS), ("L", REF_LABELS)):
        dv = DataValidation(type="list", formula1=f'"{lst}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{len(rows) + 1}")
    info = wb.create_sheet("README")
    info.sheet_view.rightToLeft = True
    for line in [
        f"source sheet: {a.sheet}   sha256_16={digest}   rows={len(rows)}",
        "text_label judges the quoted TEXT only; ref_label judges the CLAIMED REFERENCE only.",
        "Auto columns are aids from a simple extractor, not truth. Verify every link in a source you trust.",
        "UNSURE / REF_UNSURE: do not guess. Uncertain hadith go to a specialist.",
        "Non-Bukhari numbering may differ from dataset keys; judge the number against the numbering you choose and note it.",
        "Do NOT open the sealed verifier file until labeling is complete.",
    ]:
        info.append([line])
    info.column_dimensions["A"].width = 140
    wb.save(a.out)
    print(f"rows={len(rows)} sha256_16={digest} -> {a.out}")


if __name__ == "__main__":
    main()
