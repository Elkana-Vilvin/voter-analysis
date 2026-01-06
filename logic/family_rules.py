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


def _first(text):
    if not text:
        return ""
    return text.split()[0]


def _last(text):
    if not text:
        return ""
    return text.split()[-1]


def _valid(x):
    return x and x not in INVALID_VALUES


def _fuzzy(a, b, th=88):
    if not _valid(a) or not _valid(b):
        return False
    if a == b:
        return True
    if len(a) < 3 or len(b) < 3:
        return False
    return fuzz.ratio(a, b) >= th


# --------------------------------------------------
# MAIN LOGIC
# --------------------------------------------------

def apply_family_rules(df):

    # Normalize
    df["_name"] = df["name"].apply(normalize)
    df["_father"] = df["father_name"].apply(normalize)
    df["_mother"] = df["mother_name"].apply(normalize)
    df["_husband"] = df["husband_name"].apply(normalize)

    df["_name_f"] = df["_name"].apply(_first)
    df["_father_l"] = df["_father"].apply(_last)
    df["_mother_l"] = df["_mother"].apply(_last)
    df["_husband_l"] = df["_husband"].apply(_last)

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

            # ORPHAN
            if len(idxs) == 1:
                _add_reason(df, idxs[0], reasons.ORPHAN_ONLY_PERSON_IN_HOME)
                continue

            # SAME NAME (fuzzy)
            for i, a in enumerate(idxs):
                for b in idxs[i + 1:]:
                    if _fuzzy(grp.at[a, "_name_f"], grp.at[b, "_name_f"]):
                        _add_reason(df, a, reasons.SAME_NAME_IN_SAME_HOUSE)
                        _add_reason(df, b, reasons.SAME_NAME_IN_SAME_HOUSE)

            # TWO WIVES SAME HUSBAND
            wives = grp[
                (grp["gender"].astype(str).str.upper() == "F") &
                grp["_husband_l"].apply(_valid)
            ]

            for h, g in wives.groupby("_husband_l"):
                if len(g) > 1:
                    for idx in g.index:
                        _add_reason(df, idx, reasons.TWO_WIVES_SAME_HUSBAND)

            # --------------------------------------------------
            # ADOPTION (STRICT PER PERSON)
            # --------------------------------------------------
            safe = set()

            for x in idxs:
                x_name = grp.at[x, "_name_f"]
                x_rels = {
                    grp.at[x, "_father_l"],
                    grp.at[x, "_mother_l"],
                    grp.at[x, "_husband_l"],
                }

                x_rels = {r for r in x_rels if _valid(r)}

                for y in idxs:
                    if x == y:
                        continue

                    y_name = grp.at[y, "_name_f"]
                    y_rels = {
                        grp.at[y, "_father_l"],
                        grp.at[y, "_mother_l"],
                        grp.at[y, "_husband_l"],
                    }
                    y_rels = {r for r in y_rels if _valid(r)}

                    # Rule A
                    if any(_fuzzy(x_name, r) for r in y_rels):
                        safe.add(x)
                        safe.add(y)

                    if any(_fuzzy(r, y_name) for r in x_rels):
                        safe.add(x)
                        safe.add(y)

                    # Rule B (siblings / widow)
                    for r1 in x_rels:
                        for r2 in y_rels:
                            if _fuzzy(r1, r2):
                                safe.add(x)
                                safe.add(y)

            # FINAL FLAG
            for idx in idxs:
                if idx not in safe:
                    _add_reason(df, idx, reasons.ADOPTED_NO_RELATIVE)
