import json
from pathlib import Path

import pytest

from athar_quotes import ReferenceRecord, build_service

VERSES = [
    ("1:1", "بسم الله الرحمن الرحيم"),
    ("1:2", "الحمد لله رب العالمين"),
    ("1:3", "الرحمن الرحيم"),
    ("1:4", "مالك يوم الدين"),
    ("1:5", "إياك نعبد وإياك نستعين"),
    ("1:6", "اهدنا الصراط المستقيم"),
    ("1:7", "صراط الذين أنعمت عليهم غير المغضوب عليهم ولا الضالين"),
    ("55:13", "فبأي آلاء ربكما تكذبان"),
    ("55:16", "فبأي آلاء ربكما تكذبان"),
    ("2:9", "يخادعون الله والذين آمنوا وما يخدعون إلا أنفسهم وما يشعرون"),
]
UTHMANI_2_9 = "يُخَٰدِعُونَ ٱللَّهَ وَٱلَّذِينَ ءَامَنُوا۟ وَمَا يَخْدَعُونَ إِلَّآ أَنفُسَهُمْ وَمَا يَشْعُرُونَ"
HADITH_1 = (
    "حَدَّثَنَا الْحُمَيْدِيُّ عَبْدُ اللَّهِ بْنُ الزُّبَيْرِ ، قَالَ : حَدَّثَنَا سُفْيَانُ ، قَالَ : "
    'سَمِعْتُ رَسُولَ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ، يَقُولُ : " إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ، '
    "وَإِنَّمَا لِكُلِّ امْرِئٍ مَا نَوَى، فَمَنْ كَانَتْ هِجْرَتُهُ إِلَى دُنْيَا يُصِيبُهَا أَوْ إِلَى امْرَأَةٍ "
    "يَنْكِحُهَا، فَهِجْرَتُهُ إِلَى مَا هَاجَرَ إِلَيْهِ"
)
HADITH_2 = (
    "حَدَّثَنَا عَبْدُ اللَّهِ بْنُ يُوسُفَ، قَالَ أَخْبَرَنَا مَالِكٌ، عَنْ هِشَامِ بْنِ عُرْوَةَ، عَنْ أَبِيهِ، "
    "عَنْ عَائِشَةَ أَنَّ الْحَارِثَ بْنَ هِشَامٍ سَأَلَ رَسُولَ اللَّهِ صلى الله عليه وسلم فَقَالَ يَا "
    "رَسُولَ اللَّهِ كَيْفَ يَأْتِيكَ الْوَحْىُ"
)


@pytest.fixture(scope="session")
def quran_records():
    return [
        ReferenceRecord(
            ref=k, text=t, group=k.split(":")[0], alt_text=UTHMANI_2_9 if k == "2:9" else None
        )
        for k, t in VERSES
    ]


@pytest.fixture(scope="session")
def hadith_records():
    return [
        ReferenceRecord(
            "bukhari:1",
            HADITH_1,
            metadata={"grade_summary": None, "url": "https://sunnah.com/bukhari:1"},
        ),
        ReferenceRecord("bukhari:2", HADITH_2),
    ]


@pytest.fixture(scope="session")
def service(quran_records, hadith_records):
    return build_service(quran_records, hadith_records)


@pytest.fixture()
def jsonl_files(tmp_path: Path, quran_records, hadith_records):
    q, h = tmp_path / "quran.jsonl", tmp_path / "hadith.jsonl"
    q.write_text(
        "\n".join(
            json.dumps({"ref": r.ref, "text": r.text, "alt_text": r.alt_text}, ensure_ascii=False)
            for r in quran_records
        ),
        encoding="utf-8",
    )
    h.write_text(
        "\n".join(
            json.dumps({"ref": r.ref, "text": r.text, **r.metadata}, ensure_ascii=False)
            for r in hadith_records
        ),
        encoding="utf-8",
    )
    return q, h
