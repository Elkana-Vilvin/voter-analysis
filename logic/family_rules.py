from models import reasons
from utils.names import normalize
from rapidfuzz import fuzz

INVALID_VALUES = {"", "NAN", "NONE"}


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def _add_reason(df, idx, reason):
    if reason not in df.at[idx, "suspect_reasons"]:
        df.at[idx, "suspect_reasons"].append(reason)


def _valid(x):
    return x and x not in INVALID_VALUES


def _tokens(text):
    """
    Split a normalized name into meaningful tokens
    Example:
    'செங்குட்டுவன் ட்டு' -> ['செங்குட்டுவன்', 'ட்டு']
    'RAVI -' -> ['RAVI']
    """
    if not _valid(text):
        return []
    return [t for t in text.split() if len(t) >= 2]


def _fuzzy_tokens(a_tokens, b_tokens, th=68):
    """
    Token ↔ token fuzzy comparison
    Returns True if ANY token in A matches ANY token in B
    """
    for a in a_tokens:
        for b in b_tokens:
            if a == b:
                return True
            if fuzz.ratio(a, b) >= th:
                return True
    return False


# --------------------------------------------------
# MAIN LOGIC
# --------------------------------------------------

def apply_family_rules(df):

    # --------------------------------------------------
    # NORMALIZE RAW FIELDS
    # --------------------------------------------------
    df["_name"] = df["name"].apply(normalize)
    df["_father"] = df["father_name"].apply(normalize)
    df["_mother"] = df["mother_name"].apply(normalize)
    df["_husband"] = df["husband_name"].apply(normalize)

    # TOKENIZE (CRITICAL FIX)
    df["_name_tokens"] = df["_name"].apply(_tokens)
    df["_father_tokens"] = df["_father"].apply(_tokens)
    df["_mother_tokens"] = df["_mother"].apply(_tokens)
    df["_husband_tokens"] = df["_husband"].apply(_tokens)

    # --------------------------------------------------
    # NAME_MISSING
    # --------------------------------------------------
    name_missing = set()
    for idx, v in df["_name"].items():
        if not _valid(v):
            _add_reason(df, idx, reasons.NAME_MISSING)
            name_missing.add(idx)

    # --------------------------------------------------
    # STREET → HOUSE
    # --------------------------------------------------
    for street, sgrp in df.groupby("street_norm"):

        if not _valid(street):
            for idx in sgrp.index:
                if idx not in name_missing:
                    _add_reason(df, idx, reasons.STREET_NAME_UNAVAILABLE)
            continue

        for house, hgrp in sgrp.groupby("house_no_norm"):

            if not _valid(house):
                continue

            grp = hgrp[~hgrp.index.isin(name_missing)]
            if len(grp) == 0:
                continue

            idxs = list(grp.index)

            # --------------------------------------------------
            # ORPHAN
            # --------------------------------------------------
            if len(idxs) == 1:
                _add_reason(df, idxs[0], reasons.ORPHAN_ONLY_PERSON_IN_HOME)
                continue

            # --------------------------------------------------
            # SAME NAME IN SAME HOUSE (FUZZY TOKEN)
            # --------------------------------------------------
            for i, a in enumerate(idxs):
                for b in idxs[i + 1:]:
                    if _fuzzy_tokens(
                        grp.at[a, "_name_tokens"],
                        grp.at[b, "_name_tokens"]
                    ):
                        _add_reason(df, a, reasons.SAME_NAME_IN_SAME_HOUSE)
                        _add_reason(df, b, reasons.SAME_NAME_IN_SAME_HOUSE)

            # --------------------------------------------------
            # TWO WIVES SAME HUSBAND (STRONG)
            # --------------------------------------------------
            wives = grp[
                (grp["gender"].astype(str).str.upper() == "F") &
                grp["_husband_tokens"].apply(lambda x: len(x) > 0)
            ]

            for _, g in wives.groupby(
                wives["_husband_tokens"].apply(lambda x: " ".join(x))
            ):
                if len(g) > 1:
                    for idx in g.index:
                        _add_reason(df, idx, reasons.TWO_WIVES_SAME_HUSBAND)

            # --------------------------------------------------
            # ADOPTION LOGIC (FINAL, CORRECT)
            # --------------------------------------------------
            safe = set()

            for x in idxs:
                x_name_tokens = grp.at[x, "_name_tokens"]
                x_rel_tokens = (
                    grp.at[x, "_father_tokens"] +
                    grp.at[x, "_mother_tokens"] +
                    grp.at[x, "_husband_tokens"]
                )

                for y in idxs:
                    if x == y:
                        continue

                    y_name_tokens = grp.at[y, "_name_tokens"]
                    y_rel_tokens = (
                        grp.at[y, "_father_tokens"] +
                        grp.at[y, "_mother_tokens"] +
                        grp.at[y, "_husband_tokens"]
                    )

                    # Rule A: name ↔ relation (bidirectional)
                    if _fuzzy_tokens(x_name_tokens, y_rel_tokens):
                        safe.add(x)
                        safe.add(y)

                    if _fuzzy_tokens(x_rel_tokens, y_name_tokens):
                        safe.add(x)
                        safe.add(y)

                    # Rule B: relation ↔ relation (siblings / widow)
                    if _fuzzy_tokens(x_rel_tokens, y_rel_tokens):
                        safe.add(x)
                        safe.add(y)

            # --------------------------------------------------
            # FINAL FLAG
            # --------------------------------------------------
            for idx in idxs:
                if idx not in safe:
                    _add_reason(df, idx, reasons.ADOPTED_NO_RELATIVE)
