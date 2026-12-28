"""Vietnamese + mixed-English G2P tokenizer for Bambu Breeze (Kokoro-82M vocab).

Uses `sea-g2p` (Apache-2.0) to normalize text and generate IPA phonemes, then maps
phonemes and Vietnamese tones into the 178-token vocabulary expected by
`Achilles822/bambu-breeze` (Apache-2.0).
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import List, Tuple

MAX_TOKENS = 510
SPACE_ID = 16

PUNCT_IDS = {
    ";": 1, ":": 2, ",": 3, ".": 4, "!": 5, "?": 6,
    "—": 9, "–": 9, "-": 9, "…": 10,
    '"': 11, "“": 11, "”": 11, "'": 11, "‘": 11, "’": 11,
    "(": 12, ")": 13,
}

PHONE_IDS = {
    "ʈʂ": 23, "eɪ": 24, "aɪ": 25, "aː": 26, "e-": 27, "yə": 28, "uə": 29, "iɛ": 30,
    "oʊ": 31, "uː": 32, "əʊ": 33, "ɑː": 34, "ə1": 37, "ɜː": 38, "aʊ": 39, "iː": 40,
    "ɔɪ": 41, "a": 43, "b": 44, "c": 45, "d": 46, "e": 47, "f": 48, "ɔː": 49, "h": 50,
    "i": 51, "j": 52, "k": 53, "l": 54, "m": 55, "n": 56, "o": 57, "p": 58, "r": 60,
    "s": 61, "t": 62, "u": 63, "v": 64, "w": 65, "x": 66, "y": 67, "z": 68, "ɐ": 70,
    "æ": 72, "ɪə": 73, "e1": 74, "ɔ": 76, "ɕ": 77, "ç": 78, "ɗ": 79, "ð": 81, "dʒ": 82,
    "ə": 83, "n̩": 84, "ɚ": 85, "ɛ": 86, "ɜ": 87, "ʐ": 88, "iɛ1": 89, "ɑ̃": 91, "ɡ": 92,
    "ɥ": 99, "ɹ̩": 101, "ɻ̩": 101, "ɪ": 102, "ɯ": 110, "ŋ": 112, "ɲ": 114, "ɴ": 115,
    "ɸ": 118, "θ": 119, "ɹ": 123, "ɾ": 125, "ɻ": 126, "ʂ": 130, "ʃ": 131, "tʃ": 133,
    "ʊ": 135, "ʌ": 138, "ɣ": 139, "ɤ": 140, "ʒ": 147, "ʔ": 148, "ᵻ": 177,
    "t̪": 7, "əː": 8,
}

TONE_IDS = {1: 144, 2: 145, 3: 146, 4: 149, 5: 150, 6: 151, 7: 152, 8: 153}
STRESS_IDS = {"ˈ": 156, "ˌ": 157}

_MULTI_PHONES = (
    "tʃ", "dʒ", "t̪", "e-", "iɛ", "uə", "yə", "ɨə",
    "eɪ", "aɪ", "aʊ", "oʊ", "ɔɪ", "əʊ", "eə", "ɪə", "ʊə",
)
_EN_ONLY_PHONES = (
    "aɪ", "aʊ", "oʊ", "eɪ", "ɔɪ", "ɚ", "ᵻ", "ɾ", "æ", "ʌ", "θ", "ð",
    "ʒ", "dʒ", "ɪ", "ʊ", "ɑː", "ɔː", "iː", "uː", "ɜː", "ɐ", "ɡ",
)
_STOP_CODAS = {"p", "t", "t̪", "c", "k"}
_VOWELS = frozenset("aeiouyɑɐɒæɛɜəɚɪʊʌɔɨɯøœɤᵻ")
_TONE_DIGITS = {"2": 2, "4": 4, "5": 5, "6": 6}
_CHECKED_TONES = {3: 7, 6: 8}

_WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)*|[,.!?;:…—–()\"“”‘’-]")
_TAG_RE = re.compile(r"\[[^\]\n]*\]|<(?:laugh|breath|sigh|/?en)>", re.IGNORECASE)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+|\n+")
_VI_DIACRITICS_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]",
    re.IGNORECASE,
)


@lru_cache(maxsize=1)
def _g2p():
    from sea_g2p import G2P
    return G2P("vi")


@lru_cache(maxsize=1)
def _normalizer():
    from sea_g2p import Normalizer
    return Normalizer(lang="vi")


def split_chunks(text: str, max_chars: int = 220) -> List[str]:
    """Split text into natural sentence/clause chunks suited for low-latency dubbing."""
    cleaned = _TAG_RE.sub(" ", unicodedata.normalize("NFC", text or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return []

    raw_sentences = [s.strip() for s in _SENT_SPLIT_RE.split(cleaned) if s.strip()]
    chunks: List[str] = []
    for sent in raw_sentences:
        part = sent
        while len(part) > max_chars:
            cut = part.rfind(",", 0, max_chars)
            if cut <= 0:
                cut = part.rfind(" ", 0, max_chars)
            if cut <= 0:
                break
            chunks.append(part[: cut + 1].strip())
            part = part[cut + 1 :].strip()
        if part:
            chunks.append(part)
    return chunks


def _split_ipa_units(syllable: str) -> List[str]:
    s = unicodedata.normalize("NFC", syllable)
    i, units = 0, []
    while i < len(s):
        ch = s[i]
        if ch in STRESS_IDS or ch in _TONE_DIGITS:
            units.append(ch)
            i += 1
            continue
        unit = next((m for m in _MULTI_PHONES if s.startswith(m, i)), ch)
        i += len(unit)
        while i < len(s) and (unicodedata.category(s[i]) == "Mn" or s[i] in "ː1"):
            unit += s[i]
            i += 1
        units.append(unit)
    return units


def _is_vowel_unit(unit: str) -> bool:
    return unicodedata.normalize("NFD", unit)[0] in _VOWELS or "\u0329" in unit


def _encode_vi_phonemes(phonemes: str) -> List[int]:
    paired: List[Tuple[str, int]] = []
    for syl in phonemes.split():
        tone = 1
        units: List[str] = []
        for u in _split_ipa_units(syl):
            if u in _TONE_DIGITS:
                tone = _TONE_DIGITS[u]
            elif u == "ɜ":
                tone = 3
            elif u not in STRESS_IDS:
                units.append(u)
        if units and units[-1] in _STOP_CODAS:
            tone = _CHECKED_TONES.get(tone, tone)
        paired.extend((u, tone) for u in units if u in PHONE_IDS)

    if not paired:
        return []
    last_vowel = max((idx for idx, (u, _) in enumerate(paired) if _is_vowel_unit(u)), default=-1)
    out: List[int] = []
    for idx, (u, tone) in enumerate(paired):
        out.append(PHONE_IDS[u])
        if idx == last_vowel:
            out.append(TONE_IDS[tone])
    return out


def _encode_en_phonemes(phonemes: str) -> List[int]:
    out: List[int] = []
    for syl in phonemes.split():
        stress = None
        for u in _split_ipa_units(syl):
            if u in STRESS_IDS:
                stress = STRESS_IDS[u]
            elif u in _TONE_DIGITS:
                continue
            elif u in PHONE_IDS:
                if stress is not None and _is_vowel_unit(u):
                    out.append(stress)
                    stress = None
                out.append(PHONE_IDS[u])
    return out


def encode_text(text: str) -> List[int]:
    """Convert raw Vietnamese/English text into Kokoro-178 token IDs (without padding 0s)."""
    normalized = _normalizer().normalize(unicodedata.normalize("NFC", text or ""))
    tokens = _WORD_RE.findall(normalized)
    spoken = [t for t in tokens if t not in PUNCT_IDS]
    phones_iter = iter(_g2p().convert(spoken) if spoken else [])

    ids: List[int] = []
    for tok in tokens:
        if tok in PUNCT_IDS:
            if ids and ids[-1] == SPACE_ID:
                ids.pop()
            ids.append(PUNCT_IDS[tok])
        else:
            ph = next(phones_iter, "").strip()
            is_vi = bool(_VI_DIACRITICS_RE.search(tok)) or not any(p in ph for p in _EN_ONLY_PHONES)
            ids.extend(_encode_vi_phonemes(ph) if is_vi else _encode_en_phonemes(ph))
        ids.append(SPACE_ID)

    while ids and ids[-1] == SPACE_ID:
        ids.pop()
    return ids[:MAX_TOKENS]
