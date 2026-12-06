"""ref_extraction.py - pull the *claimed* reference out of an LLM answer (heuristic, no LLM).

Quran : surah name + ayah number ("الآية رقم 255 من سورة البقرة", "[الإسراء: 23]", "(سورة محمد، الآيتان 22-23)")
Hadith: collection name(s) + number ("رواه البخاري، رقم الحديث: 1903")
Returns None / empty parts when nothing is found. Output is a *candidate* for a human or for
verify_citation; it is never ground truth. Hadith numbers follow whatever numbering the model used,
which may differ from the dataset keys (see the numbering caveat in the review).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_STRIP = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u200b-\u200f]")
_MAP = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "ء": ""}
)
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

SURAH_NAMES = [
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
COLLECTIONS = {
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


def _norm(text: str) -> str:
    text = _STRIP.sub("", text.translate(_AR_DIGITS)).translate(_MAP)
    text = re.sub(r"[^\u0620-\u064A0-9:\-]+", " ", text)
    return re.sub(r"\s+", " ", text).replace(" :", ":").replace(": ", ":").strip()


_SURAH = {_norm(name.replace("_", " ")): i for i, name in enumerate(SURAH_NAMES, 1)}
_COLL = {_norm(k): v for k, v in COLLECTIONS.items()}


@dataclass(frozen=True, slots=True)
class QuranClaim:
    surah: int
    ayah_start: int | None
    ayah_end: int | None


@dataclass(frozen=True, slots=True)
class HadithClaim:
    collections: tuple[str, ...]
    number: str | None


def _without_span(context: str, span: str) -> str:
    span = span.strip()
    return context.replace(span, " <SPAN> ", 1) if span and span in context else context


def _surah_from(n: str) -> int | None:
    for m in re.finditer(r"سوره\s+((?:ال)?[^\s0-9:]+(?:\s[^\s0-9:]+)?)", n):
        words = m.group(1).split()
        for k in (2, 1):
            if " ".join(words[:k]) in _SURAH:
                return _SURAH[" ".join(words[:k])]
    return None


def extract_quran_claim(context: str, span: str) -> QuranClaim | None:
    n = _norm(_without_span(context, span))
    surah = _surah_from(n)
    bracket = None
    if surah is None:
        for m in re.finditer(r"([^\s0-9:]+(?:\s[^\s0-9:]+)?):(\d+)", n):
            for k in (2, 1):
                key = " ".join(m.group(1).split()[-k:])
                if key in _SURAH:
                    return QuranClaim(_SURAH[key], int(m.group(2)), None)
        return None
    m = re.search(r"الايتان\s*(\d+)\s*-\s*(\d+)", n)
    if m:
        return QuranClaim(surah, int(m.group(1)), int(m.group(2)))
    for pattern in (
        r"الايه(?:\s+رقم)?\s*:?\s*(\d+)",
        r"رقم\s+(\d+)\s+من\s+سوره",
        r"سوره\s+\S+(?:\s\S+)?:(\d+)",
    ):
        m = re.search(pattern, n)
        if m:
            bracket = int(m.group(1))
            break
    return QuranClaim(surah, bracket, None)


def extract_hadith_claim(context: str, span: str) -> HadithClaim:
    n = _norm(_without_span(context, span))
    collections = tuple(v for k, v in _COLL.items() if k in n)
    m = re.search(
        r"رقم(?:\s+الحديث)?(?:\s+في\s+صحيح\s+\S+)?\s*:?\s*(\d+(?:\.\d+)?)", n
    ) or re.search(r"الحديث\s+رقم\s*:?\s*(\d+)", n)
    return HadithClaim(collections, m.group(1) if m else None)
